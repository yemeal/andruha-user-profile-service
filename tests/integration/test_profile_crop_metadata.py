from uuid import UUID, uuid4

import pytest
from tests.integration.http_support import client as client
from tests.integration.http_support import tokens as tokens
from tests.unit.application.support import HandlerHarness, MemoryObjects

from app.application.ports.object_storage import ProfileObjectNotFoundError
from app.domain.value_objects.media_crop import MediaCrop

pytestmark = pytest.mark.integration


class CropObjects(MemoryObjects):
    def __init__(self):
        super().__init__()
        self.banners: dict[tuple[UUID, UUID, UUID, UUID], MediaCrop] = {}

    async def require_profile_banner(self, owner_id, source_id, object_id, poster_id):
        key = (owner_id, source_id, object_id, poster_id)
        if key not in self.banners:
            raise ProfileObjectNotFoundError()
        return self.banners[key]


@pytest.fixture
def harness():
    harness = HandlerHarness()
    harness.objects = CropObjects()
    return harness


def test_avatar_crop_is_restored_for_owner_and_removed_with_photo(
    client, harness, tokens
):
    harness.seed_profile()
    harness.seed_settings()
    source_id, object_id = uuid4(), uuid4()
    for key in (source_id, object_id):
        harness.objects.ready[key] = (harness.user_id, "avatar")
    crop = {"x": 0.1, "y": 0.2, "width": 0.6, "height": 0.6}
    owner_auth = tokens.authorization(harness.user_id)
    other_auth = tokens.authorization(harness.other_user_id)
    base = "/api/v1/profiles/me"
    saved = client.put(
        base + "/avatar",
        headers=tokens.mutation(harness.user_id),
        json={
            "objectId": str(object_id),
            "sourceObjectId": str(source_id),
            "crop": crop,
        },
    )
    assert saved.status_code == 200
    assert saved.json()["avatar_crop"] == crop
    assert client.get(base, headers=owner_auth).json()["avatar_crop"] == crop
    assert (
        "avatar_crop"
        not in client.get(
            f"/api/v1/profiles/{harness.user_id}", headers=other_auth
        ).json()
    )

    removed = client.delete(
        base + "/avatar", headers=tokens.mutation(harness.user_id, version=2)
    )
    assert removed.status_code == 200
    assert removed.json().get("avatar_crop") is None
    assert client.get(base, headers=owner_auth).json().get("avatar_crop") is None


def test_banner_crop_comes_from_confirmed_pair_and_is_private(client, harness, tokens):
    harness.seed_profile()
    harness.seed_settings()
    source_id, object_id, poster_id = uuid4(), uuid4(), uuid4()
    crop = {"x": 0.1, "y": 0.2, "width": 0.6, "height": 0.6}
    harness.objects.banners[(harness.user_id, source_id, object_id, poster_id)] = (
        MediaCrop.model_validate(crop)
    )
    base = "/api/v1/profiles/me"
    owner_auth = tokens.authorization(harness.user_id)
    other_auth = tokens.authorization(harness.other_user_id)
    payload = {
        "banner": {
            "kind": "file",
            "object_id": str(object_id),
            "poster_id": str(poster_id),
        },
        "banner_source_key": str(source_id),
    }
    saved = client.patch(base, headers=tokens.mutation(harness.user_id), json=payload)
    assert saved.status_code == 200
    assert saved.json()["banner_crop"] == crop
    assert client.get(base, headers=owner_auth).json()["banner_crop"] == crop
    assert (
        "banner_crop"
        not in client.get(
            f"/api/v1/profiles/{harness.user_id}", headers=other_auth
        ).json()
    )

    forged = client.patch(
        base,
        headers=tokens.mutation(harness.user_id, version=2),
        json={
            **payload,
            "banner_crop": {"x": 0.2, "y": 0.2, "width": 0.5, "height": 0.5},
        },
    )
    assert forged.status_code == 422
    assert client.get(base, headers=owner_auth).json()["banner_crop"] == crop

    changed = client.patch(
        base,
        headers=tokens.mutation(harness.user_id, version=2),
        json={"banner": {"kind": "color", "color": "#ffffff"}},
    )
    assert changed.status_code == 200
    assert changed.json().get("banner_crop") is None
