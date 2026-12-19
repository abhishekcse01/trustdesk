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
