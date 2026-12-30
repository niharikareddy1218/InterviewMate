import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi.testclient import TestClient

from app.database import connection
from app.main import app
from app.routes import interview as interview_route
from app.services import avatar_service
from app.services.avatar_service import AvatarAvailability, BeyondPresenceService


def no_op_lifespan(monkeypatch):
    async def no_op_connect():
        return None

    async def no_op_close():
        return None

    monkeypatch.setattr(connection, "connect_to_mongodb", no_op_connect)
    monkeypatch.setattr(connection, "close_mongodb_connection", no_op_close)


def configure_database(monkeypatch):
    database = MagicMock()
    interviews = MagicMock()
    interviews.find_one = AsyncMock(
        return_value={
            "interview_id": "interview-1",
            "status": "created",
        }
    )
    database.__getitem__.return_value = interviews
    monkeypatch.setattr(interview_route, "get_database", lambda: database)


def configure_provider_settings(monkeypatch, api_key="test-key", avatar_id="test-avatar"):
    monkeypatch.setattr(
        avatar_service,
        "settings",
        SimpleNamespace(
            beyond_presence_api_key=api_key,
            beyond_presence_avatar_id=avatar_id,
        ),
    )
    monkeypatch.setattr(
        interview_route,
        "settings",
        SimpleNamespace(
            beyond_presence_api_key=api_key,
            beyond_presence_agent_id="test-agent",
        ),
    )


def test_missing_api_key_returns_text_fallback(monkeypatch):
    configure_provider_settings(monkeypatch, api_key=None)
    result = asyncio.run(BeyondPresenceService().check_availability())

    assert result.available is False
    assert result.fallback_to_text is True


def test_missing_avatar_id_returns_text_fallback(monkeypatch):
    configure_provider_settings(monkeypatch, avatar_id=None)
    result = asyncio.run(BeyondPresenceService().check_availability())

    assert result.available is False
    assert result.fallback_to_text is True


@pytest.mark.parametrize(
    ("verify_status", "avatar_status"),
    [
        (401, 200),
        (204, 401),
    ],
)
def test_authentication_errors_return_text_fallback(
    monkeypatch,
    verify_status,
    avatar_status,
):
    configure_provider_settings(monkeypatch)
    client = MagicMock()
    client.get = AsyncMock(
        side_effect=[
            httpx.Response(verify_status),
            httpx.Response(avatar_status),
        ]
    )

    result = asyncio.run(BeyondPresenceService(client).check_availability())

    assert result.available is False
    assert result.fallback_to_text is True


@pytest.mark.parametrize(
    ("verify_status", "avatar_status"),
    [
        (402, 200),
        (204, 402),
        (429, 200),
        (204, 429),
    ],
)
def test_usage_payment_and_concurrency_limits_return_text_fallback(
    monkeypatch,
    verify_status,
    avatar_status,
):
    configure_provider_settings(monkeypatch)
    client = MagicMock()
    client.get = AsyncMock(
        side_effect=[
            httpx.Response(verify_status),
            httpx.Response(avatar_status),
        ]
    )

    result = asyncio.run(BeyondPresenceService(client).check_availability())

    assert result.available is False
    assert result.fallback_to_text is True


def test_timeout_returns_text_fallback(monkeypatch):
    configure_provider_settings(monkeypatch)
    client = MagicMock()
    client.get = AsyncMock(side_effect=httpx.TimeoutException("timeout"))

    result = asyncio.run(BeyondPresenceService(client).check_availability())

    assert result.available is False
    assert result.fallback_to_text is True


def test_provider_failure_returns_text_fallback(monkeypatch):
    configure_provider_settings(monkeypatch)
    client = MagicMock()
    client.get = AsyncMock(side_effect=httpx.ConnectError("provider unavailable"))

    result = asyncio.run(BeyondPresenceService(client).check_availability())

    assert result.available is False
    assert result.fallback_to_text is True


def test_malformed_provider_response_returns_text_fallback(monkeypatch):
    configure_provider_settings(monkeypatch)
    response = MagicMock()
    response.status_code = 200
    response.json.side_effect = ValueError("invalid JSON")
    client = MagicMock()
    client.get = AsyncMock(
        side_effect=[
            httpx.Response(204),
            response,
        ]
    )

    result = asyncio.run(BeyondPresenceService(client).check_availability())

    assert result.available is False
    assert result.fallback_to_text is True


def test_unexpected_provider_failure_returns_text_fallback(monkeypatch):
    configure_provider_settings(monkeypatch)
    client = MagicMock()
    client.get = AsyncMock(side_effect=RuntimeError("unexpected failure"))

    result = asyncio.run(BeyondPresenceService(client).check_availability())

    assert result.available is False
    assert result.fallback_to_text is True


def test_missing_provider_configuration_endpoint_returns_text_fallback(monkeypatch):
    no_op_lifespan(monkeypatch)
    configure_database(monkeypatch)
    monkeypatch.setattr(
        BeyondPresenceService,
        "check_availability",
        AsyncMock(
            return_value=AvatarAvailability(
                available=False,
                reason="Beyond Presence avatar integration is not configured.",
            )
        ),
    )

    with TestClient(app) as client:
        response = client.post("/api/interviews/interview-1/avatar-session")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "fallback"
    assert payload["mode"] == "text"
    assert payload["fallback_to_text"] is True


def test_livekit_room_configuration_endpoint_returns_session(monkeypatch):
    no_op_lifespan(monkeypatch)
    configure_database(monkeypatch)
    configure_provider_settings(monkeypatch)
    monkeypatch.setattr(
        BeyondPresenceService,
        "create_livekit_room",
        AsyncMock(
            return_value={
                "id": "conversation-1",
                "livekit_url": "wss://example.livekit.cloud",
                "livekit_token": "temporary-test-token",
            }
        ),
    )

    with TestClient(app) as client:
        response = client.post("/api/interviews/interview-1/avatar-session")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["mode"] == "video"
    assert payload["fallback_to_text"] is False
    assert payload["conversation_id"] == "conversation-1"


def test_livekit_room_failure_endpoint_returns_text_fallback(monkeypatch):
    no_op_lifespan(monkeypatch)
    configure_database(monkeypatch)
    configure_provider_settings(monkeypatch)
    monkeypatch.setattr(
        BeyondPresenceService,
        "create_livekit_room",
        AsyncMock(side_effect=RuntimeError("payment or usage limit")),
    )

    with TestClient(app) as client:
        response = client.post("/api/interviews/interview-1/avatar-session")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "fallback"
    assert payload["mode"] == "text"
    assert payload["fallback_to_text"] is True


def test_available_provider_does_not_report_fake_live_session(monkeypatch):
    no_op_lifespan(monkeypatch)
    configure_database(monkeypatch)
    monkeypatch.setattr(
        BeyondPresenceService,
        "check_availability",
        AsyncMock(
            return_value=AvatarAvailability(
                available=False,
                reason="Beyond Presence live session setup is unavailable.",
                fallback_to_text=True,
            )
        ),
    )

    with TestClient(app) as client:
        response = client.post("/api/interviews/interview-1/avatar-session")

    payload = response.json()
    assert response.status_code == 200
    assert payload["status"] == "fallback"
    assert payload["mode"] == "text"
    assert payload["fallback_to_text"] is True
