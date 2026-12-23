from uuid import UUID, uuid4

import pytest
from tests.integration.http_support import client as client
from tests.integration.http_support import tokens as tokens
from tests.unit.application.support import HandlerHarness, MemoryObjects

from app.application.ports.object_storage import ProfileObjectNotFoundError

pytestmark = pytest.mark.integration


class BannerObjects(MemoryObjects):
    def __init__(self):
        super().__init__()
        self.banners: set[tuple[UUID, UUID, UUID, UUID]] = set()

    async def require_profile_banner(
        self, owner_id: UUID, source_id: UUID, object_id: UUID, poster_id: UUID
    ) -> None:
        if (owner_id, source_id, object_id, poster_id) not in self.banners:
            raise ProfileObjectNotFoundError()


@pytest.fixture
def harness():
    harness = HandlerHarness()
    harness.objects = BannerObjects()
    return harness


def test_banner_binding_only_publishes_verified_crops_and_owner_can_recrop(
    client, harness, tokens
):
    harness.seed_profile()
    harness.seed_settings()
    source_id, object_id, poster_id = uuid4(), uuid4(), uuid4()
    objects = harness.objects
    for key, purpose in (
        (source_id, "profile_banner_source"),
        (object_id, "profile_banner"),
        (poster_id, "profile_banner"),
    ):
        objects.ready[key] = (harness.user_id, purpose)
    objects.banners.add((harness.user_id, source_id, object_id, poster_id))
    owner_auth = tokens.authorization(harness.user_id)
    other_auth = tokens.authorization(harness.other_user_id)
    url = f"/api/v1/profiles/{harness.user_id}"
    banner = {"kind": "file", "object_id": str(object_id), "poster_id": str(poster_id)}
    payload = {"banner": banner, "banner_source_key": str(source_id)}

    saved = client.patch(
        "/api/v1/profiles/me", headers=tokens.mutation(harness.user_id), json=payload
    )
    assert saved.status_code == 200 and saved.json()["banner_source_key"] == str(
        source_id
    )
    assert client.get(url, headers=other_auth).json()["banner"] == banner
    assert "banner_source_key" not in client.get(url, headers=other_auth).json()
    assert (
        client.get("/api/v1/profiles/me/banner/source/download", headers=owner_auth)
        .json()["url"]
        .endswith(str(source_id))
    )
    assert (
        client.get(
            url + "/banner/download",
            headers=other_auth,
            params={"objectId": str(source_id)},
        ).status_code
        == 404
    )
    assert (
        client.get(
            url + "/banner/download",
            headers=other_auth,
            params={"objectId": str(poster_id), "poster": "true"},
        )
        .json()["url"]
        .endswith(str(poster_id))
    )

    bad = client.patch(
        "/api/v1/profiles/me",
        headers=tokens.mutation(harness.user_id, version=2),
        json={**payload, "banner_source_key": str(uuid4())},
    )
    assert bad.status_code == 404
    assert client.get(url, headers=other_auth).json()["banner"] == banner

    hidden = client.patch(
        "/api/v1/profiles/me",
        headers=tokens.mutation(harness.user_id, version=2),
        json={"banner_visibility": "NOBODY"},
    )
    assert hidden.status_code == 200
    assert client.get(url + "/banner/download", headers=other_auth).status_code == 404
    assert client.get(url + "/banner/download", headers=owner_auth).status_code == 200
