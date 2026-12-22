"""FastAPI service (roadmap task 4D). Endpoint plan from the Technical design tab.

All endpoints below are implemented. See the status table in docs/ROADMAP.md.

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
| GET    | / (and /review)                    | the review page (task 4E, ADR 0005)        |
| GET    | /static/review.js, /static/review.css | the page's script and styles            |

Design rules: the graph and its SQLite checkpointer live in this process; build dependencies
with `graph.runtime.real_deps(cfg)` and let tests pass fake `Deps`; roles (G5) come from
`api.users` in config: with none configured the API is open (dev mode); with users, every
endpoint but /health and the page needs `X-API-Key`, sales may draft, security may also review.
"""

# No `from __future__ import annotations` here: FastAPI must see the real UploadFile type,
# which is imported inside create_app.
import hashlib
import hmac
import shutil
import threading
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import uuid4
from zipfile import BadZipFile

from pydantic import BaseModel, Field, model_validator

from trustdesk.config import ApiUser
from trustdesk.graph.questionnaire import resume, start
from trustdesk.questionnaire.xlsx import (
    QuestionnaireError,
    detect_columns,
    load_questions,
    write_answers,
)
from trustdesk.store import audit

STATIC = Path(__file__).parent / "static"
# The review page's files, by name. Only these can be served: no path from the URL ever
# reaches the file system.
STATIC_FILES = {
    "review.js": "text/javascript; charset=utf-8",
    "review.css": "text/css; charset=utf-8",
}
# Browser rules for the page: load scripts, styles and data only from this server, run no
# inline script, and never let another site put the page in a frame.
PAGE_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; "
        "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
        "frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


class ReviewDecision(BaseModel):
    decision: Literal["approve", "edit", "reject"]
    reviewer: str = Field(min_length=1)
    text: str = ""  # the reviewer's own answer, used only with "edit"

    @model_validator(mode="after")
    def edit_needs_text(self) -> "ReviewDecision":
        if self.decision == "edit" and not self.text.strip():
            raise ValueError("an edit needs the new answer in 'text'")
        return self


