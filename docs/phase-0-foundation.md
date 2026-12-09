# Phase 0: Foundation

> **Done when:** locally, you can create, list and view tickets in the UI; each new ticket gets a category and a summary from a LangChain chain running on the configured model (default Claude Haiku 5.5); and tests pass.
> **Course topic:** chat models, prompt templates, chaining (`prompt | model | parser`), running chains in parallel.
> **Depends on:** nothing. **Estimate:** 3–4 days.
> **Commit:** `feat(phase-0): foundation`.

---

## Why this phase exists
It builds the skeleton everything else plugs into: database, migrations, API, UI, config, tests and the model factory. The AI part stays deliberately simple (the same features as the reference) so later phases change only one thing at a time.

## Scope

### 1. Repository
- Structure as in SPEC §6.2. Root `README.md`, `.gitignore` (Python, Node, `.env*`, `*.pdf`), `docker-compose.yml`.
- `docker-compose.yml`: one service, Postgres with pgvector (`pgvector/pgvector` image) on port 5432, a named volume and a health check. pgvector is unused until Phase 2, but it saves a database switch later.

### 2. Backend setup
- **uv** project in `backend/` (`pyproject.toml` + `uv.lock`, Python 3.14): fastapi, uvicorn, sqlalchemy 2.x, `psycopg[binary]` (psycopg 3), alembic, pydantic-settings, langchain, langchain-openrouter (all chat models); dev group: pytest, httpx. `uv.lock` pins exact versions.
- `core/config.py` (pydantic-settings, reads `backend/.env`):

| Setting | Env var | Default |
|---|---|---|
| `database_url` | `DATABASE_URL` | `postgresql+psycopg://app:app@localhost:5432/maintenance` |
| `openrouter_api_key` | `OPENROUTER_API_KEY` | **the only model key in the project**; without it the app runs and tickets get fallback values |
| `llm_reasoning_effort` | `LLM_REASONING_EFFORT` | `none` (classification needs no reasoning; empty = provider default) |
| `llm_model` | `LLM_MODEL` | `openrouter:anthropic/claude-haiku-5.5` (SPEC §3.1) |
| `llm_temperature` | `LLM_TEMPERATURE` | **unset**; only passed to the model when set (SPEC §3.1) |
| `llm_max_tokens` | `LLM_MAX_TOKENS` | `256` |
| `llm_timeout_s` | `LLM_TIMEOUT_S` | `20` |
| `frontend_origins` | `FRONTEND_ORIGINS` | `http://localhost:3000` (comma-separated) |

- `db.py`: engine (`pool_pre_ping=True`), `SessionLocal`, `Base`, `get_db` dependency. **No connection attempt at import time.**

### 3. Data model + first migration
`tickets` table:

| Column | Type | Notes |
|---|---|---|
| `id` | int PK | |
| `title` | String(255) | required |
| `description` | Text | required, max 2,000 characters (validated in the schema) |
| `priority` | Postgres ENUM `ticket_priority`: `Low` / `Medium` / `High` | user-chosen, default `Low` |
| `status` | Postgres ENUM `ticket_status`: `Pending` / `In Progress` / `Completed` | default `Pending` |
| `category_id` | FK → `categories.id` null, `ON DELETE RESTRICT` | set from the AI's category name |
| `ai_summary` | String(255) null | AI |
| `created_at`, `updated_at` | timestamptz | |

- Enums are native Postgres ENUM types created by the migration (SPEC §6.3).
- `categories` lookup table: `id`, `name` (unique). The migration seeds Plumbing, Electrical, HVAC, Furniture, General.
- Alembic: `alembic init`, `env.py` uses `settings.database_url` + `Base.metadata`. First migration `create tickets`.

### 4. Model factory: `ai/llm.py`
- `get_chat_model(model: str | None = None) -> BaseChatModel`: `ChatOpenRouter(model=model or settings.llm_model, api_key=…, max_tokens=…, timeout=<LLM_TIMEOUT_S in **milliseconds**>, max_retries=0)`, plus `temperature` and `reasoning={"effort": …}` only if set. The OpenRouter `require_parameters` preference is added in Phase 1, where structured output starts (SPEC §3.1). Cached per model string with `functools.lru_cache`. The `model` argument lets the eval scripts compare models without changing env.
- **Lazy**: nothing is created at import time, so tests and the app start without network access. (The reference builds its client when the module is imported, which forces its tests to patch it early.)

