import json
from pathlib import Path

import pytest

from trustdesk.evals.metrics import cohen_kappa, hit_at_k, reciprocal_rank, summarize
from trustdesk.llm import inline_schema
from trustdesk.telemetry import JsonlSpanExporter


def test_hit_at_k_and_mrr() -> None:
    retrieved = ["a", "b", "c", "d"]
    assert hit_at_k(retrieved, {"c"}, 3) == 1.0
    assert hit_at_k(retrieved, {"d"}, 3) == 0.0
    assert hit_at_k(retrieved, set(), 3) == 0.0
    assert reciprocal_rank(retrieved, {"b", "d"}) == 0.5
    assert reciprocal_rank(retrieved, {"z"}) == 0.0


def row(label: str, abstained: bool, correctness: str | None, faith: float | None = 1.0) -> dict:
    r = {
        "label": label,
        "retrieved_urls": ["u1", "u2", "u3"],
        "expected_urls": ["u2"] if label != "unanswerable" else [],
        "abstained": abstained,
        "citations_verified": 1,
        "citations_total": 2,
        "seconds": 10.0,
        "error": None,
    }
    if correctness:
        r["judge"] = {"correctness": correctness, "faithfulness": faith}
    return r


def test_summarize_headline_metrics() -> None:
    s = summarize(
        [
            row("answerable", False, "correct"),
            row("partial", False, "partially_correct", 0.5),
            row("unanswerable", True, "correct", None),
            row("unanswerable", False, "incorrect", 0.0),
        ]
    )
    assert s["questions"] == 4
    assert s["retrieval_hit_at_3"] == 1.0 and s["retrieval_mrr"] == 0.5
    assert s["citation_accuracy"] == 0.5
    assert s["correct_abstention_rate"] == 0.5
    assert s["false_abstention_rate"] == 0.0
    assert s["correctness"] == 0.625  # (1 + 0.5 + 1 + 0) / 4
    assert s["faithfulness"] == 0.5  # mean of 1.0, 0.5, 0.0; None skipped
    assert s["correctness_by_label"]["unanswerable"] == 0.5


def test_cohen_kappa() -> None:
    assert cohen_kappa(["a", "b", "a", "b"], ["a", "b", "a", "b"]) == 1.0
    assert cohen_kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"]) == 0.0
    with pytest.raises(ValueError):
        cohen_kappa([], [])


def test_inline_schema_resolves_refs() -> None:
    schema = {
        "type": "object",
        "properties": {"c": {"type": "array", "items": {"$ref": "#/$defs/Cit"}}},
        "$defs": {"Cit": {"type": "object", "properties": {"q": {"type": "string"}}}},
    }
    out = inline_schema(schema)
    assert "$defs" not in out
    assert out["properties"]["c"]["items"]["properties"]["q"]["type"] == "string"


def test_jsonl_exporter_writes_spans(tmp_path: Path) -> None:
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor

    file = tmp_path / "t.jsonl"
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(JsonlSpanExporter(file)))
    tr = provider.get_tracer("test")
    with tr.start_as_current_span("parent") as p:
        p.set_attribute("openinference.span.kind", "CHAIN")
        with tr.start_as_current_span("child"):
            pass
    spans = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
    assert [s["name"] for s in spans] == ["child", "parent"]
    assert spans[0]["parent_id"] == spans[1]["span_id"]
    assert spans[1]["attributes"]["openinference.span.kind"] == "CHAIN"


def test_state_to_result_keeps_verifier_abstain() -> None:
    from trustdesk.evals.graph_mode import state_to_result

    state = {
        "draft": {
            "answer_choice": None,
            "answer_text": "",
            "citations": [],
            "abstain": True,
            "abstain_reason": "Needs human input: weak evidence",
        },
        "checks": [],
        "hits": [
            {
                "chunk_id": "c1",
                "text": "We encrypt data at rest.",
                "url": "u1",
                "title": "T",
                "heading_path": "H",
                "score": 0.9,
            }
        ],
        "trace_id": "t1",
    }
    res = state_to_result("Do you encrypt?", state, model="m", seconds=2.0)
    assert res.draft is not None and res.draft.abstain
    assert [h.chunk_id for h in res.hits] == ["c1"]
    assert res.seconds == 2.0 and res.trace_id == "t1" and res.error is None


def test_answer_via_graph_auto_approves_and_returns_draft() -> None:
    from langgraph.checkpoint.memory import InMemorySaver

    from trustdesk.agents.answer import Citation, DraftAnswer
    from trustdesk.config import GraphCfg
    from trustdesk.evals.graph_mode import answer_via_graph
    from trustdesk.graph.build import Deps, build_graph
    from trustdesk.retrieval.dense import ChunkHit

    chunk = ChunkHit(
        chunk_id="c1",
        text="Customer data is encrypted at rest using AES-256.",
        url="u",
        title="T",
        heading_path="H",
        score=1.0,
    )
    draft = DraftAnswer(
        answer_choice="Yes",
        answer_text="Customer data is encrypted at rest.",
        citations=[Citation(chunk_id="c1", quote="Customer data is encrypted at rest")],
        abstain=False,
    )
    saved: list[dict] = []
    deps = Deps(
        retrieve=lambda q, k: [chunk],
        draft=lambda q, hits: (draft, None),
        scorer=lambda q, passages: [3.0 for _ in passages],
        save=lambda e: saved.append(e) or "sha",
        cfg=GraphCfg(abstain_threshold=0.5, support_threshold=0.3, max_retries=1),
        model="fake",
    )
    graph = build_graph(deps, InMemorySaver())
    res = answer_via_graph("Is data encrypted at rest?", "eval-1", graph, "fake")
    assert res.draft is not None and not res.draft.abstain
    assert [h.chunk_id for h in res.hits] == ["c1"]
    assert saved and saved[0]["decision"] == "approve" and saved[0]["reviewer"] == "eval"
