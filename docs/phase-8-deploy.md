# Phase 8: Deploy

> **Done when:** the finished app runs on Vercel with Neon Postgres, every flow passes a smoke test on the live URL, and the README has the live link and a demo video.
> **Course topic:** none (production delivery).
> **Depends on:** Phases 0–7 (nothing is deployed before this). **Estimate:** 1–2 days.
> **Commit:** `feat(phase-8): deploy to Vercel and Neon`.

---

## Why this phase should be small
Since Phase 0 the app has followed the serverless rules in SPEC §6.4: no long-running requests, human steps use interrupt + checkpoint, no background work after the response, and timeouts with measured p95. If Phase 6 found a latency problem, the D6 decision record already chose the host, and this phase follows it.

## Scope

### 1. Database: Neon
- A Neon project; enable the `vector` extension.
- Connection string in `postgresql+psycopg://…?sslmode=require` form. Use the **pooled** endpoint for the app.
- From your machine: `alembic upgrade head` against Neon, then `PostgresSaver.setup()` (the Phase 5 script).
- Data: ingest the manuals (Phase 2 CLI), seed technicians (Phase 4) and demo resolved tickets (Phase 3 seed), all pointed at Neon.
- **Never** seed eval-only or personal data.

### 2. Vercel
- Monorepo: the Next.js frontend + the FastAPI backend as a Python function. Add `vercel.json` routes (`/api/*` → backend) and an `api/index.py` entry point that imports the FastAPI app.
- Dependencies come from uv. If Vercel's Python runtime needs a `requirements.txt`, generate it with `uv export --no-dev`, so the dev group (pytest, eval tools) stays out. Confirm the built function stays under Vercel's **bundle-size limit**, and that Vercel supports the project's Python version.
- Set the function's max duration to fit the measured p95 latencies.
- Environment variables: `DATABASE_URL`, `LLM_MODEL`, `AGENT_MODEL`, `EMBEDDING_MODEL`, `OPENROUTER_API_KEY` (the only model key), `FRONTEND_ORIGINS`, rate-limit settings. LangSmith is optional in production (synthetic data only).
- `NEXT_PUBLIC_API_URL` empty (same origin).

### 3. Cost and abuse protection (check before making it public)
- The spending limit on the OpenRouter key is active.
- The Phase 7 rate limits are on, and still work behind Vercel's proxy (client IP from the forwarded header).
- The demo role switch is labelled "demo, not secure" in the UI.

### 4. Smoke test on the live URL (write the checklist into the README)
- [ ] `GET /api/health` OK.
- [ ] Create an English ticket and an Arabic ticket; extraction is correct.
- [ ] Incomplete request → follow-up questions → refresh → questions still there → answer → ticket created.
- [ ] Troubleshooting with manual citations; an out-of-domain ticket shows "no relevant manual section found".
- [ ] Close a ticket with notes → it appears under "Similar past fixes" for a similar new ticket.
- [ ] Suggest technician → explained proposal; database unchanged.
- [ ] Prepare dispatch → approve / edit / reject; activity log correct.
- [ ] Hitting the rate limit returns 429.
- [ ] No function timeouts in the Vercel logs during the smoke test.

### 5. Portfolio finish
- README: live URL at the top; a "How to run locally" section kept as the primary setup.
- A 60–90 second **demo video** on the live app: Arabic intake with a follow-up → troubleshooting with citations → dispatch approval → activity log.
- Decision record: the hosting choice (Vercel + Neon) with the measured latencies and limits.

## Out of scope
- Custom domain (optional, no spec needed).
- CI/CD pipelines beyond Vercel's Git integration.
- Real authentication (documented limitation).

## Acceptance criteria
- [ ] Every smoke-test item passes on the live URL.
- [ ] Bundle size and function duration are within Vercel limits (numbers recorded in the decision record).
- [ ] OpenRouter spending limit + rate limits confirmed active.
- [ ] README has the live URL and the demo video.
- [ ] Squashed into one commit: `feat(phase-8): deploy to Vercel and Neon`.

## Risks
| Risk | Mitigation |
|---|---|
| Python bundle too large (LangChain + LangGraph + postgres packages) | Split dev/eval dependencies; check package sizes; fall back to D6 (another host for the backend). |
| Cold starts make the first AI call slow | Acceptable for a demo; mention it in the README. Lazy model factories keep imports light. |
| Neon connection limits under serverless | Pooled endpoint; `pool_pre_ping`; small SQLAlchemy pool. |
