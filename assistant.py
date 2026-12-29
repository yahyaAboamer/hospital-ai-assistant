"""One question in, one answer out: mask, route, then policy search or clinic lookup."""

import asyncio
import json
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from typing import Any
from zoneinfo import ZoneInfo

from mcp import Client, StdioServerParameters, stdio_client

import rag
from masking import mask_national_ids

MCP_SERVER = StdioServerParameters(command=sys.executable, args=[str(rag.ROOT / "mcp_server.py")])

REFUSAL = {
    "en": (
        "I can't find an answer to that in the documents I have. I can help with the visitor, insurance "
        "pre-approval, leave and shift, and admission policies, and with clinic hours."
    ),
    "ar": (
        "لا أجد إجابة عن هذا السؤال في المستندات المتاحة لي. يمكنني المساعدة في سياسات الزيارة، وموافقات التأمين، "
        "والإجازات والورديات، وإجراءات الدخول، ومواعيد العيادات."
    ),
}
DAYS_AR = {
    "sunday": "الأحد", "monday": "الاثنين", "tuesday": "الثلاثاء", "wednesday": "الأربعاء",
    "thursday": "الخميس", "friday": "الجمعة", "saturday": "السبت",
}  # fmt: skip


@dataclass
class Reply:
    question: str  # the masked question; the original is not kept
    language: str
    route: str  # "policy", "clinic" or "refused"
    answer: str
    masked_ids: int = 0
    sources: list[rag.Section] = field(default_factory=list)
    clinic: dict[str, Any] | None = None


def detect_language(text: str) -> str:
    arabic = len(re.findall(r"[\u0621-\u064A]", text))
    latin = len(re.findall(r"[A-Za-z]", text.replace("[NATIONAL_ID]", "")))
    return "ar" if arabic > latin else "en"


# --- MCP client -------------------------------------------------------------


async def _list_tools():
    async with Client(stdio_client(MCP_SERVER)) as client:
        return (await client.list_tools()).tools


async def _call_tool(name: str, arguments: dict[str, Any]):
    async with Client(stdio_client(MCP_SERVER)) as client:
        return await client.call_tool(name, arguments)


@lru_cache
def tool_definitions() -> list[dict[str, Any]]:
    """Ask the MCP server what it offers, in the format the model expects."""
    return [
        {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.input_schema}}
        for t in asyncio.run(_list_tools())
    ]


def call_clinic_tool(arguments: dict[str, Any]) -> dict[str, Any]:
    result = asyncio.run(_call_tool("check_clinic_hours", arguments))
    if result.is_error:
        raise RuntimeError("The clinic hours tool returned an error.")
    return result.structured_content


# --- Routing ----------------------------------------------------------------


def choose_clinic_lookup(question: str) -> dict[str, Any] | None:
    """Let the model decide: tool arguments for a clinic-hours question, None for everything else."""
    today = datetime.now(ZoneInfo("Africa/Cairo")).strftime("%A")
    completion = rag.openai_client().chat.completions.create(
        model=rag.CHAT_MODEL,
        temperature=0,
        max_completion_tokens=100,
        tools=tool_definitions(),
        parallel_tool_calls=False,
        messages=[
            {
                "role": "system",
                "content": (
                    "You route questions from hospital staff. Call check_clinic_hours only when the user asks "
                    "when an outpatient clinic is open. For anything else, including ward visiting hours, "
                    f"shifts and office hours, do not call a tool and reply with the word POLICY. Today is {today}."
                ),
            },
            {"role": "user", "content": question},
        ],
    )
    calls = completion.choices[0].message.tool_calls
    return json.loads(calls[0].function.arguments) if calls else None


def clinic_answer(result: dict[str, Any], language: str) -> str:
    """Write the clinic reply from the tool result in code, so the hours cannot be reworded wrongly."""
    arabic = language == "ar"
    if not result["found"]:
        names = [clinic[language] for clinic in result["available"]]
        if arabic:
            return "لا توجد عيادة بهذا الاسم في الجدول. العيادات المتاحة: " + "، ".join(names) + "."
        return "That clinic is not in the schedule. Available clinics: " + ", ".join(names) + "."

    name, location = result["name"][language], result["location"][language]
    if len(result["hours"]) > 1:
        return f"مواعيد {name} ({location}):" if arabic else f"{name} hours ({location}):"

    day, hours = next(iter(result["hours"].items()))
    if arabic:
        when = f"مفتوحة من {hours[0]} إلى {hours[1]}" if hours else "مغلقة"
        return f"{name} {when} يوم {DAYS_AR[day]}. المكان: {location}."
    when = f"open from {hours[0]} to {hours[1]}" if hours else "closed"
    return f"{name} is {when} on {day.capitalize()}. Location: {location}."


def ask(raw_question: str) -> Reply:
    question, masked_ids = mask_national_ids(raw_question.strip())  # nothing below sees the original
    language = detect_language(question)

    lookup = choose_clinic_lookup(question)
    if lookup is not None:
        result = call_clinic_tool(lookup)
        return Reply(question, language, "clinic", clinic_answer(result, language), masked_ids, clinic=result)

    grounded = rag.answer_from_policies(question, language)
    if grounded is None:
        return Reply(question, language, "refused", REFUSAL[language], masked_ids)
    answer, sources = grounded
    return Reply(question, language, "policy", answer, masked_ids, sources=sources)
