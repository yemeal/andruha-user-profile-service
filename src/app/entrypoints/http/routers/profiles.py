"""Profile read endpoints backed by the existing application queries."""

from typing import Annotated
from uuid import UUID

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Query, Response

from app.application.commands.profiles.update.command import UpdateProfileCommand
from app.application.commands.profiles.update_avatar.command import UpdateAvatarCommand
from app.application.dispatching.bus import CommandBusProtocol
from app.application.dto.profiles import ProfileDTO, PublicProfileDTO
from app.application.ports.object_storage import ProfileMediaDownload
from app.application.queries.profiles.get_avatar_download.handler import (
    GetAvatarDownloadHandler,
    GetAvatarSourceHandler,
)
from app.application.queries.profiles.get_avatar_download.query import (
    GetAvatarDownloadQuery,
)
from app.application.queries.profiles.get_batch.handler import GetBatchProfilesHandler
from app.application.queries.profiles.get_batch.query import GetBatchProfilesQuery
from app.application.queries.profiles.get_my.handler import GetMyProfileHandler
from app.application.queries.profiles.get_my.query import GetMyProfileQuery
from app.application.queries.profiles.get_public.handler import GetPublicProfileHandler
from app.application.queries.profiles.get_public.query import GetPublicProfileQuery
from app.application.queries.profiles.search_by_username.handler import (
    SearchByUsernameHandler,
)
from app.application.queries.profiles.search_by_username.query import (
    SearchByUsernameQuery,
)
from app.application.queries.profiles.share_link.handler import (
    GetShareLinkHandler,
    ResolveShareLinkHandler,
    ShareLink,
    ShareLinkTarget,
)
from app.application.queries.profiles.share_link.query import (
    GetShareLinkQuery,
    ResolveShareLinkQuery,
)
from app.entrypoints.http.dependencies import (
    CurrentUserId,
    ExpectedVersion,
    HTTPCommandContext,
    OptionalViewerId,
)
from app.entrypoints.http.responses import set_private_version
from app.entrypoints.http.schemas import (
    AvatarRequest,
    BatchProfilesRequest,
    ProfilePatchRequest,
)

router = APIRouter(
    prefix="/api/v1/profiles", tags=["profiles"], route_class=DishkaRoute
)


@router.get("/me")
async def get_my_profile(
    user_id: CurrentUserId,
    handler: FromDishka[GetMyProfileHandler],
    response: Response,
) -> ProfileDTO:
    profile = await handler(GetMyProfileQuery(user_id=user_id))
    set_private_version(response, profile.version)
    return profile


@router.patch("/me")
async def patch_my_profile(
    user_id: CurrentUserId,
    version: ExpectedVersion,
    context: HTTPCommandContext,
    body: ProfilePatchRequest,
    commands: FromDishka[CommandBusProtocol],
    response: Response,
) -> ProfileDTO:
    profile = await commands.dispatch(
        UpdateProfileCommand(
            user_id=user_id,
            expected_version=version,
            display_name=body.display_name,
            username=body.username,
            bio=(body.bio or "") if "bio" in body.model_fields_set else None,
            birthday=body.birthday,
            change_birthday="birthday" in body.model_fields_set,
            birthday_visibility=body.birthday_visibility,
            banner=body.banner,
            banner_source_key=str(body.banner_source_key)
            if body.banner_source_key
            else None,
            banner_crop=body.banner_crop,
            change_banner="banner" in body.model_fields_set,
            banner_visibility=body.banner_visibility,
        ),
        context,
    )
    set_private_version(response, profile.version)
    return profile


@router.put("/me/avatar")
async def put_my_avatar(
    user_id: CurrentUserId,
    version: ExpectedVersion,
    context: HTTPCommandContext,
    body: AvatarRequest,
    commands: FromDishka[CommandBusProtocol],
    response: Response,
) -> ProfileDTO:
    profile = await commands.dispatch(
        UpdateAvatarCommand(
            user_id=user_id,
            expected_version=version,
            avatar_key=str(body.object_id),
            source_key=str(body.source_id) if body.source_id else None,
            crop=body.crop,
        ),
        context,
    )
    set_private_version(response, profile.version)
    return profile


