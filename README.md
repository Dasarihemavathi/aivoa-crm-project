# AI-First CRM — HCP Module: Log Interaction Screen

A conceptual + working implementation of the "Log Interaction Screen" for a
Healthcare Professional (HCP) CRM used by pharma field representatives. The
screen offers two equivalent ways to log a visit: a **structured form** and
a **conversational chat interface** backed by a **LangGraph** agent calling
a **Groq**-hosted LLM.

```
├── backend/     FastAPI + SQLAlchemy + LangGraph + Groq
└── frontend/    React + Redux Toolkit
```

## 1. Product framing

Field reps meeting HCPs (doctors) need to capture a visit's details quickly,
often standing in a hospital corridor. Typing into a rigid form is slow;
reps prefer to just say/type what happened. This screen lets them do either:
type free text ("Met Dr. Sharma, discussed OncoBoost efficacy, she was
positive, shared the Phase III PDF, will follow up in 2 weeks") and have it
parsed into the same structured record a manually-filled form would produce,
or fill the form directly. Both paths write to the same `interactions` table
so downstream reporting/analytics don't care which path was used.

## 2. Role of the LangGraph agent

The agent sits behind the chat panel and is the single entry point for every
natural-language message a rep sends. Its job is **intent routing +
execution**: a rep never has to know the underlying data model or which
"mode" they're in — they just describe what happened or ask a question, and
the agent figures out which capability to invoke.

Concretely, the graph is: `START → route (LLM classifies intent) → one of 5
tool nodes → END`. The router is a small, focused LLM call (not a rules
engine) so it generalizes to phrasing the rep didn't anticipate — "log that I
just met...", "actually change the sentiment on that to neutral", "what did
we discuss with him last time", "what should I do next", "any brochures on
CardioSafe" all land on the right tool without hard-coded keyword matching.
Each tool node itself may also call the LLM (for extraction, summarization,
or drafting follow-up suggestions) and/or the database, then returns an
updated state that FastAPI turns into the chat reply.

## 3. The five LangGraph tools

All defined in `backend/app/agent/tools.py`, registered in
`backend/app/agent/graph.py`.

| Tool | Purpose |
|---|---|
| **`log_interaction`** *(required)* | Takes the rep's free text, sends it to Groq (`gemma2-9b-it`) with a structured-extraction prompt, gets back JSON (`interaction_type`, `topics_discussed`, `sentiment`, `outcomes`, `follow_up_actions`, mentioned materials/samples), and writes a new `Interaction` row. The raw text and the raw LLM JSON are both persisted for audit/debugging. |
| **`edit_interaction`** *(required)* | Loads the most recently logged interaction, sends the current record + the rep's requested change to the LLM, gets back only the fields that should change, and patches the row (`PATCH`, not full overwrite). |
| **`get_hcp_history`** | Pulls the last 5 interactions for the selected HCP so the rep (or another tool, like `suggest_followups`) has grounding context — "what did we talk about last time". |
| **`suggest_followups`** | Combines the latest note with recent history and asks the LLM for 2–4 concrete next-best-actions (e.g. "send the Phase III PDF", "schedule a follow-up in 2 weeks"). Mirrors the "AI Suggested Follow-ups" list in the mock. |
| **`search_materials`** | Extracts likely product/brochure names from the rep's message via the LLM, then does a catalog lookup (`materials` / `samples` tables) and reports matches — so a rep can ask "do we have anything on OncoBoost?" without leaving the chat. |

`llama-3.3-70b-versatile` is used for the router (better judgment on
ambiguous phrasing); `gemma2-9b-it` is used for the extraction-heavy tool
calls (fast, cheap, good enough for structured output). Both are
configurable in `.env`. `app/core/llm.py` automatically falls back to the
other model if one call fails.

## 4. Tech stack

- **Frontend:** React 18, Redux Toolkit, Vite, Google Inter font, plain CSS with design tokens (no CSS framework).
- **Backend:** FastAPI, SQLAlchemy 2.0 (works with Postgres or MySQL — swap one line in `.env`), Pydantic v2.
- **AI:** LangGraph for the agent graph, Groq API for LLM calls.
- **DB:** Postgres or MySQL (schema auto-created on first run via SQLAlchemy; use Alembic for real migrations in production).

## 5. Running it locally

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # then fill in GROQ_API_KEY and DATABASE_URL
python seed.py               # creates tables + demo HCPs/materials/samples
uvicorn app.main:app --reload --port 8000
```

API docs available at `http://localhost:8000/docs`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

App available at `http://localhost:5173` (proxies `/api` calls to the
backend on port 8000 — see `vite.config.js`).

### Database

Either works out of the box — just point `DATABASE_URL` in `backend/.env` at
one of:

```
# Postgres
DATABASE_URL=postgresql+psycopg2://crm_user:crm_pass@localhost:5432/hcp_crm
# MySQL
DATABASE_URL=mysql+pymysql://crm_user:crm_pass@localhost:3306/hcp_crm
```

## 6. API surface

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/hcps` | List/search HCPs |
| `POST` | `/api/hcps` | Create an HCP |
| `GET` | `/api/interactions?hcp_id=` | List interactions (structured-form path + history) |
| `POST` | `/api/interactions` | Create an interaction from the structured form |
| `PATCH` | `/api/interactions/{id}` | Edit an interaction from the structured form |
| `POST` | `/api/chat` | Send a free-text message to the LangGraph agent (chat path) |

## 7. What's conceptual vs. built

This is an assignment-scoped implementation: the LangGraph agent, all 5
tools, the FastAPI CRUD layer, the DB schema, and the full React/Redux UI
(structured form + chat panel, matching the provided mock) are implemented
and runnable end-to-end. Things intentionally left as documented next steps
rather than built: authentication/authorization, voice-note transcription
(the form has a placeholder for it), Alembic migrations, and a
production-grade LangGraph checkpointer for multi-turn memory (currently
each `/api/chat` call is stateless per request — `thread_id` is threaded
through for when persistent checkpointing is added).
