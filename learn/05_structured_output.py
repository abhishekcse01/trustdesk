"""Lesson 5: making an LLM answer in strict JSON, then checking its citations.

Run:  python -m uv run python learn/05_structured_output.py
No LLM needed: we play the model by writing its replies ourselves.
"""

from pydantic import ValidationError

from trustdesk.agents.answer import build_user_prompt, check_citations, parse_draft
from trustdesk.retrieval.dense import ChunkHit

hits = [
    ChunkHit(
        chunk_id="c1",
        text="Customer data is encrypted at rest using AES-256.",
        url="u",
        title="t",
        heading_path="Data > Encryption",
        score=1.0,
    )
]
print("=== What the model is shown (the user prompt) ===")
print(build_user_prompt("Is data encrypted at rest?", hits))

good = (
    '{"answer_choice": "Yes", "answer_text": "We encrypt customer data at rest.",'
    ' "citations": [{"chunk_id": "c1", "quote": "Customer data is encrypted at rest"}],'
    ' "abstain": false}'
)
made_up = (
    '{"answer_choice": "Yes", "answer_text": "We use AES-512.",'
    ' "citations": [{"chunk_id": "c1", "quote": "encrypted with AES-512"}], "abstain": false}'
)
broken = '{"answer_choice": "Definitely", "abstain": false}'

for name, reply in [("good", good), ("made-up quote", made_up), ("broken JSON shape", broken)]:
    print(f"\n=== Model reply: {name} ===")
    try:
        draft = parse_draft(reply)  # Pydantic validation
    except ValidationError as e:
        print("  Rejected by the schema:", str(e).splitlines()[0])
        print("  (llm.structured() would retry once and show the model this error)")
        continue
    for c in check_citations(draft, hits):
        verdict = "PASS" if c.in_context and c.quote_found else "FAIL"
        print(f"  {c.chunk_id}: in_context={c.in_context} quote_found={c.quote_found} -> {verdict}")
