import base64

from creator_assistant.local_video.media_input import (
    build_video_data_url,
    detect_video_mime,
    estimate_base64_size,
    validate_video_file,
)


def test_estimate_base64_size_rounds_up_to_four_byte_blocks() -> None:
    assert estimate_base64_size(0) == 0
    assert estimate_base64_size(1) == 4
    assert estimate_base64_size(2) == 4
    assert estimate_base64_size(3) == 4
    assert estimate_base64_size(4) == 8


def test_detect_video_mime_from_supported_extensions() -> None:
    assert detect_video_mime("clip.mp4") == "video/mp4"
    assert detect_video_mime("clip.mov") == "video/quicktime"
    assert detect_video_mime("clip.avi") == "video/x-msvideo"
    assert detect_video_mime("clip.wmv") == "video/x-ms-wmv"


def test_validate_video_file_accepts_supported_file_under_base64_limit() -> None:
    validation = validate_video_file("sample.mp4", file_size_bytes=1024, supplied_content_type="video/mp4")
    assert validation.ok is True
    assert validation.extension == ".mp4"
    assert validation.mime_type == "video/mp4"
    assert validation.base64_size_bytes == estimate_base64_size(1024)
    assert validation.error_message is None


def test_validate_video_file_rejects_unsupported_extension() -> None:
    validation = validate_video_file("sample.gif", file_size_bytes=1024)
    assert validation.ok is False
    assert "不支持的视频格式" in validation.error_message


def test_validate_video_file_rejects_over_base64_limit() -> None:
    validation = validate_video_file("sample.mp4", file_size_bytes=40, max_base64_bytes=32)
    assert validation.ok is False
    assert "Base64 后预计超过限制" in validation.error_message


def test_build_video_data_url_uses_mime_prefix_and_base64_payload() -> None:
    raw = b"abc123"
    data_url = build_video_data_url(raw, "video/mp4")
    assert data_url == "data:video/mp4;base64," + base64.b64encode(raw).decode("ascii")
