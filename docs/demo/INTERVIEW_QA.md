# Interview Q&A and production design

Short, true answers you can say in 20–40 seconds. Every number is from this repo's reports.

## Production architecture (for the deployment segment)

```mermaid
flowchart LR
    U[Reviewer UI] --> API[FastAPI workers<br/>stateless]
    API --> Q[(Redis queue)]
    Q --> W[Graph workers<br/>LangGraph]
    W --> R[Retrieval<br/>Qdrant / pgvector + BM25]
    W --> M[Model gateway<br/>LiteLLM → vLLM or API]
    W --> PG[(Postgres<br/>checkpoints + audit)]
    API --> PG
    W --> OT[OpenTelemetry → Phoenix / Langfuse]
    CI[GitHub Actions<br/>tests + eval gate] --> REG[Container registry] --> API
```

| Concern | Today (built) | Production design (not built) |
| --- | --- | --- |
| Packaging | uv lockfile | Docker image (`Dockerfile` drafted, untested here) |
| CI/CD | GitHub Actions: ruff, mypy, pytest | + eval gate on 30 questions, image build, deploy on tag |
| State | SQLite checkpoints + audit | Postgres checkpointer, row-level audit |
| Throughput | one question at a time | queue, one job per question, horizontal workers |
| Caching | embeddings stored, BM25 pickled | answer memory, per-chunk-version embedding cache |
| Models | Ollama Qwen3 4B, Gemini via LiteLLM | vLLM on GPU or API with budget cap |
| Monitoring | OTel traces to JSONL | Phoenix/Langfuse, p95 latency, abstain rate, cost alerts |

## Likely questions

**Why not just call a big model with the whole policy?**
Context cost and hallucination. Retrieval narrows to 3 cited chunks, and the verifier checks
the answer against them. Also the system must run privately on a laptop.

**Why hybrid search?** Dense catches meaning, BM25 catches exact terms like "TLS 1.2"; RRF
merges by rank so scores don't need calibrating; the reranker removes noise hybrid adds.

**How do you stop hallucinations?** Grounding prompt (context only, quote verbatim, abstain),
a citation checker (quote must exist in a retrieved chunk), and the verifier (low evidence →
"Needs human input"), then human approval.

**How did you pick the abstain threshold?** Scored evidence on 97 references: median 0.985
answerable vs 0.036 unanswerable. 0.3 catches 68% of unanswerable, wrongly declines 7.6%.

**Why LangGraph?** State, conditional routing, checkpoints and `interrupt()` for human
approval out of the box. Edges are fixed, not chosen by an LLM.

**What's the gotcha with interrupt()?** A resumed node re-runs from its start, so side effects
(saving) go in the next node.

**How do you evaluate?** Golden set of 100 questions, Gemini judge for correctness and
faithfulness, retrieval hit@3/MRR, citation accuracy, abstention rates; judge validated against
human labels with Cohen's kappa (labelling in progress).

**What went wrong and what did you learn?** First crawl was 70% IT guides, so retrieval was
bad until I fixed the corpus. My retrieval benchmark favoured dense search because references
came from dense results; a reader spotted it and I built a blind pooled benchmark.

**Biggest limitation?** The verifier's relevance model approves related-but-wrong passages;
next step is an NLI entailment model.

**How would you scale to 1,000 questionnaires a day?** Queue + stateless workers, Postgres,
GPU model serving or API with caching, answer memory for repeated questions, monitoring on
cost and abstain rate.

**Security?** No secrets in git (gitleaks pre-commit), crawled text treated as data,
injection-like questions flagged, append-only audit log with hashes, local-only mode possible.