def create_app(
    deps: Any | None = None,
    upload_dir: Path | None = None,
    audit_db: Path | None = None,
    users: list[ApiUser] | None = None,
) -> Any:
    """Return a FastAPI app. `deps` lets tests inject fakes (see tests/test_graph.py)."""
    import httpx
    from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response, UploadFile

    from trustdesk.config import path, settings

    app = FastAPI(title="TrustDesk")
    cfg = settings()
    api_users = cfg.api.users if users is None else users
    audit_path = audit_db or path(cfg.graph.audit_db)
    root = upload_dir or path(cfg.data_dir) / "questionnaires"
    app.state.questionnaires = {}  # id -> (file, mapping, rows); lost on restart
    app.state.runs = {}  # id -> QuestionnaireRun
    app.state.graph = None
    run_lock = threading.Lock()
    review_lock = threading.Lock()
    export_lock = threading.Lock()

    def current_user(x_api_key: Annotated[str | None, Header()] = None) -> ApiUser | None:
        if not api_users:
            return None  # open dev mode
        if x_api_key:
            digest = hashlib.sha256(x_api_key.encode()).hexdigest()
            for user in api_users:
                if hmac.compare_digest(digest, user.key_sha256.lower()):
                    return user
        raise HTTPException(status_code=401, detail="Missing or unknown X-API-Key")

    def allow(*roles: str) -> Callable[..., ApiUser | None]:
        def check(user: Annotated[ApiUser | None, Depends(current_user)]) -> ApiUser | None:
            if user is not None and user.role not in roles:
                raise HTTPException(status_code=403, detail=f"The {user.role} role cannot do this")
            return user

        return check

    drafters = Depends(allow("sales", "security"))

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

    @app.post("/questionnaires", status_code=201, dependencies=[drafters])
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

    def get_graph() -> Any:
        if app.state.graph is None:  # built on first use: it loads the models
            if deps is None:
                from trustdesk.graph.runtime import open_graph

                app.state.graph, _ = open_graph(cfg)  # connection lives as long as the app
            else:
                from langgraph.checkpoint.memory import InMemorySaver

                from trustdesk.graph.build import build_graph

                app.state.graph = build_graph(deps, InMemorySaver())
        return app.state.graph

    @app.post("/questionnaires/{questionnaire_id}/run", dependencies=[drafters])
    def run_questionnaire(questionnaire_id: str) -> dict[str, Any]:
        if questionnaire_id not in app.state.questionnaires:
            raise HTTPException(status_code=404, detail="Unknown questionnaire id")
        with run_lock:  # two requests at once must not run the same questions twice
            if questionnaire_id in app.state.runs:
                raise HTTPException(status_code=409, detail="This questionnaire was already run")
            _, _, rows = app.state.questionnaires[questionnaire_id]
            run = start(get_graph(), questionnaire_id, rows)
            app.state.runs[questionnaire_id] = run
        return {"id": questionnaire_id, "pending": len(run.pending), "finished": len(run.finished)}

    @app.get("/questionnaires/{questionnaire_id}", dependencies=[drafters])
    def progress(questionnaire_id: str) -> dict[str, Any]:
        if questionnaire_id not in app.state.questionnaires:
            raise HTTPException(status_code=404, detail="Unknown questionnaire id")
        _, _, rows = app.state.questionnaires[questionnaire_id]
        run = app.state.runs.get(questionnaire_id)
        statuses: dict[int, str] = {}  # row -> pending / approved / rejected
        if run is not None:
            statuses = {p.row: "pending" for p in list(run.pending)}
            statuses |= {row: state["status"] for row, state in list(run.finished.items())}
        items = [
            {
                "thread_id": f"{questionnaire_id}-{r.row}",
                "row": r.row,
                "question": r.text,
                "status": statuses.get(r.row, "not_run"),
            }
            for r in rows
        ]
        counts = Counter(item["status"] for item in items)
        return {"id": questionnaire_id, "counts": dict(counts), "items": items}

    @app.get("/questions/{thread_id}", dependencies=[drafters])
    def question(thread_id: str) -> dict[str, Any]:
        run = app.state.runs.get(thread_id.rsplit("-", 1)[0])
        if run is not None:
            for p in list(run.pending):
                if p.thread_id == thread_id:
                    return {**p.payload, "thread_id": thread_id, "status": "pending"}
            for row, state in list(run.finished.items()):
                if f"{run.questionnaire_id}-{row}" == thread_id:
                    keys = ("question", "draft", "checks", "verification", "guard_flags")
                    sources = [
                        {"chunk_id": h["chunk_id"], "url": h["url"], "section": h["heading_path"]}
                        for h in state.get("hits", [])
                    ]
                    return {
                        **{key: state.get(key) for key in keys},
                        "sources": sources,
                        "thread_id": thread_id,
                        "status": state["status"],
                        "final_answer": state["final_answer"],
                    }
        raise HTTPException(status_code=404, detail="Unknown question, or it has not been run")

    @app.post("/questions/{thread_id}/review")
    def review(
        thread_id: str,
        body: ReviewDecision,
        user: Annotated[ApiUser | None, Depends(allow("security"))],
    ) -> dict[str, Any]:
        decision = body.model_dump()
        if user is not None:
            decision["reviewer"] = user.name  # the audit log names the key's owner, not the body
        run = app.state.runs.get(thread_id.rsplit("-", 1)[0])
        with review_lock:  # a double click must not review the same question twice
            if run is not None and any(p.thread_id == thread_id for p in run.pending):
                resume(get_graph(), run, thread_id, decision)
                return question(thread_id)
        question(thread_id)  # raises 404 if the question does not exist
        raise HTTPException(status_code=409, detail="This question was already reviewed")

    @app.get("/questionnaires/{questionnaire_id}/export", dependencies=[drafters])
    def export(questionnaire_id: str) -> Response:
        if questionnaire_id not in app.state.questionnaires:
            raise HTTPException(status_code=404, detail="Unknown questionnaire id")
        run = app.state.runs.get(questionnaire_id)
        if run is None:
            raise HTTPException(status_code=409, detail="Run the questionnaire first")
        source, mapping, _ = app.state.questionnaires[questionnaire_id]
        answers = {
            row: state["final_answer"]
            for row, state in list(run.finished.items())
            if state["status"] == "approved"
        }
        with export_lock:  # two downloads must not write the same file at once
            out = write_answers(source, source.with_name("export.xlsx"), mapping, answers)
            content = out.read_bytes()
        return Response(
            content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f'attachment; filename="answers-{questionnaire_id}.xlsx"'
            },
        )

    @app.get("/audit", dependencies=[Depends(allow("security"))])
    def audit_log(limit: Annotated[int, Query(ge=1, le=200)] = 20) -> list[dict[str, Any]]:
        return audit.recent(audit_path, limit)  # newest first

    @app.get("/", include_in_schema=False)
    @app.get("/review", include_in_schema=False)
    def review_page() -> Response:
        html = (STATIC / "review.html").read_bytes()
        return Response(html, media_type="text/html; charset=utf-8", headers=PAGE_HEADERS)

    @app.get("/static/{name}", include_in_schema=False)
    def static_file(name: str) -> Response:
        if name not in STATIC_FILES:
            raise HTTPException(status_code=404, detail="Not found")
        content = (STATIC / name).read_bytes()
        return Response(content, media_type=STATIC_FILES[name], headers=PAGE_HEADERS)

    return app
