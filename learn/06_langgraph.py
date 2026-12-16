"""Lesson 6: LangGraph. First a toy graph, then the real TrustDesk graph with fake models.

Run:  python -m uv run python learn/06_langgraph.py
No Ollama needed.
"""

from typing import Any, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from trustdesk.agents.answer import Citation, DraftAnswer
from trustdesk.config import GraphCfg
from trustdesk.graph.build import Deps, build_graph
from trustdesk.retrieval.dense import ChunkHit

print("=== Part A: a toy graph ===")


class Toy(TypedDict, total=False):
    n: int
    approved: bool


def double(state: Toy) -> dict[str, Any]:  # a NODE: receives the state, returns the keys it changes
    print("   double: n =", state["n"])
    return {"n": state["n"] * 2}


def ask_human(state: Toy) -> dict[str, Any]:
    answer = interrupt(f"n is {state['n']}. Approve?")  # PAUSE here until resumed
    return {"approved": answer == "yes"}


def route(state: Toy) -> str:  # a CONDITIONAL EDGE: chooses the next node
    return "again" if state["n"] < 10 else "done"


g = StateGraph(Toy)
g.add_node("double", double)
g.add_node("ask_human", ask_human)
g.add_edge(START, "double")
g.add_conditional_edges("double", route, {"again": "double", "done": "ask_human"})  # a LOOP
g.add_edge("ask_human", END)
app = g.compile(checkpointer=InMemorySaver())  # the checkpointer remembers paused runs

thread = {"configurable": {"thread_id": "toy-1"}}
first = app.invoke({"n": 3}, thread)  # 3 -> 6 -> 12, then pauses
print("Paused with message:", first["__interrupt__"][0].value)
final = app.invoke(Command(resume="yes"), thread)  # continue with the human's answer
print("Final state:", final)

print("\n=== Part B: the real TrustDesk graph, with a fake retriever and model ===")
chunk = ChunkHit(
    chunk_id="c1",
    text="Customer data is encrypted at rest using AES-256.",
    url="u",
    title="t",
    heading_path="Data > Encryption",
    score=1.0,
)
draft = DraftAnswer(
    answer_choice="Yes",
    answer_text="We encrypt customer data at rest.",
    citations=[Citation(chunk_id="c1", quote="Customer data is encrypted at rest")],
    abstain=False,
)


def run(evidence_logit: float) -> None:
    def save(entry: dict[str, Any]) -> str:
        print("   SAVED to audit log with status:", entry["status"])
        return "sha"

    deps = Deps(
        retrieve=lambda q, k: [chunk],
        draft=lambda q, hits: (draft, None),
        scorer=lambda q, passages: [evidence_logit] * len(passages),  # fake relevance score
        save=save,
        cfg=GraphCfg(abstain_threshold=0.3, support_threshold=0.3, max_retries=1),
        model="fake",
    )
    graph = build_graph(deps, InMemorySaver())
    t = {"configurable": {"thread_id": f"t{evidence_logit}"}}
    for step in graph.stream({"question": "Is data encrypted?"}, t):  # watch each node run
        name = next(iter(step))
        print("   ran node:", "(paused for human review)" if name == "__interrupt__" else name)
    v = graph.get_state(t).values["verification"]
    print(f"   verifier: evidence={v['evidence']} route={v['route']} ({v['reason']})")
    graph.invoke(Command(resume={"decision": "approve", "reviewer": "me"}), t)


print("\nStrong evidence (score 5 -> sigmoid 0.99):")
run(5.0)
print("\nWeak evidence (score -4 -> sigmoid 0.02): the verifier overrides the model")
run(-4.0)
