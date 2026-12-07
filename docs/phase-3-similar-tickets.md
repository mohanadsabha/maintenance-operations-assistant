# Phase 3: Similar Resolved Tickets

> **Done when:** a ticket closed with resolution notes is shown as "how this was fixed before" on later similar tickets, and as an extra source in troubleshooting.
> **Course topic:** similarity search and metadata filtering, reusing the Phase 2 RAG pipeline.
> **Depends on:** Phase 2. **Estimate:** 2–3 days.
> **Commit:** `feat(phase-3): ticket lifecycle and similar resolved tickets`.

---

## Why this phase is small
It reuses the Phase 2 embeddings, vector store, retrieval interface and citation check. The new work is mostly the **ticket lifecycle** (status changes and resolution notes), which the reference app never had.

## Scope

### 1. Ticket lifecycle (migration + API)
- `tickets` gains `resolution_notes` (Text, null) and `resolved_at` (timestamptz, null).
- `PATCH /api/tickets/{id}` with `TicketUpdate { status?, resolution_notes? }`.
  - Moving to `Completed` **requires** `resolution_notes` of at least 15 characters (422 otherwise) and sets `resolved_at`.
  - Moving out of `Completed` clears `resolved_at` and removes the ticket from the index.
  - Invalid status → 422.

### 2. Indexing resolved tickets: pgvector collection `tickets`
- On `Completed`: embed `"{summary}\n{description}\nResolution: {resolution_notes}"` with id = ticket id. Metadata: `ticket_id`, `category`, `location`, `equipment`, `resolved_at`.
- On re-open or edited notes: **delete by ticket id, then add again**, so there is never more than one vector per ticket.
- Indexing happens inside the PATCH request (one embedding call is quick). If embedding fails, the status update still succeeds; log it. `python -m app.ai.rag.reindex_tickets` rebuilds the collection from the table, both to repair failures and to backfill.

### 3. Retrieval
- `retrieval.py` gains `search_resolved_tickets(query, category, exclude_ticket_id, k=3)`, using the same English extraction query and a threshold `SIMILAR_MIN_SCORE`.
- `GET /api/tickets/{id}/similar` returns up to 3: id, summary, resolution notes (truncated), score, resolved_at.

### 4. Troubleshooting with two sources
- `troubleshoot.py` retrieves from **both** manuals and resolved tickets.
- `Citation` becomes a union: `ManualCitation { document_id, page }` | `TicketCitation { ticket_id }`.
- The same check applies: drop citations not in the retrieved set.
- The prompt says: prefer the manual for procedures; use past tickets for "what actually fixed it here".

### 5. Optional stretch: duplicate warning
- At creation, search **open** tickets with the same `location` from the last 7 days. Above `DUPLICATE_MIN_SCORE`, return `possible_duplicates: [ids]` in the create response, and show a non-blocking "Possible duplicate of #12" note.
- Needs its own `open_tickets` collection kept in sync on create and close. Skip it if time is short; it's independent of everything else. If skipped, note it in the README.

### 6. Frontend
- Ticket detail: a status control. Choosing "Completed" opens a resolution-notes textarea (required, with a hint about writing useful notes).
- A "Similar past fixes" panel, plus ticket citation chips in troubleshooting that link to the past ticket.

### 7. Eval
- `evals/seed_resolved_tickets.py` creates a fixed set of resolved tickets, so the eval can be repeated.
- Add **8 cases** to `retrieval_cases.jsonl` whose expected source is a seeded resolved ticket.
- Report hit rate for manuals and tickets separately.

### 8. Tests
- PATCH: Completed without notes → 422; with notes → `resolved_at` set and the index function called; re-open → removed from the index; invalid status → 422.
- An indexing failure doesn't fail the PATCH.
- Troubleshooting: an invented ticket citation is dropped; mixed citations keep their types.
- Integration: complete → `search_resolved_tickets` finds it; re-open → it doesn't; never more than one vector per ticket.

### 9. Docs
- Decision record: "Index only resolved tickets; delete-then-add by ticket id".
- README: the ticket lifecycle, and the updated eval table.

## Out of scope
- Editing other ticket fields (title, description) after creation.
- Automatic merging of duplicates.
- Assignment (Phase 4).

## Acceptance criteria
- [ ] A ticket can be moved through Pending → In Progress → Completed in the UI; Completed requires notes.
- [ ] After closing "AC not cooling, Room 301" with notes, a new "AC blowing warm air in Room 305" shows it under "Similar past fixes".
- [ ] Never more than one vector per ticket (integration test).
- [ ] Eval: ticket hit rate reported; manual hit rate didn't drop below Phase 2.
- [ ] Squashed into one commit: `feat(phase-3): ticket lifecycle and similar resolved tickets`.

## Risks
| Risk | Mitigation |
|---|---|
| Few resolved tickets → nothing to show | Seed script for demo data; the "none" state is handled. |
| Low-quality resolution notes ("fixed") | Minimum length + a hint in the UI. |
| Vector index out of sync with the table | Delete-then-add on every change, plus the reindex command. |
