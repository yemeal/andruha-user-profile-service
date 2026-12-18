"""Внутренний API последнего визита с реальным PostgreSQL."""

from uuid import uuid4

import httpx2
import pytest
from dishka import Scope, provide
from pydantic import SecretStr
from tests.integration.http_support import tokens as tokens
from tests.integration.test_internal_provisioning import BODY, HEADERS
from tests.integration.test_profile_http_postgres import LiveOverrides
from tests.integration.test_profile_persistence import (
    profile_hot_store as profile_hot_store,
)
from tests.integration.test_profile_persistence import (
    profile_sessions as profile_sessions,
)

from app.core.settings import InternalAPISettings
from app.entrypoints.http.di import HTTPProvider
from app.entrypoints.http.main import create_app
from app.infrastructure.di import create_container

pytestmark = pytest.mark.integration
PRESENCE_URL = "/internal/v1/presence"
PRESENCE_HEADERS = {"X-Service-Token": "test-presence-token"}


class PresenceOverrides(LiveOverrides):
    @provide(scope=Scope.APP, override=True)
    def internal_api_settings(self) -> InternalAPISettings:
        return InternalAPISettings(
            token=SecretStr("test-service-token"),
            presence_token=SecretStr("test-presence-token"),
        )


@pytest.fixture
async def presence_client(profile_sessions, profile_hot_store, tokens):
    app = create_app(
        create_container(
            HTTPProvider(),
            PresenceOverrides(profile_sessions, profile_hot_store, tokens.settings),
        )
    )
    async with (
        app.router.lifespan_context(app),
        httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app), base_url="http://test"
        ) as client,
    ):
        yield client


async def test_last_seen_survives_an_older_batch_and_requires_presence_token(
    presence_client, tokens
):
    user_id = str(uuid4())
    missing = str(uuid4())
    assert (
        await presence_client.put(
            f"/internal/v1/profiles/{user_id}", headers=HEADERS, json=BODY
        )
    ).status_code == 204

    newer = "2026-02-01T10:00:00Z"
    older = "2026-02-01T09:00:00Z"
    request = {"user_ids": [user_id, missing]}
    assert (
        await presence_client.post(PRESENCE_URL, headers=HEADERS, json=request)
    ).status_code == 401
    before = await presence_client.post(
        PRESENCE_URL, headers=PRESENCE_HEADERS, json=request
    )
    assert before.status_code == 200
    assert before.json() == [{"user_id": user_id, "last_seen_at": None}]

    for date in (newer, older):
        result = await presence_client.put(
            PRESENCE_URL,
            headers=PRESENCE_HEADERS,
            json={
                "items": [
                    {"user_id": user_id, "last_seen_at": date},
                    {"user_id": missing, "last_seen_at": date},
                ]
            },
        )
        assert result.status_code == 204

    after = await presence_client.post(
        PRESENCE_URL, headers=PRESENCE_HEADERS, json=request
    )
    assert after.status_code == 200
    assert after.headers["cache-control"] == "no-store"
    assert after.json() == [{"user_id": user_id, "last_seen_at": newer}]
    own = await presence_client.get(
        "/api/v1/profiles/me", headers=tokens.authorization(user_id)
    )
    assert own.status_code == 200 and own.json()["version"] == 1
    assert "last_seen_at" not in own.json()
