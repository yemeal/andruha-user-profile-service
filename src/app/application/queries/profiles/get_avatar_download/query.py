from typing import Literal
from uuid import UUID

from app.application.queries.base import BaseQuery


class GetAvatarDownloadQuery(BaseQuery):
    user_id: UUID
    viewer_id: UUID
    object_id: UUID | None = None
    media: Literal["avatar", "banner"] = "avatar"
    poster: bool = False
