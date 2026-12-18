"""Внутренний пакетный API активности для WebSocket Gateway."""

from datetime import datetime
from uuid import UUID

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.application.presence import PRESENCE_BATCH_SIZE, ProfilePresence
from app.entrypoints.http.dependencies import require_presence_service

router = APIRouter(
    prefix="/internal/v1/presence",
    tags=["internal"],
    route_class=DishkaRoute,
    dependencies=[Depends(require_presence_service)],
)
CACHE_CONTROL = {"Cache-Control": "no-store"}


class PresenceLookup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_ids: list[UUID] = Field(min_length=1, max_length=PRESENCE_BATCH_SIZE)


class LastSeen(BaseModel):
    user_id: UUID
    last_seen_at: datetime | None


class ObservedPresence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: UUID
    last_seen_at: AwareDatetime


class PresenceBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[ObservedPresence] = Field(min_length=1, max_length=PRESENCE_BATCH_SIZE)


@router.post("")
async def read_presence(
    body: PresenceLookup, response: Response, presence: FromDishka[ProfilePresence]
) -> list[LastSeen]:
    response.headers.update(CACHE_CONTROL)
    items = await presence.read(body.user_ids)
    return [
        LastSeen(user_id=user_id, last_seen_at=seen) for user_id, seen in items.items()
    ]


@router.put("", status_code=204)
async def record_presence(
    body: PresenceBatch, presence: FromDishka[ProfilePresence]
) -> Response:
    await presence.record((item.user_id, item.last_seen_at) for item in body.items)
    return Response(status_code=204, headers=CACHE_CONTROL)
