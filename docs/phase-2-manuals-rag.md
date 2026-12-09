# Phase 2: Equipment-Manual RAG

> **Done when:** a ticket's detail view shows troubleshooting steps that cite manual pages, or clearly says no relevant manual section was found, and retrieval quality is measured.
> **Course topic:** document loaders, text splitters, embeddings, vector stores, retrievers, RAG chains.
> **Depends on:** Phase 1 (the English extraction is the retrieval query). **Estimate:** 4–5 days.
> **Commit:** `feat(phase-2): equipment-manual RAG`.

---

## Scope

### 1. Embeddings + vector store
- Add `langchain-openai` (only its `OpenAIEmbeddings` client, pointed at OpenRouter), `langchain-postgres`, `langchain-community` + `pypdf` (PDF loading), `langchain-text-splitters`.
- `ai/llm.py`: `get_embeddings()` (lazy, cached): `OpenAIEmbeddings(model=settings.embedding_model, base_url="https://openrouter.ai/api/v1", api_key=settings.openrouter_api_key)`. New setting `EMBEDDING_MODEL`, default `openai/text-embedding-3-small` (SPEC D2). **Same key as chat, no new key.**
- First task of the phase: a 5-line script that embeds two sentences through OpenRouter and prints the vector length. Non-OpenAI embedding models may need extra client settings (e.g. turning off OpenAI-specific token-length checks); fix that here before building on it.
- Optional: run the retrieval eval with one Arabic-friendly candidate from D2 and keep the better model.
- pgvector in the existing Docker Postgres, collection `manuals`. Decide `PGVector` vs `PGVectorStore` (SPEC D4).
- Chunk metadata: `document_id`, `title`, `page`, `category`, `equipment_type`.

### 2. Document registry (migration)
New table `documents`: `id`, `title`, `equipment_type`, `category_id` (FK → `categories`), `source_url`, `page_count`, `content_hash`, `ingested_at`.

### 3. Ingestion CLI
`python -m app.ai.rag.ingest <pdf> --title … --category HVAC --equipment-type "split AC" --source-url …`
- Load the PDF page by page (keep the page number), split it (start around 1,000 characters with 150 overlap, then tune), embed and store.
- **Idempotent:** if `content_hash` already exists, skip. If the same title has a new hash, delete its old chunks and re-ingest.
- Print the number of chunks and an estimated token count.
- PDFs are **not committed** (`*.pdf` is git-ignored). `docs/manuals.md` lists each manual's title, source URL and license note (SPEC D3).

### 4. Retrieval: `ai/rag/retrieval.py`
- A small interface: `search_manuals(query: str, category: str | None, k=4) -> list[RetrievedChunk]` (text, metadata, score). Everything else depends on this, not on the vector store directly.
- The **query is built from the extraction**: `"{equipment} {summary}"`, falling back to the description. That makes Arabic tickets retrieve English manuals.
- Filter by `category` when known. If nothing comes back, retry without the filter.
- **Relevance threshold** `RAG_MIN_SCORE` (config), tuned with the eval below.

### 5. Answer chain: `ai/rag/troubleshoot.py`
```python
class Citation(BaseModel): document_id: int; page: int
class TroubleshootingStep(BaseModel): text: str; citations: list[Citation]
class TroubleshootingResult(BaseModel):
    found: bool                 # False → "No relevant manual section found"
    steps: list[TroubleshootingStep]
    safety_note: str | None     # e.g. "isolate power before opening the panel"
```
- If no chunks pass the threshold → return `found=False` **without calling the LLM**.
- The prompt says: use only the provided excerpts; cite the document and page for each step; say so if the excerpts don't answer the question.
- **Citation check (SPEC §6.1):** drop any citation whose `(document_id, page)` was not retrieved. Drop steps left with no citations. If no steps remain, return `found=False`.

### 6. Storage + API
- Migration: `tickets` gains `troubleshooting` (JSON) and `troubleshooting_at`.
- `POST /api/tickets/{id}/troubleshoot?refresh=false`. It returns the cached result unless `refresh=true`, and it is generated **on demand** only (SPEC §6.4).
- The response includes `sources` (document title, page, source URL) for the UI to link to.

### 7. Frontend
- Ticket detail: a "Suggest troubleshooting" button showing the steps with citation chips ("Carrier 42QHC manual, p. 17", linking to the source), the safety note, and the "no relevant manual section found" state.

### 8. Retrieval eval
- `evals/retrieval_cases.jsonl`: **15 questions**, each with the expected `(document title, page)` or `none`. Include ≥3 out-of-domain cases (should return nothing) and ≥3 in Arabic. Mark ~20% as holdout.
- `run_retrieval_eval.py`: hit rate@4, correct-"none" rate, false-citation count after the check (must be 0).
- Tune the chunk size and `RAG_MIN_SCORE` with it; record the values and the numbers behind them in a decision record.

### 9. Tests
- Unit (fake retriever + fake model): no chunks → `found=False` with no LLM call; an invented citation is dropped; a step without citations is dropped; cache returned; `refresh=true` regenerates.
- Integration (`pytest -m integration`, Docker Postgres): ingest a small fixture PDF (generated in the test or tiny and committed), then a search returns the right page; re-ingesting is skipped.

### 10. Docs
- Decision records: pgvector in the main Postgres instead of a separate vector database; chunking and threshold values with eval evidence; embeddings provider.
- `prompts.md`: the troubleshooting prompt.
- README: how to ingest manuals; retrieval eval table.

## Out of scope
- Uploading manuals from the UI.
- Similar past tickets (Phase 3).
- Re-ranking and hybrid keyword search (Phase 7 stretch goals).

## Acceptance criteria
- [ ] 3–5 public manuals ingested locally; re-running ingestion is a no-op.
- [ ] An HVAC ticket shows steps citing the right manual pages; an out-of-domain ticket shows "no relevant manual section found".
- [ ] **Zero made-up citations** reach the UI (unit test + eval).
- [ ] Retrieval eval: **hit rate@4 ≥ 80%** and correct-"none" on all out-of-domain cases, or the gap is documented with a next step.
- [ ] Squashed into one commit: `feat(phase-2): equipment-manual RAG`.

## Risks
| Risk | Mitigation |
|---|---|
| Scanned manuals have no text layer | Choose manuals with selectable text. OCR is out of scope. |
| Tables and diagrams split badly | Accept for now. Note the failures in the eval; possible Phase 7 fix. |
| Slow answers (a concern for the Phase 8 deploy) | `k=4`, max-token cap, cached results; p95 measured in the eval. |
