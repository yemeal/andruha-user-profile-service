from uuid import UUID

from pydantic import Field

from app.application.queries.base import BaseQuery


class GetShareLinkQuery(BaseQuery):
    user_id: UUID


class ResolveShareLinkQuery(BaseQuery):
    username: str = Field(min_length=3, max_length=32)
    v: str = Field(min_length=64, max_length=64)