### 5. First chains: `ai/prompts.py` + `ai/classify.py`
- `CATEGORY_PROMPT`: the allowed categories come in as a `{categories}` variable (read from the `categories` table); output only the category name; ambiguous → `{fallback}` (General); Arabic input → English category.
- `SUMMARY_PROMPT`: one English sentence of at most 10 words.
- Chains: `CATEGORY_PROMPT | model | StrOutputParser()` and the same for the summary.
- **Run both at once** with `RunnableParallel({"category": …, "summary": …})`. One `invoke` runs both calls concurrently, which halves creation latency compared with the reference's sequential calls.
- Each model call is wrapped in `with_retry(stop_after_attempt=2)`.
- `classify_ticket(description, categories) -> ClassifyResult(category, summary)`:
  - category normalized case-insensitively against the allowed list; unknown → `General`
  - empty summary → `"Maintenance issue reported"`
  - any exception → both fallbacks, logged. **Creating a ticket never fails because of the AI.**

### 6. API (`api/tickets.py`, `api/system.py`)
| Endpoint | Notes |
|---|---|
| `POST /api/tickets` | `TicketCreate {title, description, priority?}` → calls `classify_ticket` → 201 `TicketRead` |
| `GET /api/tickets?skip&limit` | newest first, `{items, total, page, pages}`, limit 1–100 |
| `GET /api/tickets/{id}` | 200 or 404 |
| `GET /api/categories` | the lookup table, in id order |
| `GET /api/stats` | total, most common category, high-priority count |
| `GET /api/health` | `{status: "ok"}`. Does not call the model. |

CORS from `frontend_origins`.

### 7. Frontend
- Next.js (App Router, TypeScript), Tailwind CSS, shadcn/ui; `NEXT_PUBLIC_API_URL` env var.
- One dashboard page: stats cards, a "New ticket" form (title, description, priority; Zod validation), a paginated tickets table (title, category badge, summary, priority, status, created) and a **ticket detail** dialog or page (`/tickets/[id]`).
- Loading, empty and error states.
- `lib/api.ts` typed client; types in `types/index.ts` matching the API schemas.

### 8. Tests
- `conftest.py`: in-memory SQLite (`StaticPool`), `get_db` override, `create_all` per test, and the classifier swapped through FastAPI's `get_classifier` dependency (no patching).
- API: create 201 + AI fields; 422 on missing or too-long fields; list pagination + newest-first; detail 200/404; stats on empty and seeded data; health.
- `test_classify.py` with a LangChain fake chat model: valid category; lowercase → normalized; unknown text → General; empty summary → default; model raises → fallbacks after a bounded number of attempts; a category added to the table reaches the prompt.

### 9. Docs (in the same commit)
- README: what it is, architecture sketch, setup (`docker compose up -d`, `alembic upgrade head`, `uvicorn`, `npm run dev`), env vars.
- `docs/architecture-decisions.md` with the first records: FastAPI + SQLAlchemy + Alembic; Postgres + pgvector from day one; one OpenRouter key for all models through LangChain's `ChatOpenRouter`, with the SPEC §3.1 shortlist (why a gateway instead of separate provider keys: one bill, easy model comparison; trade-off: ~5.5% credit fee, routing variance); enums as strings.
- `docs/prompts.md`: the category and summary prompts and why each rule exists.

### 10. Ops
- One OpenRouter key **with a spending limit** (about $10 of credit covers the project; SPEC §6.6). `.env` is git-ignored; `.env.example` is committed.

## Out of scope
- Structured output, location and equipment, LangSmith (Phase 1).
- Updating tickets (Phase 3).
- Deploying anywhere (Phase 8).

## Acceptance criteria
- [ ] Fresh clone → `docker compose up -d` → `alembic upgrade head` → backend + frontend run, following only the README.
- [ ] Creating an English and an Arabic ticket both give a valid English category and summary.
- [ ] The two AI calls run in parallel (one `RunnableParallel` invoke).
- [ ] With the model unreachable (wrong key), tickets are still created with fallback values.
- [ ] Changing `LLM_MODEL` switches the model with no code change.
- [ ] `pytest` passes; no test makes a network call.
- [ ] Squashed into one commit: `feat(phase-0): foundation`.

## Risks
| Risk | Mitigation |
|---|---|
| The model adds extra text or punctuation around the category | Normalization + fallback now; structured output fixes it in Phase 1. |
| Default reasoning effort adds latency and output tokens to a one-word task | Set the lowest effort the provider allows (SPEC §3.1). Check the integration's docs for the parameter name. |
| Sending `temperature` causes 400s on current Claude models | `temperature` is unset by default and passed only when configured. |
| Time sink on UI polish | Use shadcn defaults. Polish belongs in Phase 7/8. |
