"""FastAPI service (roadmap task 4D). Endpoint plan from the Technical design tab.

Only /health and the upload are implemented so far; see the status table in docs/ROADMAP.md.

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

# No `from __future__ import annotations` here: FastAPI must see the real UploadFile type,
# which is imported inside create_app.
import shutil
from dataclasses import asdict
from pathlib import Path
from typing import Any
from uuid import uuid4
from zipfile import BadZipFile

from trustdesk.questionnaire.xlsx import QuestionnaireError, detect_columns, load_questions


def create_app(deps: Any | None = None, upload_dir: Path | None = None) -> Any:
    """Return a FastAPI app. `deps` lets tests inject fakes (see tests/test_graph.py)."""
    import httpx
    from fastapi import FastAPI, HTTPException, UploadFile

    from trustdesk.config import path, settings

    app = FastAPI(title="TrustDesk")
    cfg = settings()
    root = upload_dir or path(cfg.data_dir) / "questionnaires"
    app.state.questionnaires = {}  # id -> (file, mapping, rows); lost on restart

    @app.get("/health")
    def health() -> dict[str, Any]:
        try:
            ollama = httpx.get(f"{cfg.llm.ollama_url}/api/tags", timeout=2).is_success
        except httpx.HTTPError:
            ollama = False
        checks = {
            "ollama": ollama,
            "chroma": path(cfg.chroma_dir).is_dir(),
            "audit_db": path(cfg.graph.audit_db).parent.is_dir(),
        }
        return {"status": "ok" if all(checks.values()) else "degraded", "checks": checks}

    @app.post("/questionnaires", status_code=201)
    def upload(file: UploadFile) -> dict[str, Any]:
        questionnaire_id = uuid4().hex[:8]
        folder = root / questionnaire_id
        folder.mkdir(parents=True)
        source = folder / "input.xlsx"
        source.write_bytes(file.file.read())
        try:
            mapping = detect_columns(source)
            rows = load_questions(source, mapping)
        except (BadZipFile, KeyError, ValueError) as e:
            shutil.rmtree(folder)
            detail = str(e) if isinstance(e, QuestionnaireError) else "Not a valid .xlsx file"
            raise HTTPException(status_code=400, detail=detail) from e
        app.state.questionnaires[questionnaire_id] = (source, mapping, rows)
        return {"id": questionnaire_id, "mapping": asdict(mapping), "questions": len(rows)}

    return app
