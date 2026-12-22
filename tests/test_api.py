"""Tests for roadmap tasks 4D (API) and 4E (review page)."""

import re
from pathlib import Path


def test_health() -> None:
    from fastapi.testclient import TestClient

    from trustdesk.api.app import create_app

    client = TestClient(create_app())
    r = client.get("/health")
    assert r.status_code == 200


def test_upload_detects_columns_and_counts_questions(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from tests.test_questionnaire import make_sheet
    from trustdesk.api.app import create_app

    sheet = make_sheet(tmp_path / "q.xlsx")
    client = TestClient(create_app(upload_dir=tmp_path / "uploads"))
    r = client.post("/questionnaires", files={"file": ("q.xlsx", sheet.read_bytes())})
    assert r.status_code == 201
    body = r.json()
    assert body["mapping"]["question_col"] == "C" and body["mapping"]["answer_col"] == "D"
    assert body["questions"] == 2
    assert (tmp_path / "uploads" / body["id"] / "input.xlsx").is_file()


def test_upload_rejects_a_file_that_is_not_excel(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from trustdesk.api.app import create_app

    client = TestClient(create_app(upload_dir=tmp_path))
    r = client.post("/questionnaires", files={"file": ("q.xlsx", b"not a spreadsheet")})
    assert r.status_code == 400
    assert not list(tmp_path.iterdir())  # nothing left behind


def test_run_queues_every_question_for_review(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from tests.test_graph import GOOD, make_deps
    from tests.test_questionnaire import make_sheet
    from trustdesk.api.app import create_app

    saved: list[dict] = []
    app = create_app(make_deps(3.0, GOOD, saved), upload_dir=tmp_path / "uploads")
    client = TestClient(app)
    sheet = make_sheet(tmp_path / "q.xlsx")
    qid = client.post("/questionnaires", files={"file": ("q.xlsx", sheet.read_bytes())}).json()[
        "id"
    ]

    r = client.post(f"/questionnaires/{qid}/run")
    assert r.status_code == 200
    assert r.json() == {"id": qid, "pending": 2, "finished": 0}
    assert not saved  # nothing is saved before a human decides
    assert client.post(f"/questionnaires/{qid}/run").status_code == 409
    assert client.post("/questionnaires/nope/run").status_code == 404


def test_progress_shows_status_before_and_after_run(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from tests.test_graph import GOOD, make_deps
    from tests.test_questionnaire import make_sheet
    from trustdesk.api.app import create_app

    client = TestClient(create_app(make_deps(3.0, GOOD, []), upload_dir=tmp_path / "uploads"))
    sheet = make_sheet(tmp_path / "q.xlsx")
    qid = client.post("/questionnaires", files={"file": ("q.xlsx", sheet.read_bytes())}).json()[
        "id"
    ]

    assert client.get(f"/questionnaires/{qid}").json()["counts"] == {"not_run": 2}
    client.post(f"/questionnaires/{qid}/run")
    body = client.get(f"/questionnaires/{qid}").json()
    assert body["counts"] == {"pending": 2}
    assert [i["thread_id"] for i in body["items"]] == [f"{qid}-2", f"{qid}-4"]
    assert client.get("/questionnaires/nope").status_code == 404


def test_question_shows_draft_while_pending_and_answer_after_review(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from tests.test_graph import GOOD, make_deps
    from tests.test_questionnaire import make_sheet
    from trustdesk.api.app import create_app
    from trustdesk.graph.questionnaire import resume

    app = create_app(make_deps(3.0, GOOD, []), upload_dir=tmp_path / "uploads")
    client = TestClient(app)
    sheet = make_sheet(tmp_path / "q.xlsx")
    qid = client.post("/questionnaires", files={"file": ("q.xlsx", sheet.read_bytes())}).json()[
        "id"
    ]
    assert client.get(f"/questions/{qid}-2").status_code == 404  # not run yet
    client.post(f"/questionnaires/{qid}/run")

    body = client.get(f"/questions/{qid}-2").json()
    assert body["status"] == "pending"
    assert body["draft"]["answer_text"] == GOOD.answer_text
    assert body["verification"]["route"] == "review"
    assert body["sources"][0]["chunk_id"] == "c1"

    decision = {"decision": "approve", "reviewer": "me"}
    resume(app.state.graph, app.state.runs[qid], f"{qid}-2", decision)
    body = client.get(f"/questions/{qid}-2").json()
    assert body["status"] == "approved" and body["final_answer"] == GOOD.answer_text
    assert client.get(f"/questions/{qid}-99").status_code == 404


def test_review_edits_and_rejects_then_refuses_a_second_review(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from tests.test_graph import GOOD, make_deps
    from tests.test_questionnaire import make_sheet
    from trustdesk.api.app import create_app

    saved: list[dict] = []
    client = TestClient(create_app(make_deps(3.0, GOOD, saved), upload_dir=tmp_path / "uploads"))
    sheet = make_sheet(tmp_path / "q.xlsx")
    qid = client.post("/questionnaires", files={"file": ("q.xlsx", sheet.read_bytes())}).json()[
        "id"
    ]
    client.post(f"/questionnaires/{qid}/run")
    url = f"/questions/{qid}-2/review"

    assert client.post(url, json={"decision": "aprove", "reviewer": "me"}).status_code == 422
    assert client.post(url, json={"decision": "edit", "reviewer": "me"}).status_code == 422
    assert not saved

    edited = {"decision": "edit", "reviewer": "me", "text": "Yes, AES-256."}
    r = client.post(url, json=edited)
    assert r.json()["status"] == "approved" and r.json()["final_answer"] == "Yes, AES-256."
    rejected = {"decision": "reject", "reviewer": "me"}
    assert client.post(f"/questions/{qid}-4/review", json=rejected).json()["status"] == "rejected"

    assert client.post(url, json=edited).status_code == 409
    assert client.post(f"/questions/{qid}-99/review", json=rejected).status_code == 404
    assert [e["decision"] for e in saved] == ["edit", "reject"]
    counts = client.get(f"/questionnaires/{qid}").json()["counts"]
    assert counts == {"approved": 1, "rejected": 1}


def test_export_fills_only_approved_answers(tmp_path: Path) -> None:
    from io import BytesIO

    from fastapi.testclient import TestClient
    from openpyxl import load_workbook

    from tests.test_graph import GOOD, make_deps
    from tests.test_questionnaire import make_sheet
    from trustdesk.api.app import create_app

    client = TestClient(create_app(make_deps(3.0, GOOD, []), upload_dir=tmp_path / "uploads"))
    sheet = make_sheet(tmp_path / "q.xlsx")
    qid = client.post("/questionnaires", files={"file": ("q.xlsx", sheet.read_bytes())}).json()[
        "id"
    ]
    url = f"/questionnaires/{qid}/export"
    assert client.get(url).status_code == 409  # not run yet
    client.post(f"/questionnaires/{qid}/run")
    edited = {"decision": "edit", "reviewer": "me", "text": "Yes, AES-256."}
    client.post(f"/questions/{qid}-2/review", json=edited)  # row 4 stays pending

    r = client.get(url)
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    ws = load_workbook(BytesIO(r.content))["Security"]
    assert ws["D2"].value == "Yes, AES-256." and ws["D4"].value is None
    assert client.get("/questionnaires/nope/export").status_code == 404


def test_audit_lists_reviews_newest_first(tmp_path: Path) -> None:
    from dataclasses import replace

    from fastapi.testclient import TestClient

    from tests.test_graph import GOOD, make_deps
    from tests.test_questionnaire import make_sheet
    from trustdesk.api.app import create_app
    from trustdesk.store import audit

    db = tmp_path / "audit.sqlite"
    deps = replace(make_deps(3.0, GOOD, []), save=lambda e: audit.record(db, e))
    client = TestClient(create_app(deps, upload_dir=tmp_path / "uploads", audit_db=db))
    assert client.get("/audit").json() == []
    sheet = make_sheet(tmp_path / "q.xlsx")
    qid = client.post("/questionnaires", files={"file": ("q.xlsx", sheet.read_bytes())}).json()[
        "id"
    ]
    client.post(f"/questionnaires/{qid}/run")
    for row, decision in ((2, "approve"), (4, "reject")):
        body = {"decision": decision, "reviewer": "me"}
        client.post(f"/questions/{qid}-{row}/review", json=body)

    rows = client.get("/audit").json()
    assert [r["question_id"] for r in rows] == [f"{qid}-4", f"{qid}-2"]
    assert rows[0]["status"] == "rejected" and len(rows[0]["payload_sha256"]) == 64
    assert len(client.get("/audit?limit=1").json()) == 1
    assert client.get("/audit?limit=0").status_code == 422


def test_review_page_and_its_files_are_served_with_safety_headers(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from trustdesk.api.app import create_app

    client = TestClient(create_app(upload_dir=tmp_path))
    for url in ("/", "/review"):
        r = client.get(url)
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
        assert "script-src 'self'" in r.headers["content-security-policy"]
        assert r.headers["x-content-type-options"] == "nosniff"
        assert '<script src="/static/review.js"' in r.text
    js = client.get("/static/review.js")
    assert js.status_code == 200 and js.headers["content-type"].startswith("text/javascript")
    assert client.get("/static/review.css").status_code == 200
    # Only the named files can be fetched; anything else, including a path, is 404.
    for bad in ("/static/review.html", "/static/app.py", "/static/..%2Fapp.py"):
        assert client.get(bad).status_code == 404


def test_review_page_never_inserts_text_as_html() -> None:
    """The page shows model and spreadsheet text, so it must only use textContent."""
    from trustdesk.api.app import STATIC

    js = (STATIC / "review.js").read_text(encoding="utf-8")
    for risky in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert risky not in js, f"review.js uses {risky}"
    assert 'protocol !== "http:" && parsed.protocol !== "https:"' in js  # links: http(s) only
    html = (STATIC / "review.html").read_text(encoding="utf-8")
    assert "<script>" not in html  # no inline script block
    assert not re.search(r"\son[a-z]+\s*=", html)  # no inline handlers such as onclick=


def test_reviewed_question_still_lists_its_sources(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from tests.test_graph import GOOD, make_deps
    from tests.test_questionnaire import make_sheet
    from trustdesk.api.app import create_app

    client = TestClient(create_app(make_deps(3.0, GOOD, []), upload_dir=tmp_path / "uploads"))
    sheet = make_sheet(tmp_path / "q.xlsx")
    qid = client.post("/questionnaires", files={"file": ("q.xlsx", sheet.read_bytes())}).json()[
        "id"
    ]
    client.post(f"/questionnaires/{qid}/run")
    decision = {"decision": "approve", "reviewer": "me"}
    body = client.post(f"/questions/{qid}-2/review", json=decision).json()
    assert body["status"] == "approved"
    assert body["sources"] == [
        {"chunk_id": "c1", "url": "https://example.com/enc", "section": "Enc > Rest"}
    ]


def test_roles_sales_drafts_security_approves(tmp_path: Path) -> None:
    import hashlib

    from fastapi.testclient import TestClient

    from tests.test_graph import GOOD, make_deps
    from tests.test_questionnaire import make_sheet
    from trustdesk.api.app import create_app
    from trustdesk.config import ApiUser

    def user(name: str, role: str, key: str) -> ApiUser:
        return ApiUser(name=name, role=role, key_sha256=hashlib.sha256(key.encode()).hexdigest())  # type: ignore[arg-type]

    users = [user("alice", "sales", "sales-key"), user("sam", "security", "sec-key")]
    from dataclasses import replace

    from trustdesk.store import audit

    db = tmp_path / "audit.sqlite"
    deps = replace(make_deps(3.0, GOOD, []), save=lambda e: audit.record(db, e))
    app = create_app(deps, upload_dir=tmp_path / "uploads", audit_db=db, users=users)
    client = TestClient(app)
    sales, sec = {"X-API-Key": "sales-key"}, {"X-API-Key": "sec-key"}
    sheet = make_sheet(tmp_path / "q.xlsx").read_bytes()

    assert client.get("/health").status_code == 200  # open
    assert client.get("/").status_code == 200  # the page itself is open
    assert client.post("/questionnaires", files={"file": ("q.xlsx", sheet)}).status_code == 401
    bad = {"X-API-Key": "nope"}
    assert (
        client.post("/questionnaires", files={"file": ("q.xlsx", sheet)}, headers=bad).status_code
        == 401
    )

    qid = client.post("/questionnaires", files={"file": ("q.xlsx", sheet)}, headers=sales).json()[
        "id"
    ]
    assert client.post(f"/questionnaires/{qid}/run", headers=sales).status_code == 200
    assert client.get(f"/questionnaires/{qid}", headers=sales).status_code == 200

    decision = {"decision": "approve", "reviewer": "someone-else"}
    url = f"/questions/{qid}-2/review"
    assert client.post(url, json=decision, headers=sales).status_code == 403
    assert client.get("/audit", headers=sales).status_code == 403

    assert client.post(url, json=decision, headers=sec).status_code == 200
    audit_rows = client.get("/audit", headers=sec).json()
    assert audit_rows[0]["reviewer"] == "sam"  # the key's owner, not the name in the body
    assert client.get(f"/questionnaires/{qid}/export", headers=sales).status_code == 200
