# Phase 1: Structured Intake + First Evaluation

> **Done when:** each new ticket gets one validated extraction (category, summary, location, equipment, suggested priority, missing info), the UI shows it, and the README reports measured accuracy for the shortlist models.
> **Course topic:** structured output with Pydantic, LangSmith tracing.
> **Depends on:** Phase 0. **Estimate:** 3–4 days.
> **Commit:** `feat(phase-1): structured intake and first eval`.

---

## Scope

### 1. Extraction schema: `ai/intake.py`
```python
class MissingField(str, Enum): LOCATION="location", EQUIPMENT="equipment", PROBLEM_DETAILS="problem_details"

class TicketExtraction(BaseModel):
    category: str           # one of the names in the `categories` table
    summary: str            # English, at most 10 words
    location: str | None    # e.g. "Room 301", "Building B kitchen"
    equipment: str | None   # e.g. "kitchen faucet", "split AC unit"
    suggested_priority: Priority
    missing_info: list[MissingField]
```
- `Field(description=...)` on every field; the descriptions become part of what the model sees.
- `category` comes from the `categories` lookup table, so the schema is **built at request time** with the current names as allowed values (e.g. `Literal[...]` via `pydantic.create_model`). A category added to the table is offered to the model without a code change.
- `MissingField` is a **fixed enum**, not free text. That keeps it measurable now and lets Phase 5 turn each value into a question.

### 2. Chain
- `INTAKE_PROMPT` in `prompts.py`. It replaces the Phase 0 category and summary prompts, and adds rules for location, equipment, priority (safety hazards like sparks, gas, flooding or water near electrics → High) and missing info.
- `get_chat_model().with_structured_output(TicketExtraction)`. Use the method that works reliably with the chosen model and provider: try `json_schema` first, fall back to `function_calling`, and record the choice in a decision record.
- `extract_ticket(title, description) -> IntakeResult(extraction, ai_status, ai_model)`.
  - Parse or validation error → retry once → otherwise a **fallback extraction**: `GENERAL`, the first ~10 words as the summary, `None`s, the user's priority, `missing_info=[]`, and `ai_status="fallback"`.
- Delete `ai/classify.py` and its prompts. `crud.create_ticket` calls `extract_ticket` once.

### 3. Data model (migration)
`tickets` gains:

| Column | Type | Notes |
|---|---|---|
| `location` | String(255) null | |
| `equipment` | String(255) null | |
| `ai_suggested_priority` | ENUM `ticket_priority` null | reuses the existing type (`create_type=False` in the migration) |
| `missing_info` | JSON null | list of `MissingField` values |
| `ai_model` | String(100) null | which model produced it (needed for evals) |
| `ai_status` | String(20) null | `ok` / `fallback` |

**Priority rule:** the user's `priority` is the source of truth. The AI's suggestion is shown as a hint and **never overwrites it**.

### 4. API
- `TicketRead` gains the new fields. No new endpoints.

### 5. Frontend
- Table and detail show location and equipment.
- A **"Missing info"** badge listing the fields when `missing_info` is not empty.
- An **"AI suggests: High"** hint when it differs from the user's priority.
- A subtle marker on tickets with `ai_status == "fallback"`.

### 6. LangSmith tracing
- `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT=maintenance-assistant` (optional; the app works without them).
- Traces leave your machine: use **synthetic tickets only**.

### 7. First evaluation set: `backend/evals/`
- `intake_cases.jsonl`: **30 hand-labelled cases**. Each has `title`, `description` and the expected `category`, `location`, `equipment`, `suggested_priority` and `missing_info`.
  - Mix: ~6 per category, **≥8 in Arabic**, ≥5 with something missing, ≥3 safety-critical (should be High), ≥2 ambiguous (should be General).
  - Mark ~20% as `"holdout": true`. Don't tune prompts on them (reported separately in Phase 7).
- `run_intake_eval.py --model <slug>`: runs every case against the live model and prints:
  - category accuracy, suggested-priority accuracy
  - missing-info precision/recall (set comparison)
  - location/equipment "present when expected" rate (exact wording is not scored)
  - fallback rate, p50/p95 latency
- Run it for **at least three shortlist models** (SPEC §3.1): Haiku 5.5, Qwen3.8 Flash and GPT-5.4 nano. Optionally add the floor and ceiling models. Put all rows in the README with cost per 100 tickets, and record the default-model decision (SPEC D1).

### 8. Tests
- `conftest.py`: patch `extract_ticket` (instead of `classify_ticket`) with a fixed `IntakeResult`.
- API tests cover the new fields.
- `test_intake.py` (fake chat model): valid structured result; invalid → retry → success; invalid twice → fallback with `ai_status="fallback"`; the user's priority is never changed.

### 9. Docs
- Decision record: "Single structured extraction instead of separate free-text calls".
- `prompts.md`: the intake prompt and the reasoning behind its rules.
- README: the eval results table and how to run the eval.

## Out of scope
- Asking follow-up questions (Phase 5). This phase only **detects** missing info.
- Editing the extraction from the UI.

## Acceptance criteria
- [ ] One LLM call per ticket creation (visible in LangSmith).
- [ ] An invalid model output never causes a 500; the ticket is saved with `ai_status="fallback"`.
- [ ] `alembic upgrade head` works both on an empty database and on top of the Phase 0 schema.
- [ ] UI shows location, equipment, the missing-info badge and the priority hint.
- [ ] Eval: **category accuracy ≥ 90%** on the non-holdout cases with the chosen default model. If not reached, iterate on the prompt or switch model, and document what you tried.
- [ ] README has the eval table (≥3 models) and the D1 decision record.
- [ ] Squashed into one commit: `feat(phase-1): structured intake and first eval`.

## Risks
| Risk | Mitigation |
|---|---|
| A model or the OpenRouter provider serving it ignores the JSON schema | `require_parameters: true` routes only to providers that support structured outputs. Try `json_schema`, then `function_calling`. Fallback path. Measure the fallback rate per model. |
| Reasoning output breaks parsing or inflates cost | Lowest reasoning effort; measure cost per 100 tickets per model. |
| The 30-case set is too easy | Ambiguous and Arabic cases. Add every real failure you see as a new case. |
