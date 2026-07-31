import hashlib
import io
import os
import shutil
from datetime import UTC, datetime
from logging import getLogger
from pathlib import Path

from PIL import Image, ImageOps
from pydantic import BaseModel

logger = getLogger(__name__)

ICON_SUFFIX = "_icon"
ARCHIVED_DIRECTORY = "archived"
MEDIA_TYPES = {".png": "image/png", ".webp": "image/webp"}
SHARD_LENGTH = 2
SHARDS = tuple(f"{index:0{SHARD_LENGTH}x}" for index in range(16**SHARD_LENGTH))


class UnreadableImage(Exception):
    pass


class ImageExists(Exception):
    pass


def shard(object_id: str) -> str:
    return hashlib.sha256(object_id.encode()).hexdigest()[:SHARD_LENGTH]


def object_ids_of(filename: str) -> tuple[str, ...]:
    """The object ids a filename can belong to. `x_icon.webp` is the icon of
    `x`, unless an object is literally named `x_icon`."""
    stem = Path(filename).stem
    if stem.endswith(ICON_SUFFIX):
        return (stem[: -len(ICON_SUFFIX)], stem)
    return (stem,)


class ObjectPage(BaseModel):
    object_ids: list[str]
    next_cursor: str | None


class ImageRepo:
    """Files of an object live in a shard directory named after the first
    `SHARD_LENGTH` hex characters of sha256(<id>), so a group holding hundreds
    of thousands of objects never fills a single directory:

        <directory>/<group>/<shard>/<id>.png            original, full resolution
        <directory>/<group>/<shard>/<id>.webp           main variation
        <directory>/<group>/<shard>/<id>_icon.webp      icon variation
        <directory>/<group>/<shard>/archived/...        replaced files

    The shard is derived from the id alone, so public URLs stay
    `<group>/<filename>` and callers never see it.
    """

    def __init__(self, directory_path: str, main_size: int, icon_size: int) -> None:
        self._directory = Path(directory_path)
        self._main_size = (main_size, main_size)
        self._icon_size = (icon_size, icon_size)

    def group_directory(self, group: str) -> Path:
        return self._directory / group

    def object_directory(self, group: str, object_id: str) -> Path:
        return self.group_directory(group) / shard(object_id)

    def original_path(self, group: str, object_id: str) -> Path:
        return self.object_directory(group, object_id) / f"{object_id}.png"

    def main_path(self, group: str, object_id: str) -> Path:
        return self.object_directory(group, object_id) / f"{object_id}.webp"

    def icon_path(self, group: str, object_id: str) -> Path:
        return (
            self.object_directory(group, object_id) / f"{object_id}{ICON_SUFFIX}.webp"
        )

    def exists(self, group: str, object_id: str) -> bool:
        return all(
            path.exists()
            for path in (
                self.original_path(group, object_id),
                self.main_path(group, object_id),
                self.icon_path(group, object_id),
            )
        )

    def file_path(self, group: str, filename: str) -> Path | None:
        if Path(group).name != group or Path(filename).name != filename:
            return None
        root = self._directory.resolve()
        for object_id in object_ids_of(filename):
            directory = (root / group / shard(object_id)).resolve()
            if not directory.is_relative_to(root):
                return None
            candidate = directory / filename
            if candidate.is_file():
                return candidate
        return None

    def groups(self) -> list[str]:
        try:
            entries = list(os.scandir(self._directory))
        except OSError:
            return []
        return sorted(entry.name for entry in entries if entry.is_dir())

    def archived_timestamps(self, group: str, object_id: str) -> list[int]:
        """Timestamps of the versions an object had before being replaced,
        newest first. Every archived version keeps its original, so the `.png`
        files name the versions."""
        if Path(group).name != group or Path(object_id).name != object_id:
            return []

        directory = self.object_directory(group, object_id) / ARCHIVED_DIRECTORY
        try:
            entries = list(os.scandir(directory))
        except OSError:
            return []

        prefix, suffix = f"{object_id}_", ".png"
        timestamps = []
        for entry in entries:
            if not entry.name.startswith(prefix) or not entry.name.endswith(suffix):
                continue
            stamp = entry.name[len(prefix) : -len(suffix)]
            if stamp.isdigit():
                timestamps.append(int(stamp))
        return sorted(timestamps, reverse=True)

    def archived_path(self, group: str, object_id: str, filename: str) -> Path | None:
        if (
            Path(group).name != group
            or Path(object_id).name != object_id
            or Path(filename).name != filename
        ):
            return None

        directory = self.object_directory(group, object_id) / ARCHIVED_DIRECTORY
        candidate = directory / filename
        return candidate if candidate.is_file() else None

    def page(self, group: str, limit: int, cursor: str | None = None) -> ObjectPage:
        """Object ids in `(shard, id)` order, which is stable but arbitrary. The
        cursor is the last id of the previous page: its shard is where the next
        page resumes, so a page reads a couple of shard directories instead of
        the whole group."""
        if Path(group).name != group or limit < 1:
            return ObjectPage(object_ids=[], next_cursor=None)

        start = SHARDS.index(shard(cursor)) if cursor is not None else 0
        object_ids: list[str] = []
        for index in range(start, len(SHARDS)):
            after = cursor if index == start else None
            for object_id in self._shard_object_ids(group, SHARDS[index]):
                if after is not None and object_id <= after:
                    continue
                object_ids.append(object_id)
                if len(object_ids) > limit:
                    return ObjectPage(
                        object_ids=object_ids[:limit], next_cursor=object_ids[limit - 1]
                    )
        return ObjectPage(object_ids=object_ids, next_cursor=None)

    def _shard_object_ids(self, group: str, shard_name: str) -> list[str]:
        try:
            entries = list(os.scandir(self.group_directory(group) / shard_name))
        except OSError:
            return []
        return sorted(
            entry.name[: -len(".png")]
            for entry in entries
            if entry.name.endswith(".png") and entry.is_file()
        )

    def _to_webp(self, image_bytes: bytes, size: tuple[int, int]) -> bytes:
        with Image.open(io.BytesIO(image_bytes)) as img:
            fitted = ImageOps.fit(img, size, Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            fitted.save(buf, format="WEBP")
            return buf.getvalue()

    def _to_png(self, image_bytes: bytes) -> bytes:
        with Image.open(io.BytesIO(image_bytes)) as img:
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return buf.getvalue()

    def _archive(self, path: Path, archived_dir: Path, timestamp: int) -> None:
        if path.exists():
            stem, suffix = path.stem, path.suffix
            archive_path = archived_dir / f"{stem}_{timestamp}{suffix}"
            shutil.move(path, archive_path)
            logger.debug(f"Archived {path.name} to {archive_path}")

    def _variations(self, image_bytes: bytes) -> tuple[bytes, bytes, bytes]:
        try:
            return (
                self._to_png(image_bytes),
                self._to_webp(image_bytes, self._main_size),
                self._to_webp(image_bytes, self._icon_size),
            )
        except (OSError, ValueError) as error:
            raise UnreadableImage(str(error)) from error

    def save(
        self,
        group: str,
        object_id: str,
        image_bytes: bytes,
        replace: bool = False,
    ) -> None:
        """Every variation is encoded before anything is archived, so an
        unreadable image leaves the stored files untouched. Unless `replace` is
        set, an object that already has files raises `ImageExists`."""
        original_path = self.original_path(group, object_id)
        main_path = self.main_path(group, object_id)
        icon_path = self.icon_path(group, object_id)
        occupied = original_path.exists() or main_path.exists() or icon_path.exists()
        if occupied and not replace:
            raise ImageExists(f"{group}/{object_id}")

        original, main, icon = self._variations(image_bytes)

        object_directory = self.object_directory(group, object_id)
        object_directory.mkdir(parents=True, exist_ok=True)

        if occupied:
            archived_dir = object_directory / ARCHIVED_DIRECTORY
            archived_dir.mkdir(exist_ok=True)
            timestamp = int(datetime.now(UTC).timestamp())
            self._archive(original_path, archived_dir, timestamp)
            self._archive(main_path, archived_dir, timestamp)
            self._archive(icon_path, archived_dir, timestamp)

        original_path.write_bytes(original)
        main_path.write_bytes(main)
        icon_path.write_bytes(icon)
        logger.info(f"Saved image {group}/{object_id}")
