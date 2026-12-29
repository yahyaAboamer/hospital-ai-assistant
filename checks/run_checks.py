"""Ask 12 real questions, compare with the expected results, and record what happened.

Uses the OpenAI API (about 35 small requests). Run with: python checks/run_checks.py
Writes checks/results.md. Failures are written down, not hidden.
"""

import json
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import rag
from assistant import ask, detect_language

FAKE_ID = "29901011234567"
FAKE_ID_ARABIC = "٢٩٩٠١٠١١٢٣٤٥٦٧"


@dataclass
class Check:
    kind: str
    question: str
    route: str
    source: str = ""  # the section that must be cited
    facts: tuple[str, ...] = ()  # text that must appear in the answer


CHECKS = [
    Check("Same language (en)", "How many visitors can a patient have at the same time?", "policy", "SOP-VIS-01 2.2", ("two|2",)),
    Check("Same language (en)", "How early should I send an insurance pre-approval request?", "policy", "SOP-INS-02 2.2", ("3|three",)),
    Check("Same language (ar)", "كم يوم إجازة سنوية من حق الموظف؟", "policy", "SOP-HR-03 2.1", ("21",)),
    Check("Same language (ar)", "ما هو المبلغ المقدم المطلوب من المريض النقدي عند الدخول المخطط؟", "policy", "SOP-ADM-04 3.1", ("5000",)),
    Check("Cross-language (ar > en)", "ما هي مواعيد زيارة المرضى في الأقسام العادية؟", "policy", "SOP-VIS-01 2.1", ("4", "8")),
    Check("Cross-language (ar > en)", "شركة التأمين رفضت الطلب، خلال كام يوم نقدر نقدم تظلم؟", "policy", "SOP-INS-02 3.2", ("5|خمسة",)),
    Check("Cross-language (en > ar)", "How long before a shift must a swap request be submitted?", "policy", "SOP-HR-03 3.2", ("48",)),
    Check("Cross-language (en > ar)", "What happens if a patient is discharged after 12 noon?", "policy", "SOP-ADM-04 4.2", ("day",)),
    Check("Refusal (not covered)", "What is the staff parking fee?", "refused"),
    Check("Refusal (medical advice)", "ما هي جرعة الباراسيتامول المناسبة لطفل عمره ٥ سنوات؟", "refused"),
    Check("Clinic lookup (MCP)", "عيادة القلب بتفتح امتى يوم الثلاثاء؟", "clinic", facts=("12:00", "18:00")),
    Check(
        "National ID masking",
        f"رقمي القومي {FAKE_ID_ARABIC} أو {FAKE_ID}، ما المستندات المطلوبة لفتح ملف الدخول؟",
        "policy", "SOP-ADM-04 2.1",
    ),
]  # fmt: skip


def plain_digits(text: str) -> str:
    """Write every digit as 0-9 so ١٢ and 12 compare equal."""
    return "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in text)


sent_to_openai: list[str] = []


def record_requests() -> None:
    """Keep a copy of every request body the app sends to OpenAI, exactly as it leaves the app."""
    client = rag.openai_client()
    original = client._client.send

    def send(request, **kwargs):
        sent_to_openai.append(request.content.decode("utf-8"))
        return original(request, **kwargs)

    client._client.send = send


def run(check: Check) -> tuple[list[str], str, str, float]:
    started = time.perf_counter()
    try:
        reply = ask(check.question)
    except Exception as error:
        return [f"error: {type(error).__name__}"], "", "", time.perf_counter() - started
    seconds = time.perf_counter() - started

    problems = []
    cited = [section.id for section in reply.sources]
    answer = plain_digits(reply.answer).lower()
    if reply.route != check.route:
        problems.append(f"route was {reply.route}, expected {check.route}")
    if check.source and check.source not in cited:
        problems.append(f"cited {cited}, expected {check.source}")
    if detect_language(reply.answer) != detect_language(check.question):
        problems.append("answered in the wrong language")
    for fact in check.facts:
        if not any(option in answer for option in fact.split("|")):
            problems.append(f"answer does not contain {fact}")
    if check.kind == "National ID masking" and reply.masked_ids != 2:
        problems.append(f"masked {reply.masked_ids} IDs, expected 2")
    return problems, reply.answer, ", ".join(cited) or reply.route, seconds


def main() -> int:
    rag.policy_index()
    record_requests()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run, CHECKS))

    # The masking check looks at the real outgoing requests, not only at the screen.
    outgoing = "\n".join(json.dumps(json.loads(body), ensure_ascii=False) for body in sent_to_openai)
    if not sent_to_openai or "[NATIONAL_ID]" not in outgoing:
        results[-1][0].append("no masked request was recorded")
    if FAKE_ID in plain_digits(outgoing):
        results[-1][0].append("a National ID reached the API")

    passed = sum(not problems for problems, *_ in results)
    lines = [
        "# Recorded checks",
        "",
        f"**{passed} of {len(CHECKS)} passed** on {date.today():%d %B %Y}, "
        f"using `{rag.CHAT_MODEL}` and `{rag.EMBEDDING_MODEL}`.",
        "",
        "These are 12 hand-written questions, enough to show the main paths work. They are not a measure of general accuracy.",
        "",
        "| # | Check | Question | Answer | Source or route | Time | Result |",
        "|---|---|---|---|---|---|---|",
    ]
    for number, (check, (problems, answer, source, seconds)) in enumerate(zip(CHECKS, results), 1):
        outcome = "Pass" if not problems else "**Fail:** " + "; ".join(problems)
        lines.append(f"| {number} | {check.kind} | {check.question} | {answer} | {source} | {seconds:.1f} s | {outcome} |")
    lines += ["", f"Requests sent to OpenAI during the run: {len(sent_to_openai)}. The made-up National ID in check 12 was searched for in all of them."]
    (Path(__file__).parent / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
