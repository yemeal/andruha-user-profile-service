from uuid import UUID

from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.ports.persistence.readers.share_link import ShareLinkSnapshot
from app.domain.value_objects.privacy import PrivacyScope
from app.domain.value_objects.status import UserProfileStatus
from app.domain.value_objects.username import Username
from app.infrastructure.database.errors import database_errors
from app.infrastructure.database.models.profiles import ProfileORM
from app.infrastructure.database.models.settings import SettingsORM


class PostgresShareLinkReader:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: UUID) -> ShareLinkSnapshot | None:
        return await self._read(ProfileORM.user_id == user_id)

    async def get_by_username(self, username: Username) -> ShareLinkSnapshot | None:
        return await self._read(ProfileORM.username == username)

    async def _read(self, predicate: ColumnElement[bool]) -> ShareLinkSnapshot | None:
        # Один SELECT использует единый снимок даже в READ COMMITTED.
        statement = (
            select(
                ProfileORM.user_id,
                ProfileORM.username,
                ProfileORM.username_revision,
                SettingsORM.search_revision,
                ProfileORM.status,
                SettingsORM.privacy["who_can_find_by_username"].astext,
            )
            .select_from(ProfileORM)
            .join(SettingsORM, SettingsORM.user_id == ProfileORM.user_id)
            .where(predicate)
        )
        with database_errors():
            row = (await self._session.execute(statement)).one_or_none()
        if row is None:
            return None
        user_id, username, username_revision, search_revision, status, scope = row
        return ShareLinkSnapshot(
            user_id=user_id,
            username=username,
            username_revision=username_revision,
            search_revision=search_revision,
            status=UserProfileStatus(status),
            search_scope=PrivacyScope(scope),
        )
