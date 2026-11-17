"""FastAPI service (roadmap task 4D). Endpoint plan from the Technical design tab.

Not wired yet: run `python -m uv add fastapi uvicorn`, check the imports load under Smart App
Control, then build `create_app()` and remove the skip marker in tests/test_api.py.

| Method | Path                               | Does                                       |
| ------ | ---------------------------------- | ------------------------------------------ |
| GET    | /health                            | Ollama, Chroma and audit DB reachable      |
| POST   | /questionnaires                    | upload XLSX → detect columns → id          |
| POST   | /questionnaires/{id}/run           | start graph for every question             |
| GET    | /questionnaires/{id}               | progress: pending / approved / rejected    |
| GET    | /questions/{thread_id}             | draft, citations, verifier scores          |
| POST   | /questions/{thread_id}/review      | approve / edit / reject → resume graph     |
| GET    | /questionnaires/{id}/export        | XLSX with approved answers only            |
| GET    | /audit                             | recent audit rows                          |

Design rules: the graph and its SQLite checkpointer live in this process; build dependencies
with `graph.runtime.real_deps(cfg)` and let tests pass fake `Deps`; reviewer role checks (G5)
come in phase 5.
"""

from __future__ import annotations

from typing import Any


def create_app(deps: Any | None = None) -> Any:
    """Return a FastAPI app. `deps` lets tests inject fakes (see tests/test_graph.py)."""
    raise NotImplementedError("Roadmap 4D: implement create_app")
