import pytest
from tests.integration.http_support import client as client
from tests.integration.http_support import harness as harness
from tests.integration.http_support import tokens as tokens

pytestmark = pytest.mark.integration


def test_share_link_stays_revoked_after_search_reenabled(client, harness, tokens):
    harness.seed_profile(username="qr_user")
    harness.seed_settings()
    owner = tokens.authorization(harness.user_id)
    other = tokens.authorization(harness.other_user_id)
    own_link = "/api/v1/profiles/me/share-link"
    resolve = "/api/v1/profiles/resolve-share-link"

    first = client.get(own_link, headers=owner)
    assert first.status_code == 200
    code = first.json()
    assert client.get(resolve, params=code, headers=other).json() == {
        "userId": str(harness.user_id)
    }

    settings = "/api/v1/settings/me"
    hidden = client.patch(
        settings,
        headers=tokens.mutation(harness.user_id),
        json={"privacy": {"who_can_find_by_username": "NOBODY"}},
    )
    assert hidden.status_code == 200
    assert client.get(resolve, params=code, headers=other).status_code == 404
    assert client.get(own_link, headers=owner).status_code == 404
    shown = client.patch(
        settings,
        headers=tokens.mutation(harness.user_id, version=2),
        json={"privacy": {"who_can_find_by_username": "ALL"}},
    )
    assert shown.status_code == 200
    second = client.get(own_link, headers=owner)
    assert second.status_code == 200 and second.json() != code
    assert client.get(resolve, params=code, headers=other).status_code == 404
    assert client.get(resolve, params=second.json(), headers=other).json() == {
        "userId": str(harness.user_id)
    }
