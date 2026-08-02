# Cravent AI Marketing Operating System — Backend

Production-ready AI-assisted lead management system for **Cravent** (Business
Growth Partner Agency, Puducherry). Built with **FastAPI + CrewAI + MongoDB**.

> AI Layer responsibility (Intern 1): Lead Intelligence, Research, Proposal, and
> Communication agents with mandatory human (CEO) approval before anything is
> sent.

---

## Architecture

```
backend/
├── app/
│   ├── core/        # config, logging, exceptions, LLM provider factory
│   ├── agents/      # CrewAI agents (BaseAgent + 4 concrete agents)
│   ├── prompts/     # prompt templates (one module per agent)
│   ├── schemas/     # Pydantic models — the single source of truth for data
│   ├── services/    # business logic (orchestrates agents + repositories)
│   ├── database/    # MongoDB connection + repositories
│   ├── workflows/   # CrewAI crew + task orchestration
│   ├── utils/       # pricing packages, legal clauses, validators
│   ├── api/         # FastAPI routers
│   └── main.py      # FastAPI app factory
├── tests/
├── main.py          # dev entry point (python main.py)
└── requirements.txt
```

### Key design decisions
- **Swappable LLM**: All agents get their model from `app/core/llm.py`. Change
  provider with one line in `.env` (`LLM_PROVIDER` + `LLM_MODEL`). Default is
  Gemini 2.0 Flash (free); upgrade to Claude/GPT-4o later with no code changes.
- **Structured output only**: Every agent returns a validated Pydantic model
  via CrewAI `output_pydantic` — no free-form responses.
- **Human approval mandatory**: No proposal or communication is ever sent
  without CEO approval (enforced by the approval workflow).

---

## Setup

```powershell
# 1. From the backend/ folder, create and activate a virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your local config
Copy-Item .env.example .env
# (Fill in MONGODB_URI, GEMINI_API_KEY, TAVILY_API_KEY as you reach each step)

# 4. Run the server
python main.py
```

Then open:
- API docs:  http://localhost:8000/docs
- Health:    http://localhost:8000/health

---

## Build Progress (step-by-step)

| Step | Scope | Status |
|------|-------|--------|
| 1 | Foundation & agent architecture | ✅ |
| 2 | MongoDB connection | ⬜ |
| 3 | Pydantic schemas | ⬜ |
| 4 | Core utilities (pricing, legal clauses) | ⬜ |
| 5 | Database repositories | ⬜ |
| 6 | Lead Intelligence Agent | ⬜ |
| 7 | Research Agent | ⬜ |
| 8 | Proposal Agent | ⬜ |
| 9 | Communication Agent | ⬜ |
| 10 | Approval workflow | ⬜ |
| 11 | CrewAI full pipeline | ⬜ |
| 12 | Integration tests | ⬜ |

---

## Testing

```powershell
pytest -q
```
