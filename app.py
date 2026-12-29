"""Streamlit chat page. Run with: streamlit run app.py"""

import logging

import streamlit as st

import rag
from assistant import DAYS_AR, Reply, ask, tool_definitions
from limits import MAX_QUESTION_CHARS, QUESTIONS_PER_VISIT, DailyLimit

EXAMPLES = {
    "Arabic question, English policy": "ما هي مواعيد زيارة المرضى في الأقسام العادية؟",
    "Clinic hours": "When is the cardiology clinic open on Tuesday?",
    "Not in the policies": "What is on the cafeteria menu today?",
    "Hidden National ID": "رقمي القومي ٢٩٩٠١٠١١٢٣٤٥٦٧، ما المستندات المطلوبة لفتح ملف الدخول؟",
}

st.set_page_config(page_title="Hospital Staff Assistant", page_icon=":material/local_hospital:", layout="centered")
st.html("<style>[class*='st-key-rtl'], [class*='st-key-rtl'] * {direction: rtl; text-align: right !important;}</style>")


@st.cache_resource(show_spinner="Preparing the policy search...")
def prepare() -> DailyLimit:
    """Runs once when the app starts: build the index, start-check the MCP server, create the shared limit."""
    rag.policy_index()
    tool_definitions()
    return DailyLimit()


def visitor_address() -> str:
    """The visitor's network address. Railway's proxy sets X-Real-IP; locally there is no proxy."""
    return st.context.headers.get("X-Real-IP") or st.context.ip_address or "local"


def text_block(text: str, language: str, key: str) -> None:
    """Show text, right to left when it is Arabic."""
    with st.container(key=f"{'rtl' if language == 'ar' else 'ltr'}-{key}"):
        st.markdown(text, width="stretch")


def scroll_to_latest(count: int) -> None:
    """Bring the newest question into view. The count makes the script run again for each reply."""
    st.html(
        f"""<script>
        // reply {count}
        setTimeout(() => {{
            const questions = document.querySelectorAll("[class*='st-key-rtl-q-'], [class*='st-key-ltr-q-']");
            const last = questions[questions.length - 1];
            if (last) last.closest("[data-testid='stChatMessage']").scrollIntoView({{behavior: "smooth", block: "start"}});
        }}, 150);
        </script>""",
        unsafe_allow_javascript=True,
    )


def show_hours(reply: Reply, key: str) -> None:
    arabic = reply.language == "ar"
    rows = []
    for day, hours in reply.clinic["hours"].items():
        # Words instead of a dash: "10:00 - 18:00" reads backwards in right-to-left text.
        if arabic:
            rows.append(f"| {DAYS_AR[day]} | {f'من {hours[0]} إلى {hours[1]}' if hours else 'مغلقة'} |")
        else:
            rows.append(f"| {day.capitalize()} | {f'{hours[0]} to {hours[1]}' if hours else 'Closed'} |")
    header = "| اليوم | المواعيد |" if arabic else "| Day | Hours |"
    text_block("\n".join([header, "|---|---|", *rows]), reply.language, key)


def show_reply(reply: Reply, key: str) -> None:
    with st.chat_message("user", avatar=":material/person:"):
        text_block(reply.question, reply.language, f"q-{key}")
        if reply.masked_ids:
            st.caption(":material/lock: National ID hidden before the question was sent to the AI model.")
    with st.chat_message("assistant", avatar=":material/local_hospital:"):
        text_block(reply.answer, reply.language, f"a-{key}")
        if reply.clinic and reply.clinic["found"] and len(reply.clinic["hours"]) > 1:
            show_hours(reply, f"h-{key}")
        for section in reply.sources:
            with st.expander(f"Source: {section.doc_title}, section {section.number}", icon=":material/description:"):
                text_block(f"**{section.heading}**\n\n{section.text}", section.language, f"s-{key}-{section.id}")
        if reply.route == "clinic":
            st.caption(":material/schedule: Source: clinic schedule, read with the MCP tool `check_clinic_hours`.")
        if reply.route == "refused":
            st.caption(":material/block: No supporting policy section was found, so no answer was given.")


def show_sidebar() -> None:
    with st.sidebar:
        st.subheader("Policies it can read")
        st.caption("Open one to check an answer against the original.")
        documents: dict[str, list[rag.Section]] = {}
        for section in rag.load_sections().values():
            documents.setdefault(section.doc_id, []).append(section)
        for doc_id, sections in documents.items():
            with st.expander(sections[0].doc_title):
                body = "\n\n".join(f"**{s.number} {s.heading}**\n\n{s.text}" for s in sections)
                text_block(body, sections[0].language, f"doc-{doc_id}")
        st.subheader("Clinics it can look up")
        st.write("Cardiology, pediatrics, dermatology, orthopedics and dental.")
        st.subheader("About this demo")
        st.write(
            "A portfolio prototype. The hospital, policies and clinic hours are fictional. "
            "It gives no medical advice. Please don't enter real personal data."
        )


daily_limit = prepare()
replies: list[Reply] = st.session_state.setdefault("replies", [])
st.session_state.setdefault("asked", 0)

show_sidebar()
st.title("Hospital Staff Assistant")
st.write("Ask about hospital policies or clinic hours, in Arabic or English. Every policy answer shows its source.")

picked = None
with st.container(horizontal=True):
    for label, example in EXAMPLES.items():
        if st.button(label, help=example):
            picked = example

for number, reply in enumerate(replies):
    show_reply(reply, str(number))
if replies:
    scroll_to_latest(len(replies))

typed = st.chat_input("Ask in Arabic or English  |  اسأل بالعربية أو الإنجليزية", max_chars=MAX_QUESTION_CHARS)
question = typed or picked

if question and question.strip():
    if st.session_state.asked >= QUESTIONS_PER_VISIT:
        st.warning(f"This demo allows {QUESTIONS_PER_VISIT} questions per visit. Thank you for trying it.")
    elif not daily_limit.take(visitor_address()):
        st.warning("Today's question limit for this demo has been reached. Please come back tomorrow.")
    else:
        st.session_state.asked += 1
        try:
            with st.chat_message("assistant", avatar=":material/local_hospital:"), st.spinner("Checking..."):
                reply = ask(question)
        except Exception as error:  # show a plain message; log only the type, never the question
            logging.error("Question failed: %s", type(error).__name__)
            st.error("Something went wrong while answering. Please try again in a moment.")
        else:
            replies.append(reply)
            st.rerun()
