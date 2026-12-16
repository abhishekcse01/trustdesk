"""Lesson 4: the four ways this project searches, side by side.

Run:  python -m uv run python learn/04_search.py
Uses the real index in data/. No LLM and no API calls.
"""

import os

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")  # hide harmless download warnings

from trustdesk import config
from trustdesk.retrieval.dense import ChunkHit
from trustdesk.retrieval.search import dense, keyword, rerank, rrf

cfg = config.settings()
q = "Is customer data encrypted at rest?"
print("QUESTION:", q)


def show(title: str, hits: list[ChunkHit]) -> None:
    print(f"\n--- {title} ---")
    for h in hits[:3]:
        print(f"  score {h.score:8.3f}  {h.heading_path[:70]}")


d = dense(q, cfg, 20)
show("1. Dense (meaning: embeddings + ChromaDB)", d)

b = keyword(q, cfg, 20)
show("2. Keyword / BM25 (exact words)", b)

pool = {h.chunk_id: h for h in [*b, *d]}
fused = rrf([[h.chunk_id for h in d], [h.chunk_id for h in b]], k=60)
hybrid = [pool[cid].model_copy(update={"score": s}) for cid, s in fused]
show("3. Hybrid: both lists merged by RANK (RRF)", hybrid)

show(
    "4. Hybrid + rerank (a cross-encoder reads the question and chunk together)",
    rerank(q, hybrid[:20], cfg.retrieval.reranker_model),
)
print("\nEach method's scores are on a different scale. That is why RRF merges by rank.")
print("Option 4 is the project default.")
