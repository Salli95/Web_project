"""Safe local filesystem helpers for lesson video clips (VID-03, VID-04, SEC-14)."""

import logging
from pathlib import Path

from config import settings

logger = logging.getLogger("course_catalog.video")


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
