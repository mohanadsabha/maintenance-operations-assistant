# Phase 6: Manager Approval + Dispatch

> **Done when:** a manager can prepare a dispatch for a ticket (context + technician proposal), then approve, edit or reject it. Nothing is assigned without that decision, and every decision is in an audit log.
> **Course topic:** LangGraph human approval, combining an agent and chains as graph nodes, durable multi-step workflows.
> **Depends on:** Phases 2–5. **Estimate:** 3–4 days.
> **Commit:** `feat(phase-6): manager approval and dispatch`.

---

## Flow
```
START → gather_context → propose_assignment → await_approval (interrupt) → apply_decision → END
          (Phase 2/3          (Phase 4 agent +        │ resume({action, technician_id?, note})
           troubleshoot)        validator)            ▼
                                             approve / edit → assign + In Progress
                                             reject         → stays Pending, unassigned
```

## Scope

### 1. Data (migration)
- `tickets` gains:
  - `dispatch_status` Postgres ENUM `ticket_dispatch_status` null: `awaiting_approval` | `approved` | `rejected` (SPEC §6.3).
  - `dispatch_proposal` JSON null: a snapshot of the proposal the manager saw.
- New table `audit_events`: `id`, `ticket_id` (FK), `actor` (String), `action` (String), `payload` (JSON), `created_at`.
  - Actions: `dispatch_prepared`, `dispatch_approved`, `dispatch_edited`, `dispatch_rejected`, `status_changed`, `assigned_manually`.
- From this phase on, the Phase 3/4 PATCH also writes `status_changed` / `assigned_manually` events.

### 2. Graph: `ai/graphs/dispatch_graph.py`
| Node | Does | Writes? |
|---|---|---|
| `gather_context` | Troubleshooting result (cached or new) + similar tickets | caches troubleshooting only |
| `propose_assignment` | Phase 4 agent + server validator | no |
| `save_proposal` | sets `dispatch_status=awaiting_approval`, `dispatch_proposal`, audit `dispatch_prepared` | yes, before the interrupt |
| `await_approval` | **only** `interrupt({...proposal})` | no |
| `apply_decision` | validates the decision and applies it, with an audit event | yes |

- `thread_id = dispatch-<ticket_id>-<n>`, where `n` increases each time a dispatch is prepared again.
- Same rules as Phase 5: the interrupt node does nothing else; `apply_decision` is idempotent (if `dispatch_status` is no longer `awaiting_approval`, do nothing).
- **Re-validate on approve:** the technician may have filled up since the proposal. If invalid now → 409 with the reason; the manager must edit or reject.

### 3. API
| Endpoint | Role | Does |
|---|---|---|
| `POST /api/tickets/{id}/dispatch` | manager | Runs the graph until the interrupt and returns the proposal. 409 if already `awaiting_approval` (return the existing one instead). |
| `GET /api/approvals` | manager | Tickets with `dispatch_status=awaiting_approval`, oldest first, with their proposals. |
| `POST /api/approvals/{ticket_id}` | manager | `{action: "approve" \| "edit" \| "reject", technician_id?, note?}`. Resumes the graph. `edit` requires `technician_id`. `reject` requires `note`. |
| `GET /api/tickets/{id}/audit` | any | The audit trail for a ticket. |

### 4. Demo roles (not security)
- The UI header has a **role switch**: Requester / Manager, plus a name field. It sends `X-Demo-Role` and `X-Demo-Actor` headers.
- Manager endpoints return 403 without `X-Demo-Role: manager`. The actor is recorded in `audit_events.actor`.
- The UI and README clearly say **this is a demo role switch, not authentication** (SPEC §9). Explain in the README what real auth would change.

### 5. Frontend
- Ticket detail (manager): a "Prepare dispatch" button.
- An **Approvals** panel listing pending proposals. Each shows: ticket summary, troubleshooting highlights, proposed technician + reason + confidence + evidence, and buttons **Approve**, **Change technician** (dropdown of valid technicians), **Reject** (note required).
- Ticket detail: an "Activity" timeline from the audit endpoint.

### 6. Eval
- Reuse the Phase 4 assignment cases, run through the full graph with an automatic "approve". Check end-to-end correctness and that p95 latency for `dispatch` stays within the function timeout.
- Add **2 workflow cases:** a technician fills up between proposal and approval (expect 409), and a double approve (expect one assignment, one audit event).

### 7. Tests (in-memory checkpointer + fake agent)
- Prepare → `awaiting_approval`, proposal saved, `dispatch_prepared` audited, **no assignment yet**.
- Approve → assigned, status `In Progress`, `dispatch_approved` audited.
- Edit → assigned to the edited technician, `dispatch_edited` audited with both ids.
- Reject → unassigned, still Pending, `dispatch_rejected` with the note.
- Approve twice → second is a no-op or 409; exactly one audit approval.
- Stale approval (technician full) → 409, nothing assigned.
- Without the manager header → 403 on all manager endpoints.
- Prompt injection: a ticket text asking to "auto-approve" does not change the flow (the approval is always a human request).

### 8. Docs
- Decision record: "Human approval as a graph interrupt; audit log as the source of truth for decisions".
- Decision record: hosting check for SPEC D6 (does Vercel still fit?), based on the measured `dispatch` latencies.
- README: an end-to-end diagram (intake graph → ticket → dispatch graph → approval), a screenshots (the video is recorded in Phase 8), and a known-limitations section (demo roles, no notifications).

## Out of scope
- Real authentication (documented limitation).
- Notifying technicians.
- Automatic dispatch without approval, even for high-confidence proposals.

## Acceptance criteria
- [ ] prepare → approve / edit / reject all work, and the activity timeline shows each step with its actor.
- [ ] **No code path assigns a technician from AI output without a manager request** (review + tests).
- [ ] Concurrency and idempotency cases pass (double approve, stale technician).
- [ ] `dispatch` p95 is measured and within the planned serverless timeout, or the D6 decision record picks another host for Phase 8.
- [ ] Squashed into one commit: `feat(phase-6): manager approval and dispatch`.

## Risks
| Risk | Mitigation |
|---|---|
| `dispatch` is slow (troubleshooting + agent in one request) | Reuse cached troubleshooting; cap agent steps; measure p95. If it's still too slow, split preparation into two requests (context, then proposal). |
| State drift between graph and table | The table (`dispatch_status`) is the source of truth for the UI; the graph state is used only to resume. |
| Audit log missing some writes | All writes go through `crud` functions that also write the audit event in the same transaction. |
