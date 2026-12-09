# Maintenance Operations Assistant

An AI assistant for building maintenance requests, built from scratch with **LangChain** and **LangGraph**, one phase at a time.

Submit a request in English or Arabic, and the assistant categorizes and summarizes it. Later phases add structured extraction, follow-up questions, troubleshooting from equipment manuals with citations, technician suggestions and manager approval. See the [master spec](docs/SPEC.md) for the full plan.

> **Status:** Phase 0 (foundation). Runs locally only; deployment comes in Phase 8.

## Architecture

```
Next.js (frontend/)  ──HTTP──▶  FastAPI (backend/)  ──▶  Postgres + pgvector (Docker)
                                      │
                                      └── LangChain ──▶ OpenRouter ──▶ Claude Haiku 5.5 (default)
```

- **Backend:** FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, managed with **uv**.
- **AI:** two LangChain chains (category + summary) run in parallel with `RunnableParallel`. The allowed categories come from the `categories` table, so adding one needs no code change. Every model is reached through **one OpenRouter key**, and the model is a config value ([SPEC §3.1](docs/SPEC.md#31-model-shortlist)).
- **Frontend:** Next.js (App Router), Tailwind CSS, shadcn/ui, React Hook Form + Zod.
- **Database:** Postgres with pgvector in Docker. pgvector is used from Phase 2.

If the model is unreachable, tickets are still created with a fallback category (`General`) and summary.

## Run locally

Requirements: [uv](https://docs.astral.sh/uv/), Node.js 20+, Docker.

```bash
# 1. Database
docker compose up -d

# 2. Backend (http://localhost:8000, API docs at /docs)
cd backend
cp .env.example .env          # then set OPENROUTER_API_KEY
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload

# 3. Frontend (http://localhost:3000), in a second terminal
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

## Environment variables

| Variable | Where | Default | Notes |
|---|---|---|---|
| `DATABASE_URL` | backend | `postgresql+psycopg://app:app@localhost:5432/maintenance` | psycopg 3 driver |
| `OPENROUTER_API_KEY` | backend | — | The only model key. Set a spending limit on it. |
| `LLM_MODEL` | backend | `anthropic/claude-haiku-5.5` | Any OpenRouter model slug |
| `LLM_MAX_TOKENS` | backend | `256` | |
| `LLM_TIMEOUT_S` | backend | `20` | Per model call |
| `LLM_REASONING_EFFORT` | backend | `none` | `none` … `xhigh`; empty means the provider default |
| `LLM_TEMPERATURE` | backend | unset | Only sent when set |
| `FRONTEND_ORIGINS` | backend | `http://localhost:3000` | CORS, comma-separated |
| `NEXT_PUBLIC_API_URL` | frontend | `http://localhost:8000` | Backend base URL |

## Tests

```bash
cd backend
uv run pytest                  # unit + API tests: SQLite in memory, fake models, no network
uv run pytest -m integration   # migrations against the Docker Postgres (uses a separate *_test database)
```

```bash
cd frontend
npm run lint && npm run build
```

## API

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/tickets` | Create a ticket; the AI adds category + summary |
| `GET` | `/api/tickets?skip&limit` | Paginated list, newest first |
| `GET` | `/api/tickets/{id}` | Ticket detail |
| `GET` | `/api/categories` | Categories (a lookup table; add rows to add categories) |
| `GET` | `/api/stats` | Total, most common category, high-priority count |
| `GET` | `/api/health` | Liveness (no database or model call) |

## Docs

- [Master spec](docs/SPEC.md) and one spec per phase in [docs/](docs/)
- [Architecture decisions](docs/architecture-decisions.md)
- [Prompts and the reasoning behind them](docs/prompts.md)
