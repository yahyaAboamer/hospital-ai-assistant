"""Fast checks that need no API key. Run with: python -m pytest"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

import assistant
import rag
from limits import DailyLimit
from masking import mask_national_ids


@pytest.mark.parametrize("national_id", ["29901011234567", "٢٩٩٠١٠١١٢٣٤٥٦٧", "299 0101 1234567", "2990101-1234567",
    "299.0101.1234567", "299  0101  1234567", "299\u00a00101\u00a01234567", "299\u20130101\u20131234567",
    "\u200f299\u200f0101\u200e1234567", "٢٩٩ - ٠١٠١ - ١٢٣٤٥٦٧",
])
def test_national_id_is_masked(national_id):
    masked, count = mask_national_ids(f"ID {national_id}, what now?")
    assert masked.replace("\u200f", "") == "ID [NATIONAL_ID], what now?"
    assert count == 1


@pytest.mark.parametrize("before", ["01012345678 ", "2026-12-29 ", "7 ", "٠١٠١٢٣٤٥٦٧٨ - "])
@pytest.mark.parametrize("national_id", ["299 0101 1234567", "29901011234567", "٢٩٩ ٠١٠١ ١٢٣٤٥٦٧"])
def test_no_part_of_an_id_survives_after_another_number(before, national_id):
    masked, _ = mask_national_ids(f"ID {before}{national_id}, what now?")
    assert masked == "ID [NATIONAL_ID], what now?"


@pytest.mark.parametrize("text", ["Call 01012345678", "Order 123456789012345", "From 4:00 PM to 8:00 PM"])
def test_other_numbers_are_left_alone(text):
    assert mask_national_ids(text) == (text, 0)


def test_policies_split_into_sections():
    sections = rag.load_sections()
    assert len(sections) == 32
    assert sections["SOP-VIS-01 2.1"].heading == "Visiting hours"
    assert {s.doc_id: s.language for s in sections.values()} == {
        "SOP-VIS-01": "en", "SOP-INS-02": "en", "SOP-HR-03": "ar", "SOP-ADM-04": "ar",
    }  # fmt: skip


def test_language_detection():
    assert assistant.detect_language("ما هي مواعيد الزيارة؟") == "ar"
    assert assistant.detect_language("What are the visiting hours?") == "en"
    assert assistant.detect_language("[NATIONAL_ID] ما العمل؟") == "ar"


def test_mcp_server_offers_one_read_only_tool():
    """Starts the real server as a subprocess."""
    (tool,) = assistant.asyncio.run(assistant._list_tools())
    assert tool.name == "check_clinic_hours"
    assert tool.annotations.read_only_hint is True


def test_mcp_tool_returns_hours_closed_days_and_unknown_clinics():
    tuesday = assistant.call_clinic_tool({"clinic": "cardiology", "day": "tuesday"})
    assert tuesday["hours"] == {"tuesday": ["12:00", "18:00"]}
    friday = assistant.call_clinic_tool({"clinic": "cardiology", "day": "friday"})
    assert assistant.clinic_answer(friday, "en").startswith("Cardiology Clinic is closed on Friday")
    unknown = assistant.call_clinic_tool({"clinic": "neurology"})
    assert unknown["found"] is False
    assert "Dental Clinic" in assistant.clinic_answer(unknown, "en")


def test_answers_with_bad_citations_are_rejected():
    fetched = [rag.load_sections()["SOP-VIS-01 2.1"]]
    reply = rag.PolicyAnswer(
        subject="visiting hours", subject_is_covered=True, supported=True,
        answer="4 PM to 8 PM.", source_ids=["SOP-VIS-01 2.1"],
    )  # fmt: skip
    assert rag.check_citations(reply, fetched) == ("4 PM to 8 PM.", fetched)
    changes = [
        {"source_ids": ["SOP-VIS-01 9.9"]}, {"source_ids": []}, {"answer": " "},
        {"supported": False}, {"subject_is_covered": False},
    ]  # fmt: skip
    for change in changes:
        assert rag.check_citations(reply.model_copy(update=change), fetched) is None


def test_daily_limits():
    limit = DailyLimit(total=3, per_address=2)
    assert [limit.take("a") for _ in range(3)] == [True, True, False]  # one address cannot use everything
    assert [limit.take("b") for _ in range(2)] == [True, False]  # the total still applies
