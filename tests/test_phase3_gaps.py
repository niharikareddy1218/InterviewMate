from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
import pymupdf

from app.database import connection
from app.main import app
from app.routes import candidate as candidate_route


@pytest.fixture
def database_mocks(monkeypatch):
    async def no_op_connect():
        return None

    async def no_op_close():
        return None

    database = MagicMock()
    database.__getitem__.side_effect = lambda name: database.collections[name]
    database.collections = {
        "candidates": MagicMock(),
        "interviews": MagicMock(),
    }
    database.collections["candidates"].insert_one = AsyncMock()
    database.collections["interviews"].insert_one = AsyncMock()
    monkeypatch.setattr(connection, "_database", database)
    monkeypatch.setattr(connection, "connect_to_mongodb", no_op_connect)
    monkeypatch.setattr(connection, "close_mongodb_connection", no_op_close)
    return database


def test_candidate_registration_persists_interview(database_mocks):
    with TestClient(app) as client:
        response = client.post(
            "/api/candidates",
            json={"name": "Asha", "target_role": "Python Developer"},
        )

    assert response.status_code == 201
    interview_insert = database_mocks.collections["interviews"].insert_one.await_args.args[0]
    candidate_insert = database_mocks.collections["candidates"].insert_one.await_args.args[0]
    assert interview_insert["_id"] == candidate_insert["interview_id"]
    assert interview_insert["candidate_id"] == candidate_insert["candidate_id"]
    assert interview_insert["target_role"] == "Python Developer"
    assert interview_insert["status"] == "created"


def test_resume_database_read_failure_uses_standard_error(monkeypatch):
    async def no_op_connect():
        return None

    async def no_op_close():
        return None

    candidates = MagicMock()
    candidates.find_one = AsyncMock(side_effect=RuntimeError("database read failed"))
    database = MagicMock()
    database.__getitem__.return_value = candidates
    monkeypatch.setattr(connection, "_database", database)
    monkeypatch.setattr(connection, "connect_to_mongodb", no_op_connect)
    monkeypatch.setattr(connection, "close_mongodb_connection", no_op_close)

    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Verification resume text.")
    pdf_bytes = bytes(pdf.tobytes())
    pdf.close()

    with TestClient(app) as client:
        response = client.post(
            "/api/interviews/unknown/resume",
            files={
                "file": (
                    "resume.pdf",
                    pdf_bytes,
                    "application/pdf",
                )
            },
        )

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "DATABASE_UNAVAILABLE",
            "message": "The database service is temporarily unavailable.",
            "retryable": True,
        }
    }


def test_candidate_database_connection_failure_uses_standard_error(monkeypatch):
    async def no_op_connect():
        return None

    async def no_op_close():
        return None

    monkeypatch.setattr(connection, "connect_to_mongodb", no_op_connect)
    monkeypatch.setattr(connection, "close_mongodb_connection", no_op_close)
    monkeypatch.setattr(
        candidate_route,
        "get_database",
        MagicMock(side_effect=RuntimeError("database not initialized")),
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/candidates",
            json={"name": "Asha", "target_role": "Python Developer"},
        )

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "DATABASE_UNAVAILABLE",
            "message": "The database service is temporarily unavailable.",
            "retryable": True,
        }
    }
