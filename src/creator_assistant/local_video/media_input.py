"""Local video media input: validation, size estimation, MIME, Base64 data URL.

Supported uploaded formats: MP4, MOV, AVI, WMV. Base64 encoded input limit:
50 MB. The data URL is the MiMo Base64 video input path (URL input is not the
MVP path even though MiMo supports public URLs up to 300 MB).
"""

from __future__ import annotations

import base64
from pathlib import Path

from creator_assistant.local_video.schemas import VideoFileValidation

SUPPORTED_VIDEO_MIME_BY_EXTENSION = {
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".avi": "video/x-msvideo",
    ".wmv": "video/x-ms-wmv",
}

SUPPORTED_SUPPLIED_MIME = set(SUPPORTED_VIDEO_MIME_BY_EXTENSION.values())
DEFAULT_MAX_BASE64_BYTES = 50 * 1024 * 1024


def estimate_base64_size(file_size_bytes: int) -> int:
    """Return the encoded byte length without allocating the encoded string.

    Base64 encodes 3 bytes into 4 characters, rounding up to a full 4-byte
    block. 0 bytes -> 0 encoded chars.
    """
    if file_size_bytes <= 0:
        return 0
    return ((file_size_bytes + 2) // 3) * 4


def detect_video_mime(filename: str, supplied_content_type: str | None = None) -> str:
    """Resolve a video MIME type from the supplied header or the file extension."""
    extension = Path(filename).suffix.lower()
    if supplied_content_type in SUPPORTED_SUPPLIED_MIME:
        return supplied_content_type
    return SUPPORTED_VIDEO_MIME_BY_EXTENSION.get(extension, "application/octet-stream")


def validate_video_file(
    filename: str,
    file_size_bytes: int,
    supplied_content_type: str | None = None,
    max_base64_bytes: int = DEFAULT_MAX_BASE64_BYTES,
) -> VideoFileValidation:
    """Validate an uploaded local video before Base64 encoding / model call."""
    extension = Path(filename).suffix.lower()
    mime_type = detect_video_mime(filename, supplied_content_type)
    base64_size_bytes = estimate_base64_size(file_size_bytes)
    if extension not in SUPPORTED_VIDEO_MIME_BY_EXTENSION:
        return VideoFileValidation(
            ok=False,
            filename=filename,
            extension=extension,
            mime_type=mime_type,
            file_size_bytes=file_size_bytes,
            base64_size_bytes=base64_size_bytes,
            error_message="不支持的视频格式，请上传 MP4、MOV、AVI 或 WMV。",
        )
    if base64_size_bytes > max_base64_bytes:
        return VideoFileValidation(
            ok=False,
            filename=filename,
            extension=extension,
            mime_type=mime_type,
            file_size_bytes=file_size_bytes,
            base64_size_bytes=base64_size_bytes,
            error_message="视频 Base64 后预计超过限制，请先压缩或裁剪后再上传。",
        )
    return VideoFileValidation(
        ok=True,
        filename=filename,
        extension=extension,
        mime_type=mime_type,
        file_size_bytes=file_size_bytes,
        base64_size_bytes=base64_size_bytes,
    )


def build_video_data_url(raw: bytes, mime_type: str) -> str:
    """Encode raw video bytes as a ``data:<mime>;base64,...`` URL for MiMo."""
    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"
