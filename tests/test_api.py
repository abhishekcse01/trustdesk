"""Tests for roadmap task 4D."""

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
