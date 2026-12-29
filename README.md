# Hospital Staff Assistant

A small bilingual assistant for hospital staff. Ask about hospital policies or clinic hours in Arabic or English, and it answers in the same language and shows its source.

**[Try the live demo](https://web-production-161aee95.up.railway.app)** · [Watch the demo video](docs/demo.mp4)

![An Arabic question answered from an English policy, with the source section open](docs/screenshot.png)

This is a portfolio prototype, not production software. The hospital, policies and clinic hours are fictional, and it gives no medical advice.

## What it does

- **Answers across languages.** An Arabic question can be answered from an English policy, and the other way round.
- **Shows its source.** Each policy answer links to the exact section, so staff can check it.
- **Says when it doesn't know.** If the policies don't cover the question, it refuses.
- **Looks up clinic hours** with a read-only tool on an MCP (Model Context Protocol) server.
- **Hides National IDs.** 14-digit numbers, in 0-9 or ٠-٩ digits, are masked before anything is sent to the AI model.

## How it works

```
question → mask National IDs → route ─┬→ policy search (RAG) → answer + cited section, or refusal
                                      └→ MCP tool            → clinic hours from clinics.json
```

1. **Mask.** `masking.py` replaces National IDs. Nothing after this step sees the original text.
2. **Route.** The model is given the MCP tool's description. If it chooses to call the tool, the question goes to the clinic lookup. Otherwise it goes to the policies.
3. **Search.** The four policies are split into 32 sections, stored as multilingual embeddings in a local Chroma database. The five closest sections are fetched.
4. **Answer.** The model may use only those sections. It must first say whether they cover the subject, then answer and list its sources.
5. **Check.** The code rejects any answer that cites no source, or a source that was not fetched.

Clinic replies are written by code from the tool's result, so the model cannot change the hours.

| File | Purpose |
|---|---|
| `app.py` | Streamlit chat page |
| `assistant.py` | Routing, MCP client and clinic replies |
| `rag.py` | Policy search, answers and citation check |
| `mcp_server.py` | MCP server with the `check_clinic_hours` tool |
| `masking.py`, `limits.py` | National ID masking, usage limits |
| `policies/`, `clinics.json` | Fictional data: two English and two Arabic policies, five clinics |

## Run it locally

You need Python 3.12 and an OpenAI API key.

```
python -m venv .venv
.venv\Scripts\activate          # macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS or Linux: cp .env.example .env
```

Add your key to `.env`, then:

```
streamlit run app.py
```

## Tests

```
pip install -r requirements-dev.txt
python -m pytest                # smoke tests, no API key needed
python checks/run_checks.py     # 12 real questions, uses the API
```

The 12 recorded checks cover same-language and cross-language answers, refusals, the clinic lookup and ID masking. The masking check searches the real outgoing requests for the ID. **[See the latest results](checks/results.md).** They show that the main paths work. Twelve questions are too few to measure accuracy.

## Known limits

- **One thing at a time.** A question about both a clinic and a policy gets only the clinic answer.
- **No memory.** Each question is answered on its own, so follow-up questions need the full context.
- **Masking covers only 14-digit National IDs.** Names, phone numbers and other personal data are not masked. A long number written next to an ID is hidden with it. This is not a full privacy solution.
- **The usage limits are basic.** The live demo allows 15 questions per visit, 40 per day from one network address and 150 per day in total. The daily counts are kept in memory and reset if the app restarts.
- **No login, audit log or real hospital systems.** A real deployment would need all three.

## Built with

Python, Streamlit, OpenAI API (`gpt-4.1-mini`, `text-embedding-3-large`), Chroma and the MCP Python SDK. Developed with an AI coding agent (Claude Code) from a written requirements document.