@router.delete("/me/avatar")
async def delete_my_avatar(
    user_id: CurrentUserId,
    version: ExpectedVersion,
    context: HTTPCommandContext,
    commands: FromDishka[CommandBusProtocol],
    response: Response,
) -> ProfileDTO:
    profile = await commands.dispatch(
        UpdateAvatarCommand(user_id=user_id, expected_version=version, avatar_key=None),
        context,
    )
    set_private_version(response, profile.version)
    return profile


@router.get("")
async def search_profiles(
    username: Annotated[str, Query(min_length=3, max_length=32)],
    viewer_id: OptionalViewerId,
    handler: FromDishka[SearchByUsernameHandler],
    response: Response,
) -> PublicProfileDTO:
    profile = await handler(
        SearchByUsernameQuery(username=username, viewer_id=viewer_id)
    )
    response.headers["Cache-Control"] = "no-store"
    return profile


@router.post("/batch")
async def get_batch_profiles(
    body: BatchProfilesRequest,
    viewer_id: OptionalViewerId,
    handler: FromDishka[GetBatchProfilesHandler],
    response: Response,
) -> list[PublicProfileDTO]:
    profiles = await handler(
        GetBatchProfilesQuery(user_ids=body.user_ids, viewer_id=viewer_id)
    )
    response.headers["Cache-Control"] = "no-store"
    return profiles


@router.get("/me/share-link")
async def get_share_link(
    user_id: CurrentUserId, handler: FromDishka[GetShareLinkHandler], response: Response
) -> ShareLink:
    link = await handler(GetShareLinkQuery(user_id=user_id))
    response.headers["Cache-Control"] = "no-store"
    return link


@router.get("/resolve-share-link")
async def resolve_share_link(
    user_id: CurrentUserId,
    username: Annotated[str, Query(min_length=3, max_length=32)],
    v: Annotated[str, Query(min_length=64, max_length=64)],
    handler: FromDishka[ResolveShareLinkHandler],
    response: Response,
) -> ShareLinkTarget:
    target = await handler(ResolveShareLinkQuery(username=username, v=v))
    response.headers["Cache-Control"] = "no-store"
    return target


@router.get("/{user_id}")
async def get_public_profile(
    user_id: UUID,
    viewer_id: OptionalViewerId,
    handler: FromDishka[GetPublicProfileHandler],
    response: Response,
) -> PublicProfileDTO:
    profile = await handler(GetPublicProfileQuery(user_id=user_id, viewer_id=viewer_id))
    response.headers["Cache-Control"] = "no-store"
    return profile


@router.get("/{user_id}/avatar/download")
async def get_avatar_download(
    user_id: UUID,
    viewer_id: CurrentUserId,
    handler: FromDishka[GetAvatarDownloadHandler],
    response: Response,
    object_id: Annotated[UUID | None, Query(alias="objectId")] = None,
) -> ProfileMediaDownload:
    ticket = await handler(
        GetAvatarDownloadQuery(
            user_id=user_id, viewer_id=viewer_id, object_id=object_id
        )
    )
    response.headers["Cache-Control"] = "no-store"
    return ticket


@router.get("/me/avatar/source/download")
async def get_avatar_source(
    user_id: CurrentUserId,
    handler: FromDishka[GetAvatarSourceHandler],
    response: Response,
) -> ProfileMediaDownload:
    ticket = await handler(user_id)
    response.headers["Cache-Control"] = "no-store"
    return ticket


@router.get("/{user_id}/banner/download")
async def get_banner_download(
    user_id: UUID,
    viewer_id: CurrentUserId,
    handler: FromDishka[GetAvatarDownloadHandler],
    response: Response,
    object_id: Annotated[UUID | None, Query(alias="objectId")] = None,
    poster: bool = False,
) -> ProfileMediaDownload:
    ticket = await handler(
        GetAvatarDownloadQuery(
            user_id=user_id,
            viewer_id=viewer_id,
            object_id=object_id,
            media="banner",
            poster=poster,
        )
    )
    response.headers["Cache-Control"] = "no-store"
    return ticket


@router.get("/me/banner/source/download")
async def get_banner_source(
    user_id: CurrentUserId,
    handler: FromDishka[GetAvatarSourceHandler],
    response: Response,
) -> ProfileMediaDownload:
    ticket = await handler(user_id, media="banner")
    response.headers["Cache-Control"] = "no-store"
    return ticket
