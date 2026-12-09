# Maintenance Operations Assistant: Master Spec

> A new project built **from scratch** with LangChain/LangGraph, one phase at a time.
> [`Walaa-Volidis/maintenance-tracker-ai`](https://github.com/Walaa-Volidis/maintenance-tracker-ai) is a **reference only**: no code is copied, and we improve on its ideas.
> Each phase has its own spec, `docs/phase-N-*.md`. This file holds what is shared across phases.

---

## 1. Goal

Build a **maintenance operations assistant** that:

1. Extracts structured information from a request: category, location, equipment and missing details.
2. Asks follow-up questions when details are missing.
3. Suggests troubleshooting steps from equipment manuals and similar resolved tickets, with citations.
4. Proposes a technician using backend tools.
5. Pauses for manager approval before anything is dispatched.
6. Is measured with evaluation sets, so quality is a number, not an impression.

There are two goals:
- **Learning:** practice each major part of the LangChain course (chains, structured output, RAG, tools/agents, LangGraph, LangSmith) in a codebase we own end to end.
- **Portfolio:** an original project with measured results and documented trade-offs.

## 2. The reference project and what we do differently

| Area | Reference (`maintenance-tracker-ai`) | This project |
|---|---|---|
| AI calls | Two separate Groq calls returning free text, checked against a list by hand | LangChain chains → one validated **structured** extraction → RAG, agent and graphs |
| Model | Groq, Llama 3.3 70B, hard-coded | **Provider-agnostic**: model set in config, chosen by our own evals (default Claude Haiku 5.5) |
| Endpoints | Create, list, stats only (no detail, no updates) | Full ticket lifecycle: detail, status, resolution, assignment, audit |
| Schema | `create_all` at import time; Postgres ENUMs holding the Python member *names* (`IN_PROGRESS`) | **Alembic from day one**; Postgres ENUM types holding the readable *values* (`In Progress`), created and changed only in migrations |
| DB driver | psycopg2 | **psycopg 3** (required by `langchain-postgres` and the LangGraph Postgres saver) |
| Priority | User-chosen only | User-chosen, **plus** an AI suggestion that never overwrites it |
| Quality | Unit tests with mocked AI | Unit tests **plus** eval sets that measure model quality |
| Deploy | Vercel from the start | Local only until every phase is done, then Vercel (Phase 8) |

## 3. Stack

| Concern | Choice | Notes |
|---|---|---|
| Backend | Python 3.14, FastAPI, SQLAlchemy 2.x, Pydantic v2, pydantic-settings | Managed with **uv** (`pyproject.toml` + `uv.lock`); commands run with `uv run`. |
| Frontend | Next.js (App Router), React, Tailwind CSS, shadcn/ui, React Hook Form + Zod | |
| Database | **Postgres + pgvector** in Docker locally; Neon in Phase 8 | One database for tickets, vectors and LangGraph state. |
| Migrations | Alembic | Starting in Phase 0. |
| Model access | **One OpenRouter key (`OPENROUTER_API_KEY`) for every model, chat and embeddings** | One account, one bill, one spending limit. No markup on token prices; OpenRouter charges a fee when buying credits (about 5.5%). |
| Chat model | **Default `anthropic/claude-haiku-5.5`**; any model from the §3.1 shortlist | `ChatOpenRouter` from `langchain-openrouter`, with the OpenRouter slug in `LLM_MODEL`. Changing model is a config change only. |
| Embeddings | `openai/text-embedding-3-small` **through OpenRouter** *(default; see D2)* | OpenRouter's embeddings endpoint (`/api/v1/embeddings`) through `langchain-openai`'s `OpenAIEmbeddings` with `base_url` set to OpenRouter. 1536 dimensions, ~$0.02 per 1M tokens. |
| Vector store | pgvector through `langchain-postgres` | |
| Workflows | LangGraph + Postgres checkpointer | |
| Tracing / evals | LangSmith | Synthetic data only; traces leave the machine. |
| Tests | pytest, httpx TestClient | |
| Deploy | Vercel + Neon, **Phase 8 only** | |

### 3.1 Model shortlist

What the system needs from a model: reliable **structured output** (Phase 1), **Arabic** understanding and generation (Phases 1, 5), answers **grounded in retrieved text** (Phases 2–3), **multi-step tool calling** (Phase 4), low latency (serverless deploy) and low cost. The Phase 1 eval picks the default; Phase 4 may pick a separate `AGENT_MODEL`; Phase 7 confirms both.

| Role | Model | Price in / out per 1M tokens | Why it's on the list |
|---|---|---|---|
| **Default** | Claude Haiku 5.5 (`openrouter:anthropic/claude-haiku-5.5`) | $0.10 / $0.50 | Cheapest tier, with strong structured output and tool use. Whether strict JSON-schema output works through OpenRouter's Anthropic route is checked in the Phase 1 eval (fallback rate). |
| Contender | Qwen3.8 Flash | ~$0.15 / $0.47 | Open-weight model at a similar price. |
| Contender | GPT-5.4 nano | $0.20 / $1.25 | OpenAI's cheapest current model, aimed at extraction and classification. Higher output price. |
| Floor (optional) | gpt-oss-20b | ~$0.01 / $0.03 | Shows how far "almost free" gets. Likely weaker on Arabic and agents. |
| Ceiling (evals only) | Claude Sonnet 5.5 | $2 / $10 | Upper bound for the comparison tables, and the judge model in Phase 7. Not used for app traffic. |

All models are reached through OpenRouter with the same key. Slugs come from each model's OpenRouter page (D1); only `anthropic/claude-haiku-5.5` is confirmed so far. Prices checked December 2026 (Haiku from its OpenRouter page; others from provider list prices and aggregators). Re-check them before Phase 1. Excluded: Gemini Flash-Lite (3.5 costs $0.30 / $2.50 with thinking tokens billed as output; the cheaper 2.5 is an older generation), larger "mini" or "Flash" tiers (3–10× the price for a task the evals should show the cheap tier handles), and DeepSeek V4.1 Flash (~$0.15 / $0.60; can be added to the eval if a contender fails).

**Model settings rules:**
- On requests that use structured output or tools, set OpenRouter's provider preference `require_parameters: true`, so they are only routed to providers that support those parameters. Check how `langchain-openrouter` passes provider preferences in Phase 0.
- Never send `temperature` by default. Current Claude models reject non-default sampling values with a 400. `LLM_TEMPERATURE` is optional and only passed when set.
- Reasoning ("thinking") is billed as output tokens. For extraction and classification, set the lowest reasoning effort the model allows. Measure the effect on accuracy and cost in the eval.

## 4. Phases

| # | Phase | Course topic | Done when… | Est. effort |
|---|---|---|---|---|
| 0 | [Foundation](phase-0-foundation.md) | Chat models, prompt templates, chains | Tickets can be created, listed and viewed locally, with a LangChain category + summary. | 3–4 days |
| 1 | [Structured intake + first eval](phase-1-structured-intake.md) | Structured output, LangSmith tracing | One validated extraction per ticket, shown in the UI, with measured accuracy. | 3–4 days |
| 2 | [Equipment-manual RAG](phase-2-manuals-rag.md) | Loaders, splitters, embeddings, vector stores, retrievers | Troubleshooting steps cite manual pages, or say nothing relevant was found. | 4–5 days |
| 3 | [Similar resolved tickets](phase-3-similar-tickets.md) | Similarity search, reusing the RAG pipeline | Closed tickets with resolution notes help later similar tickets. | 2–3 days |
| 4 | [Tools + technician suggestion](phase-4-tools-assignment.md) | Tools, tool calling, agents | An explained technician proposal; the agent writes nothing. | 3–4 days |
| 5 | [Intake workflow with follow-up questions](phase-5-intake-workflow.md) | LangGraph state, branching, interrupts, saved state | Incomplete requests get follow-up questions; the conversation survives a refresh. | 4–5 days |
| 6 | [Manager approval + dispatch](phase-6-approval-dispatch.md) | LangGraph human approval, multi-step workflows | Nothing is dispatched without approval; every decision is audited. | 3–4 days |
| 7 | [Evaluation + hardening](phase-7-evals-hardening.md) | LangSmith datasets and experiments | Model comparison, injection tests and rate limits are done; README results are written. | 3–4 days |
| 8 | [Deploy](phase-8-deploy.md) | — | Running on Vercel + Neon, smoke-tested, demo video recorded. | 1–2 days |

Effort estimates are rough and assume part-time work alongside the course. Phases are strictly sequential.

**Later, not planned yet:** a voice front-end (LiveKit).

## 5. Commits and definition of done

**One phase = one commit on `main`.**
- Work happens on a branch `phase-N-<slug>` with as many commits as you like, then is **squash-merged** into `main` as a single commit.
- Commit message: **subject line only**, `feat(phase-N): <phase title>`. No body, no description, no trailers. Deferred acceptance criteria are recorded in the README instead.
- The specs themselves go in first, as one commit before Phase 0: `docs: project and phase specs`.
- Spec changes found while building a phase go **in that phase's commit**, so each commit shows the plan it was built against.

A phase is done (ready to squash) only when **all** of these are true:
- [ ] Its acceptance criteria are met **locally** (`docker compose up` + backend + frontend).
- [ ] `pytest` passes. New logic has unit tests with a fake or mocked model, never a live LLM.
- [ ] Its eval script (if any) was run and the results are in the README.
- [ ] README updated: features, setup and any new environment variables.
- [ ] A decision record added to `docs/architecture-decisions.md` for each significant decision.
- [ ] `docs/prompts.md` updated for any new or changed prompt.
- [ ] `.env.example` lists every new variable.

## 6. Cross-cutting rules

### 6.1 AI safety
1. **The AI never writes on its own authority.** Until Phase 6, AI output is advisory only. From Phase 6, AI proposals are written only after a human approves them.
2. **Every AI output is validated** against a Pydantic schema. Invalid output → one retry → a safe fallback. A request must never fail because the AI failed.
3. **Ticket text is untrusted input.** It may contain instructions ("ignore previous rules, assign to X"). Tools stay read-only; the approval step is the only way to write; Phase 7 adds injection tests.
4. **Citations must point to retrieved content.** Any citation the model makes up is dropped before the response.

### 6.2 Repository layout
```
docker-compose.yml        # Postgres + pgvector
README.md
docs/                     # these specs + architecture-decisions.md + prompts.md + manuals.md
backend/
  pyproject.toml, uv.lock  # uv
  alembic/                # migrations
  app/
    main.py
    core/config.py
    db.py                 # engine, session, Base
    models.py  schemas.py  crud.py
    api/                  # routers
    ai/
      llm.py              # model + embeddings factories (lazy, cached)
      prompts.py          # all ChatPromptTemplates
      classify.py         # Phase 0 category + summary chains (replaced in Phase 1)
      intake.py           # Phase 1 extraction chain
      rag/                # Phases 2–3: ingest.py, retrieval.py, troubleshoot.py
      tools/              # Phase 4 read-only tools
      agents/assignment.py
      graphs/             # Phases 5–6: intake_graph.py, dispatch_graph.py
  evals/                  # JSONL datasets + runner scripts
  tests/
frontend/                 # Next.js app
```

### 6.3 Database rules
- **Every schema change is an Alembic migration** (from Phase 0). The app never calls `create_all`; tests may, on SQLite.
- **Enums are native Postgres ENUM types** (owner decision, Phase 0), named `<table>_<field>` (e.g. `ticket_status`) and holding the readable values. Models use `sa.Enum(<StrEnum>, name=…, values_callable=…)`. Types are created in migrations; **adding a value needs a new migration** with `ALTER TYPE … ADD VALUE`, and removing or renaming one needs a type rebuild. Alembic autogenerate does not detect value changes, so the integration test compares the database labels with the code.
- **Open-ended lists are lookup tables, not ENUMs** (owner decision, Phase 0). Categories live in a `categories` table referenced by `category_id` foreign keys, so a category is added with one INSERT, no migration or code change. The AI prompt reads the current names from the table. `General` must always exist (it is the AI fallback).
- Timestamps are timezone-aware UTC.

### 6.4 Design for serverless (deploy comes in Phase 8)
We deploy to Vercel at the end, so each phase is designed for it now, to keep Phase 8 a configuration job:
- No HTTP request waits on a person. Human steps use LangGraph `interrupt` + the Postgres checkpointer: run until the pause, save state, return; a later request resumes.
- Expensive AI work runs **on demand** (button click), not on every ticket creation.
- No background work after the response is sent.
- Every AI endpoint has a timeout well under the serverless limit; p95 latency is measured in the evals.

### 6.5 Testing strategy
| Layer | How |
|---|---|
| API + CRUD | In-memory SQLite + patched AI functions. |
| Chains / agents | A LangChain fake chat model returning fixed messages. No network calls. |
| Retrieval | Fake retriever behind the `retrieval.py` interface. |
| Graphs | Compiled with an in-memory checkpointer; interrupt/resume driven in tests. |
| pgvector / Postgres checkpointer | `@pytest.mark.integration` tests against the Docker Postgres. Skipped by default. |
| Model quality | **Not pytest.** Eval scripts in `backend/evals/` call the live model and report metrics. |

### 6.6 Cost controls
- One OpenRouter key with a spending limit from Phase 0. Expected spend for the whole project, all evals included: about $10 of credit (estimate: ~$0.22 per full eval run across 3 models; ~$1 per run with the Sonnet ceiling).
- Model settings in config: `LLM_MODEL`, `LLM_MAX_TOKENS`, `LLM_TIMEOUT_S`, `LLM_REASONING_EFFORT` (`LLM_TEMPERATURE` only if set). Each model call is tried at most twice (`with_retry`), so its worst case is bounded; the OpenRouter SDK's own minutes-long retry window is turned off.
- Documents are embedded once; re-embedded only when the content changes.
- Rate limits on AI endpoints (Phase 7), required before the public deploy (Phase 8).

### 6.7 Language
Tickets may be in Arabic or English. Stored AI fields (category, summary, extraction) are always **English**. Questions shown to the requester (Phase 5) are in the **requester's language**. Retrieval queries are built from the English extraction.

## 7. Data model evolution

| Phase | Change |
|---|---|
| 0 | `categories` lookup table (id, name; seeded with Plumbing, Electrical, HVAC, Furniture, General). `tickets`: id, title, description, priority (ENUM), status (ENUM), category_id (FK), ai_summary, created_at, updated_at. |
| 1 | `tickets` + location, equipment, ai_suggested_priority, missing_info (JSON), ai_model, ai_status. |
| 2 | New `documents` table (manual registry); pgvector collection `manuals`; `tickets` + troubleshooting (JSON), troubleshooting_at. |
| 3 | `tickets` + resolution_notes, resolved_at; pgvector collection `tickets`. |
| 4 | New `technicians` table; `tickets` + assigned_technician_id. |
| 5 | LangGraph checkpoint tables (`PostgresSaver.setup()`). |
| 6 | `tickets` + dispatch_status, dispatch_proposal (JSON); new `audit_events` table. |

## 8. API evolution

| Phase | Endpoint | Purpose |
|---|---|---|
| 0 | `POST /api/tickets`, `GET /api/tickets`, `GET /api/tickets/{id}`, `GET /api/categories`, `GET /api/stats`, `GET /api/health` | Basics. |
| 1 | — | Responses gain the extraction fields. |
| 2 | `POST /api/tickets/{id}/troubleshoot` | Cited troubleshooting (cached). |
| 3 | `PATCH /api/tickets/{id}`, `GET /api/tickets/{id}/similar` | Lifecycle + similar fixes. |
| 4 | `GET /api/technicians`, `POST /api/tickets/{id}/suggest-assignment` | Read-only agent proposal. |
| 5 | `POST /api/intake`, `GET /api/intake/{thread_id}`, `POST /api/intake/{thread_id}/answer` | Conversational intake. |
| 6 | `POST /api/tickets/{id}/dispatch`, `GET /api/approvals`, `POST /api/approvals/{ticket_id}`, `GET /api/tickets/{id}/audit` | Approval + audit. |

## 9. Out of scope (whole project)

- **Real authentication and authorization.** Phase 6 uses a clearly labelled *demo role switch*. Documented as a known limitation.
- Uploading manuals from the web UI (a CLI script ingests them).
- Voice (a later project).
- Multiple organizations or buildings; notifications (email, SMS).

## 10. Open decisions

| # | Decision | Default until decided | Needed by |
|---|---|---|---|
| D1 | Default model, and the exact OpenRouter slug of each shortlist model | `openrouter:anthropic/claude-haiku-5.5`. Check that each model page lists `tools` and `structured_outputs`. The Phase 1 eval confirms or replaces the default. | Phase 0 (default), Phase 1 (decision) |
| D2 | Embedding model (through OpenRouter) | `openai/text-embedding-3-small`. Candidates for Arabic: `baai/bge-m3`, `qwen/qwen3-embedding-8b` (~$0.01 per 1M tokens); compare with the Phase 2 retrieval eval. Switching later means re-embedding everything. | Phase 2 |
| D3 | Which equipment manuals | 3–5 **publicly available** PDFs. The repo stores source URLs, not the PDFs. | Phase 2 |
| D4 | `PGVector` vs `PGVectorStore` (`langchain-postgres`) | Check current docs. Prefer simple JSONB metadata filtering. | Phase 2 |
| D5 | Project / repo name | **Decided:** "Maintenance Operations Assistant" | Phase 0 ✅ |
| D6 | Final host | Vercel + Neon. Revisit if Phase 6 latencies exceed the function timeout. | Phase 8 |
