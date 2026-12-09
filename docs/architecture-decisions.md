# Architecture Decisions

Short records of the decisions that shape the project: context, decision, and the trade-off accepted.

---

## FastAPI + SQLAlchemy 2 + Alembic, managed with uv (Phase 0)

**Context.** A Python backend is needed, because the LangChain/LangGraph course and its tooling are Python-first. The schema will change in almost every phase.

**Decision.** FastAPI for the API, SQLAlchemy 2 (typed `Mapped` models) for data access, Alembic for every schema change from the first table, and **uv** for dependencies (`pyproject.toml` + `uv.lock`).

**Why.** FastAPI gives validation through Pydantic, dependency injection (the tests swap the database and the AI classifier this way) and generated API docs. Alembic from day one means no `create_all` at import time and a reviewable history of each phase's schema changes. uv is fast, locks exact versions, and runs commands without activating a virtualenv (`uv run …`).

**Trade-off.** Migrations are written by hand. An integration test (`pytest -m integration`) checks they match the models.

## Postgres + pgvector from day one (Phase 0)

**Context.** Phase 2 needs a vector store, and Phases 5–6 need a place to save LangGraph state.

**Decision.** One Postgres, with the pgvector extension, run in Docker locally (Neon in Phase 8). Tickets, vectors and graph state all live there. The driver is **psycopg 3**, which `langchain-postgres` and the LangGraph Postgres saver also use.

**Trade-off.** Docker is needed for local development. Unit tests still run on in-memory SQLite, so `pytest` alone needs no Docker.

## One OpenRouter key for every model, through LangChain (Phase 0)

**Context.** The project should compare models with its own evals, and the owner wants to pay for **one** API key.

**Decision.** All chat models (and, from Phase 2, embeddings) go through OpenRouter with one key, using `langchain-openrouter`'s `ChatOpenRouter`. The model is a config value (`LLM_MODEL`); the default is Claude Haiku 5.5. See the shortlist in [SPEC §3.1](SPEC.md#31-model-shortlist).

**Why.** One account, one bill, one spending limit. Switching models is a one-line config change, which makes model comparisons in the evals cheap to run. LangChain keeps the code independent of any provider SDK.

**Trade-offs.** About a 5.5% fee when buying OpenRouter credits (token prices have no markup). A model can be served by several providers with different feature support, so requests that need structured output or tools set `require_parameters: true` (Phase 1+).

**Settings rules.** The model factory is lazy and cached, so importing the app makes no network calls. **`ChatOpenRouter`'s `timeout` is in milliseconds**, so `LLM_TIMEOUT_S` is converted. Passing seconds gave a 20 ms timeout, and every call failed. Its `max_retries` is not an attempt count but a backoff window of about 150 s per unit, so it is set to `0`. Retries happen in the chain instead (`with_retry(stop_after_attempt=2)`), which keeps the worst case near 2 × `LLM_TIMEOUT_S`. `temperature` is only sent when configured, because current Claude models reject non-default sampling. Reasoning effort defaults to `none` for classification, because reasoning tokens are billed as output.

## Enums as native Postgres ENUM types (Phase 0)

**Context.** `priority` and `status` have small, fixed sets of values that the code branches on, defined as Python `StrEnum`s.

**Decision (owner).** Each one is a native Postgres ENUM type, named `<table>_<field>` (`ticket_priority`, `ticket_status`). It stores the readable values (`"In Progress"`), not the Python member names. The types are created in migrations.

**Why.** The database itself rejects invalid values, whatever writes to it, and the schema documents the allowed values (`\dT+ ticket_*`).

**Trade-offs.** Adding a value needs a migration (`ALTER TYPE … ADD VALUE`); removing or renaming one needs the type rebuilt. Alembic autogenerate doesn't notice value changes, so the integration test (`pytest -m integration`) checks that the database labels match the code. Dropping a table doesn't drop its types, so downgrades drop them explicitly.

## Categories as a lookup table (Phase 0)

**Context.** Categories are an open-ended list: a building may need "Elevators" or "Roofing" later. The code never branches on a specific category, except for the `General` fallback.

**Decision (owner).** A `categories` table (`id`, `name` unique), seeded by the first migration, referenced by `tickets.category_id` (`ON DELETE RESTRICT`). The classifier receives the current names from the table and puts them into the prompt. `GET /api/categories` lists them.

**Why.** Adding a category is one INSERT: no migration, no code change, no redeploy, and the AI starts using it on the next ticket. Later phases reference categories by foreign key too: manuals in Phase 2, technician skills in Phase 4.

**Trade-offs.** One extra query per ticket creation (a few rows). Renaming a category changes the label on old tickets, which is usually what you want. `General` must not be deleted; if it is missing, unclassifiable tickets get no category instead of failing.

## AI failure never fails a request (Phase 0)

**Decision.** `classify_ticket` never raises. Any model error, timeout or missing key returns the fallback (`General`, "Maintenance issue reported"), and the error is logged. Unexpected replies are normalized: case and punctuation are ignored, and a reply naming exactly one category is accepted.

**Why.** Creating a ticket is the core action; the AI is an enhancement. Phase 1 adds an `ai_status` column so fallbacks become visible and measurable.

## Category and summary run in parallel (Phase 0)

**Decision.** The two chains are combined with `RunnableParallel`, so one `invoke` runs both model calls concurrently.

**Why.** Ticket creation waits for the AI. Running the calls together makes it take about as long as the slower call, not the sum of both. Phase 1 replaces both calls with one structured extraction.
