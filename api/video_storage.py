"""Safe local filesystem helpers for lesson video clips (VID-03, VID-04, SEC-14)."""

import logging
import os
import re
import tempfile
import uuid
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

from config import settings
from service_error import ServiceError

logger = logging.getLogger("course_catalog.video")

CHUNK_SIZE = 1024 * 1024  # 1 MiB
WEBM_MAGIC = b"\x1a\x45\xdf\xa3"
RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")


def get_video_dir() -> Path:
    return Path(settings.video_dir).resolve()


def resolve_video_path(video_key: str) -> Path | None:
    """Resolve a stored video_key strictly inside VIDEO_DIR; never trust traversal."""
    if not video_key or "/" in video_key or "\\" in video_key or ".." in video_key:
        return None
    root = get_video_dir()
    candidate = (root / video_key).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate


def delete_video_file(video_key: str | None) -> None:
    """Remove a clip from disk if present; log failures without crashing DB operations."""
    if not video_key:
        return
    path = resolve_video_path(video_key)
    if path is None:
        logger.warning("Refused to delete invalid video key")
        return
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        logger.warning("Failed to delete video file: %s", type(exc).__name__)


def detect_video_type(header: bytes) -> str | None:
    """Inspect magic bytes instead of trusting Content-Type or filename (SEC-14)."""
    if len(header) >= 8 and header[4:8] == b"ftyp":
        return "mp4"
    if len(header) >= 4 and header[:4] == WEBM_MAGIC:
        return "webm"
    return None


def media_type_for(video_type: str) -> str:
    return "video/mp4" if video_type == "mp4" else "video/webm"


async def save_video_stream(
    stream: AsyncIterator[bytes],
    max_bytes: int | None = None,
) -> tuple[str, str, int]:
    """Stream raw bytes into a temp file, validate magic bytes and size, then promote atomically.

    Returns (video_key, video_type, video_size). Always removes partial/temp files on error.
    """
    limit = settings.max_video_bytes if max_bytes is None else max_bytes
    video_dir = get_video_dir()
    video_dir.mkdir(parents=True, exist_ok=True)

    temp_fd, temp_name = tempfile.mkstemp(prefix=".upload-", dir=video_dir)
    temp_path = Path(temp_name)
    total_bytes = 0
    header = bytearray()
    detected: str | None = None

    try:
        with os.fdopen(temp_fd, "wb") as handle:
            async for chunk in stream:
                if not chunk:
                    continue
                total_bytes += len(chunk)
                if total_bytes > limit:
                    raise ServiceError(
                        "VIDEO_TOO_LARGE",
                        f"Video file exceeds the {settings.max_video_mb} MiB limit",
                    )
                if detected is None:
                    need = 12 - len(header)
                    header.extend(chunk[:need])
                    if len(header) >= 8:
                        detected = detect_video_type(bytes(header))
                        if detected is None:
                            raise ServiceError(
                                "UNSUPPORTED_VIDEO_TYPE",
                                "Only MP4 and WebM video files are supported",
                            )
                handle.write(chunk)

        if detected is None:
            detected = detect_video_type(bytes(header))
        if detected is None or total_bytes == 0:
            raise ServiceError(
                "UNSUPPORTED_VIDEO_TYPE",
                "Only MP4 and WebM video files are supported",
            )

        video_key = f"{uuid.uuid4().hex}.{detected}"
        final_path = video_dir / video_key
        os.replace(temp_path, final_path)
        return video_key, detected, total_bytes
    except BaseException:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def parse_range_header(range_header: str, file_size: int) -> tuple[int, int] | None:
    """Parse a single HTTP byte Range header (bytes=a-b, a-, -n) or return None if invalid."""
    if file_size <= 0:
        return None
    match = RANGE_RE.match(range_header.strip())
    if not match:
        return None
    start_str, end_str = match.groups()
    if not start_str and not end_str:
        return None

    if start_str and end_str:
        start = int(start_str)
        end = int(end_str)
        if start > end or start >= file_size:
            return None
        end = min(end, file_size - 1)
        return start, end

    if start_str:
        start = int(start_str)
        if start >= file_size:
            return None
        return start, file_size - 1

    # Suffix range: bytes=-n
    suffix_len = int(end_str)
    if suffix_len <= 0:
        return None
    start = max(0, file_size - suffix_len)
    return start, file_size - 1


def iter_file_range(path: Path, start: int, end: int) -> Iterator[bytes]:
    """Yield bytes [start, end] inclusive in fixed-size chunks."""
    remaining = end - start + 1
    with path.open("rb") as handle:
        handle.seek(start)
        while remaining > 0:
            chunk = handle.read(min(CHUNK_SIZE, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk
