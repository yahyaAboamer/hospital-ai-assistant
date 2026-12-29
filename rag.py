"""Policy search and answers (retrieval-augmented generation).

1. Split each policy into its numbered sections.
2. Turn every section into an embedding and store it in a local Chroma database.
3. For a question, fetch the closest sections and ask the model to answer only from them.
4. Keep the answer only if it cites sections that were really fetched. Otherwise refuse.
"""

import hashlib
import os
import re
import threading
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.config import Settings
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

CHAT_MODEL = os.getenv("CHAT_MODEL", "gpt-4.1-mini")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-large")  # multilingual
TOP_K = 5

_index_lock = threading.Lock()  # Chroma must not be opened by two threads at once

LANGUAGE_NAMES = {"ar": "Arabic", "en": "English"}


@dataclass(frozen=True)
class Section:
    doc_id: str
    doc_title: str
    language: str
    number: str
    heading: str
    text: str

    @property
    def id(self) -> str:
        return f"{self.doc_id} {self.number}"


class PolicyAnswer(BaseModel):
    """The shape the model must reply in. It fills the fields in this order."""

    subject: str  # the specific item, person or situation asked about
    subject_is_covered: bool  # do the excerpts say something about that exact subject?
    supported: bool
    answer: str
    source_ids: list[str]


@lru_cache
def openai_client() -> OpenAI:
    return OpenAI(timeout=30, max_retries=1)


@lru_cache
def load_sections() -> dict[str, Section]:
    sections = {}
    for path in sorted((ROOT / "policies").glob("*.md")):
        _, header, body = path.read_text(encoding="utf-8").split("---", 2)
        meta = dict(line.split(": ", 1) for line in header.strip().splitlines())
        for number, heading, text in re.findall(r"^## (\S+) ([^\n]+)\n(.+?)(?=\n## |\Z)", body, re.M | re.S):
            section = Section(meta["id"], meta["title"], meta["language"], number, heading.strip(), text.strip())
            sections[section.id] = section
    return sections


def embed(texts: list[str]) -> list[list[float]]:
    response = openai_client().embeddings.create(model=EMBEDDING_MODEL, input=texts)
    return [item.embedding for item in response.data]


@lru_cache
def policy_index():
    """Open the Chroma collection. It is rebuilt only when a policy or the embedding model changes."""
    sections = load_sections()
    texts = [f"{s.doc_title}\n{s.heading}\n{s.text}" for s in sections.values()]
    version = hashlib.sha256("\n".join([EMBEDDING_MODEL, *sections, *texts]).encode()).hexdigest()[:16]

    with _index_lock:
        chroma = chromadb.PersistentClient(str(ROOT / ".chroma"), Settings(anonymized_telemetry=False))
        collection = chroma.get_or_create_collection(
            f"policies-{version}", embedding_function=None, configuration={"hnsw": {"space": "cosine"}}
        )
        if collection.count() != len(sections):
            collection.upsert(ids=list(sections), embeddings=embed(texts), documents=texts)
        return collection


def retrieve(question: str) -> list[Section]:
    result = policy_index().query(query_embeddings=embed([question]), n_results=TOP_K)
    return [load_sections()[section_id] for section_id in result["ids"][0]]


def answer_from_policies(question: str, language: str) -> tuple[str, list[Section]] | None:
    """Return (answer, cited sections), or None when the policies do not support an answer."""
    sections = retrieve(question)
    excerpts = "\n\n".join(f"[{s.id}] {s.doc_title}, {s.heading}\n{s.text}" for s in sections)
    completion = openai_client().chat.completions.parse(
        model=CHAT_MODEL,
        temperature=0,
        max_completion_tokens=500,
        response_format=PolicyAnswer,
        messages=[
            {
                "role": "system",
                "content": (
                    "You answer hospital staff questions about administrative policy.\n"
                    "Use only the policy excerpts below. Never use outside knowledge.\n"
                    "If the excerpts do not answer the question, or it asks for medical advice, "
                    "set supported to false and leave answer and source_ids empty.\n"
                    "First name the subject: the specific item, service, person or situation the question is about. "
                    "Set subject_is_covered to true only if an excerpt names that subject, a synonym, a translation, "
                    "or a group that clearly includes it. A list that leaves the subject out does not cover it: "
                    "'A and B need approval' says nothing about C.\n"
                    f"Otherwise answer in {LANGUAGE_NAMES[language]}, in one to three short sentences, "
                    "and put the ids of the excerpts you used in source_ids, copied exactly without brackets. "
                    "Do not write the ids in the answer.\n\n"
                    f"POLICY EXCERPTS\n{excerpts}"
                ),
            },
            {"role": "user", "content": question},
        ],
    )
    return check_citations(completion.choices[0].message.parsed, sections)


def check_citations(reply: PolicyAnswer | None, fetched: list[Section]) -> tuple[str, list[Section]] | None:
    """Accept the reply only if every source it cites is a section we actually sent."""
    if reply is None or not (reply.subject_is_covered and reply.supported) or not reply.answer.strip() or not reply.source_ids:
        return None
    by_id = {section.id: section for section in fetched}
    if any(source_id not in by_id for source_id in reply.source_ids):
        return None
    return reply.answer.strip(), [by_id[source_id] for source_id in dict.fromkeys(reply.source_ids)]
