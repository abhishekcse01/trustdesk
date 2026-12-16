"""Lesson 2: embeddings turn text into numbers that capture its MEANING.

Run:  python -m uv run python learn/02_embeddings.py
If it fails once with "Application Control policy has blocked this file", run it again:
Windows Smart App Control sometimes blocks a library the first time it is checked.
"""

import os

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")  # hide harmless download warnings

from trustdesk import config
from trustdesk.ingest.index import embed

cfg = config.settings()
sentences = [
    "Customer data is encrypted at rest.",  # A
    "We use AES-256 to protect stored information.",  # B: same meaning, different words
    "The office cafeteria opens at 9am.",  # C: unrelated
]
vectors = embed(sentences, cfg.embedding.model)
print(f"Each sentence became a list of {len(vectors[0])} numbers (a 'vector').")
print("First 5 numbers of A:", [round(x, 3) for x in vectors[0][:5]])


def cosine(u: list[float], v: list[float]) -> float:
    """1.0 = pointing the same way (same meaning); near 0 = unrelated."""
    dot = sum(a * b for a, b in zip(u, v, strict=True))
    nu = sum(a * a for a in u) ** 0.5
    nv = sum(b * b for b in v) ** 0.5
    return dot / (nu * nv)


print(f"\nA vs B (same meaning, almost no shared words): {cosine(vectors[0], vectors[1]):.3f}")
print(f"A vs C (unrelated):                            {cosine(vectors[0], vectors[2]):.3f}")
print("Scores are never 0 with this model; what matters is that B scores clearly above C.")
print("\nThis is why 'dense' search finds answers even when the words are different.")
print("ChromaDB stores 1,674 of these vectors and quickly finds the ones nearest to a question.")
