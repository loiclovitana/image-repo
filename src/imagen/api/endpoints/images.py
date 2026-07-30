import asyncio
import re
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, StringConstraints
from starlette.responses import Response

from imagen.api.auth.api import BearerTokenCheck
from imagen.api.dependencies import GeneratorDep, ImagesDep
from imagen.api.settings import settings
from imagen.common.repositories.image import (
    ICON_SUFFIX,
    MEDIA_TYPES,
    UnreadableImage,
)
from imagen.generation.prompt import Attributes

DEFAULT_PAGE_LIMIT = 100
MAX_PAGE_LIMIT = 1000
NAME_PATTERN = r"^[A-Za-z0-9._-]{1,128}$"
NAME_EXPRESSION = re.compile(NAME_PATTERN)
FILENAME_EXPRESSION = re.compile(r"^[A-Za-z0-9._-]{1,128}\.(png|webp)$")

Name = Annotated[str, StringConstraints(pattern=NAME_PATTERN)]

router = APIRouter(prefix="/images", tags=["images"])


def is_name(value: str) -> bool:
    return NAME_EXPRESSION.match(value) is not None


class GenerateRequest(BaseModel):
    group: Name
    prompt_template: str
    objects: dict[Name, Attributes]
    replace: bool = False


class GenerateResponse(BaseModel):
    group: str
    mode: str
    accepted: int
    skipped: int


@router.post("/generate", status_code=202)
async def generate_images(
    request: GenerateRequest,
    generator: GeneratorDep,
    _token: BearerTokenCheck,
) -> GenerateResponse:
    result = generator.submit(
        group=request.group,
        prompt_template=request.prompt_template,
        objects=request.objects,
        replace=request.replace,
    )
    return GenerateResponse(
        group=request.group,
        mode=generator.mode,
        accepted=result.accepted,
        skipped=result.skipped,
    )


class GroupsResponse(BaseModel):
    groups: list[str]


@router.get("")
async def list_groups(images: ImagesDep) -> GroupsResponse:
    return GroupsResponse(groups=await asyncio.to_thread(images.groups))


class ImageEntry(BaseModel):
    id: str
    original: str
    main: str
    icon: str


def image_entry(group: str, object_id: str) -> ImageEntry:
    return ImageEntry(
        id=object_id,
        original=f"/images/{group}/{object_id}.png",
        main=f"/images/{group}/{object_id}.webp",
        icon=f"/images/{group}/{object_id}{ICON_SUFFIX}.webp",
    )


@router.post("/{group}/{object_id}", status_code=201)
async def upload_image(
    group: Name,
    object_id: Name,
    images: ImagesDep,
    _token: BearerTokenCheck,
    file: Annotated[UploadFile, File()],
) -> ImageEntry:
    """Store an image provided by the caller, replacing any image the object
    already has. The upload is re-encoded into the same variations generated
    images get."""
    max_bytes = settings.images.max_upload_bytes
    if file.size is not None and file.size > max_bytes:
        raise HTTPException(status_code=413, detail="Image is too large")

    image_bytes = await file.read()
    if len(image_bytes) > max_bytes:
        raise HTTPException(status_code=413, detail="Image is too large")

    try:
        await asyncio.to_thread(images.save, group, object_id, image_bytes)
    except UnreadableImage as error:
        raise HTTPException(
            status_code=400, detail="Image could not be read"
        ) from error

    return image_entry(group, object_id)


class ListResponse(BaseModel):
    group: str
    images: list[ImageEntry]
    next_cursor: str | None


@router.get("/{group}")
async def list_images(
    group: str,
    images: ImagesDep,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_LIMIT)] = DEFAULT_PAGE_LIMIT,
    cursor: Name | None = None,
) -> ListResponse:
    if not is_name(group):
        raise HTTPException(status_code=404, detail="Group not found")

    page = await asyncio.to_thread(images.page, group, limit, cursor)
    return ListResponse(
        group=group,
        images=[image_entry(group, object_id) for object_id in page.object_ids],
        next_cursor=page.next_cursor,
    )


class ArchivedEntry(BaseModel):
    timestamp: int
    original: str
    main: str
    icon: str


class ArchivedResponse(BaseModel):
    group: str
    id: str
    archived: list[ArchivedEntry]


def archived_entry(group: str, object_id: str, timestamp: int) -> ArchivedEntry:
    base = f"/images/{group}/{object_id}/archived"
    return ArchivedEntry(
        timestamp=timestamp,
        original=f"{base}/{object_id}_{timestamp}.png",
        main=f"{base}/{object_id}_{timestamp}.webp",
        icon=f"{base}/{object_id}{ICON_SUFFIX}_{timestamp}.webp",
    )


@router.get("/{group}/{object_id}/archived")
async def list_archived_images(
    group: str, object_id: str, images: ImagesDep
) -> ArchivedResponse:
    if not is_name(group) or not is_name(object_id):
        raise HTTPException(status_code=404, detail="Image not found")

    timestamps = await asyncio.to_thread(images.archived_timestamps, group, object_id)
    return ArchivedResponse(
        group=group,
        id=object_id,
        archived=[
            archived_entry(group, object_id, timestamp) for timestamp in timestamps
        ],
    )


def image_response(path: Path) -> Response:
    return Response(
        content=path.read_bytes(),
        media_type=MEDIA_TYPES[path.suffix],
        headers={"Cache-Control": f"public, max-age={settings.images.cache_max_age}"},
    )


@router.get("/{group}/{object_id}/archived/{filename}")
async def get_archived_image(
    group: str, object_id: str, filename: str, images: ImagesDep
) -> Response:
    if not is_name(group) or not is_name(object_id):
        raise HTTPException(status_code=404, detail="Image not found")
    if FILENAME_EXPRESSION.match(filename) is None:
        raise HTTPException(status_code=404, detail="Image not found")

    path = images.archived_path(group, object_id, filename)
    if path is None:
        raise HTTPException(status_code=404, detail="Image not found")

    return image_response(path)


@router.get("/{group}/{filename}")
async def get_image(group: str, filename: str, images: ImagesDep) -> Response:
    if not is_name(group):
        raise HTTPException(status_code=404, detail="Image not found")
    if FILENAME_EXPRESSION.match(filename) is None:
        raise HTTPException(status_code=404, detail="Image not found")

    path = images.file_path(group, filename)
    if path is None:
        raise HTTPException(status_code=404, detail="Image not found")

    return image_response(path)
