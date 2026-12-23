"""QR issuance and resolution use a consistent PostgreSQL snapshot."""

import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import event
from tests.integration.test_internal_provisioning import BODY, HEADERS
from tests.integration.test_profile_http_postgres import live_app as live_app
from tests.integration.test_profile_http_postgres import live_client as live_client
from tests.integration.test_profile_http_postgres import (
    profile_hot_store as profile_hot_store,
)
from tests.integration.test_profile_http_postgres import (
    profile_sessions as profile_sessions,
)
from tests.integration.test_profile_http_postgres import tokens as tokens

pytestmark = pytest.mark.integration


async def test_resolve_share_link_reads_username_and_privacy_as_one_snapshot(
    live_client, profile_sessions, tokens
):
    owner = uuid4()
    viewer = uuid4()
    assert (
        await live_client.put(
            f"/internal/v1/profiles/{owner}", headers=HEADERS, json=BODY
        )
    ).status_code == 204
    assert (
        await live_client.patch(
            "/api/v1/profiles/me",
            headers=tokens.mutation(owner),
            json={"username": "snapshot_user"},
        )
    ).status_code == 200
    issued = await live_client.get(
        "/api/v1/profiles/me/share-link", headers=tokens.authorization(owner)
    )
    assert issued.status_code == 200

    queries = []

    def observe_statement(_connection, _cursor, statement, *_args):
        if statement.lstrip().upper().startswith("SELECT"):
            queries.append(statement)

    engine = profile_sessions.kw["bind"].sync_engine
    event.listen(engine, "before_cursor_execute", observe_statement)
    try:
        result = await live_client.get(
            "/api/v1/profiles/resolve-share-link",
            params=issued.json(),
            headers=tokens.authorization(viewer),
        )
    finally:
        event.remove(engine, "before_cursor_execute", observe_statement)

    assert result.status_code == 200
    assert result.json() == {"userId": str(owner)}
    # READ COMMITTED takes a fresh snapshot for each SQL statement.
    assert len(queries) == 1
    assert "profiles" in queries[0] and "user_settings" in queries[0]


async def test_old_share_link_never_resolves_to_new_owner_during_username_transfer(
    live_client, tokens
):
    owner, recipient, viewer = uuid4(), uuid4(), uuid4()
    for user_id in (owner, recipient):
        assert (
            await live_client.put(
                f"/internal/v1/profiles/{user_id}", headers=HEADERS, json=BODY
            )
        ).status_code == 204

    async def rename(user_id, version, name):
        response = await live_client.patch(
            "/api/v1/profiles/me",
            headers=tokens.mutation(user_id, version=version),
            json={"username": name},
        )
        assert response.status_code == 200
        return response.json()["version"]

    async def issue(user_id):
        response = await live_client.get(
            "/api/v1/profiles/me/share-link", headers=tokens.authorization(user_id)
        )
        assert response.status_code == 200
        return response.json()

    async def resolve(code):
        return await live_client.get(
            "/api/v1/profiles/resolve-share-link",
            params=code,
            headers=tokens.authorization(viewer),
        )

    owner_version = await rename(owner, 1, "shared_name")
    recipient_version = await rename(recipient, 1, "other_name")
    old_code = await issue(owner)

    owner_version, *during_rename = await asyncio.gather(
        rename(owner, owner_version, "moved_name"),
        *(resolve(old_code) for _ in range(5)),
    )
    for response in during_rename:
        assert response.status_code in {200, 404}
        if response.status_code == 200:
            assert response.json() == {"userId": str(owner)}
    assert (await resolve(old_code)).status_code == 404

    recipient_version, *during_transfer = await asyncio.gather(
        rename(recipient, recipient_version, "shared_name"),
        *(resolve(old_code) for _ in range(5)),
    )
    assert all(response.status_code == 404 for response in during_transfer)
    recipient_code = await issue(recipient)
    assert (await resolve(recipient_code)).json() == {"userId": str(recipient)}
    assert (await resolve(old_code)).status_code == 404

    await rename(recipient, recipient_version, "other_name")
    await rename(owner, owner_version, "shared_name")
    returned_code = await issue(owner)
    assert returned_code != old_code
    assert (await resolve(old_code)).status_code == 404
    assert (await resolve(recipient_code)).status_code == 404
    assert (await resolve(returned_code)).json() == {"userId": str(owner)}


async def test_privacy_revokes_share_link_permanently_and_appearance_preserves_it(
    live_client, tokens
):
    owner, viewer = uuid4(), uuid4()
    assert (
        await live_client.put(
            f"/internal/v1/profiles/{owner}", headers=HEADERS, json=BODY
        )
    ).status_code == 204
    assert (
        await live_client.patch(
            "/api/v1/profiles/me",
            headers=tokens.mutation(owner),
            json={"username": "privacy_name"},
        )
    ).status_code == 200

    async def issue():
        return await live_client.get(
            "/api/v1/profiles/me/share-link", headers=tokens.authorization(owner)
        )

    async def resolve(code):
        return await live_client.get(
            "/api/v1/profiles/resolve-share-link",
            params=code,
            headers=tokens.authorization(viewer),
        )

    async def settings(version, body):
        response = await live_client.patch(
            "/api/v1/settings/me",
            headers=tokens.mutation(owner, version=version),
            json=body,
        )
        assert response.status_code == 200
        return response.json()["version"]

    first = await issue()
    assert first.status_code == 200
    code = first.json()
    version = await settings(
        1, {"qr_background": {"kind": "color", "color": "#0066ff"}}
    )
    assert (await issue()).json() == code

    version, *during_hide = await asyncio.gather(
        settings(version, {"privacy": {"who_can_find_by_username": "NOBODY"}}),
        *(resolve(code) for _ in range(5)),
    )
    for response in during_hide:
        assert response.status_code in {200, 404}
        if response.status_code == 200:
            assert response.json() == {"userId": str(owner)}
    assert (await resolve(code)).status_code == 404
    assert (await issue()).status_code == 404

    await settings(version, {"privacy": {"who_can_find_by_username": "ALL"}})
    restored = await issue()
    assert restored.status_code == 200
    assert restored.json() != code
    assert (await resolve(code)).status_code == 404
    assert (await resolve(restored.json())).json() == {"userId": str(owner)}
