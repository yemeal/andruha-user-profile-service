from uuid import uuid4

import pytest
from tests.integration.http_support import client as client
from tests.integration.http_support import harness as harness
from tests.integration.http_support import tokens as tokens

pytestmark = pytest.mark.integration


def test_delete_avatar_preserves_profile_text_and_replays(client, harness, tokens):
    harness.seed_profile(avatar_key=str(uuid4()), bio="Keep bio")
    headers = tokens.mutation(harness.user_id)
    response = client.delete("/api/v1/profiles/me/avatar", headers=headers)

    assert response.status_code == 200
    assert response.headers["etag"] == '"2"'
    assert response.json()["avatar_key"] is None
    assert response.json()["bio"] == "Keep bio"
    replay = client.delete("/api/v1/profiles/me/avatar", headers=headers)
    assert replay.status_code == 200 and replay.json() == response.json()


def test_put_avatar_checks_storage_and_replays(client, harness, tokens):
    harness.seed_profile(bio="Keep bio")
    object_id = uuid4()
    harness.objects.ready[object_id] = (harness.user_id, "avatar")
    headers = tokens.mutation(harness.user_id)
    body = {"objectId": str(object_id)}
    response = client.put("/api/v1/profiles/me/avatar", headers=headers, json=body)

    assert response.status_code == 200
    assert response.headers["etag"] == '"2"'
    assert response.json()["avatar_key"] == str(object_id)
    assert response.json()["bio"] == "Keep bio"
    harness.objects.ready.clear()
    replay = client.put("/api/v1/profiles/me/avatar", headers=headers, json=body)
    assert replay.status_code == 200 and replay.json() == response.json()


def test_download_avatar_respects_privacy_for_both_viewers(client, harness, tokens):
    object_id = uuid4()
    harness.seed_profile(avatar_key=str(object_id))
    harness.seed_settings()
    harness.objects.ready[object_id] = (harness.user_id, "avatar")
    url = f"/api/v1/profiles/{harness.user_id}/avatar/download"
    owner = tokens.authorization(harness.user_id)
    other = tokens.authorization(harness.other_user_id)

    for viewer in (owner, other):
        response = client.get(url, headers=viewer)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert set(response.json()) == {"url", "expiresAt"}

    hidden = client.patch(
        "/api/v1/settings/me",
        headers=tokens.mutation(harness.user_id),
        json={"privacy": {"who_can_see_avatar": "NOBODY"}},
    )
    assert hidden.status_code == 200
    assert client.get(url, headers=owner).status_code == 200
    assert client.get(url, headers=other).status_code == 404
