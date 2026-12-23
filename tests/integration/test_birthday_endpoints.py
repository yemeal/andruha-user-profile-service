import pytest
from tests.integration.http_support import client as client
from tests.integration.http_support import harness as harness
from tests.integration.http_support import tokens as tokens

pytestmark = pytest.mark.integration


def test_first_birthday_hides_year_and_removal_resets_permission(
    client, harness, tokens
):
    harness.seed_profile(username="birthday_user")
    harness.seed_settings()
    own = "/api/v1/profiles/me"
    public = f"/api/v1/profiles/{harness.user_id}"
    other = tokens.authorization(harness.other_user_id)
    birthday = {"day": 29, "month": 2, "year": 2000}

    first = client.patch(
        own, headers=tokens.mutation(harness.user_id), json={"birthday": birthday}
    )
    assert first.status_code == 200 and first.json()["birthday"] == birthday
    assert client.get(public, headers=other).json()["birthday"] == {
        "day": 29,
        "month": 2,
    }

    full = client.patch(
        own,
        headers=tokens.mutation(harness.user_id, version=2),
        json={"birthday_visibility": "ALL"},
    )
    assert full.status_code == 200
    assert client.get(public, headers=other).json()["birthday"] == birthday

    removed = client.patch(
        own,
        headers=tokens.mutation(harness.user_id, version=3),
        json={"birthday": None},
    )
    assert removed.status_code == 200 and removed.json()["birthday"] is None
    added = client.patch(
        own,
        headers=tokens.mutation(harness.user_id, version=4),
        json={"birthday": birthday},
    )
    assert added.status_code == 200
    assert client.get(public, headers=other).json()["birthday"] == {
        "day": 29,
        "month": 2,
    }
