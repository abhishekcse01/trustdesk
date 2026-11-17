"""Tests for roadmap task 4D. Remove the skip marker once create_app exists."""

import pytest


@pytest.mark.skip(reason="Roadmap 4D: add fastapi, implement create_app, then remove this marker")
def test_health() -> None:
    from fastapi.testclient import TestClient

    from trustdesk.api.app import create_app

    client = TestClient(create_app())
    r = client.get("/health")
    assert r.status_code == 200
