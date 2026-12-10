from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from creator_assistant.api.ui.formatters import report_type_label, safe_filename_part

REPORT_PREFIXES = {
    "daily": "每日对标报告",
    "import": "导入报告",
    "content_decision": "新账号内容决策",
    "local_video": "本地视频拆解",
    "cover_paradigm": "封面范式分析",
}


@dataclass(frozen=True)
class ReportDescriptor:
    name: str
    path: str
    title: str
    report_type: str
    report_type_label: str
    source_name: str | None
    generated_at: float
    size_bytes: int

    def to_dict(self) -> dict:
        return asdict(self)


def build_report_filename(
    report_type: str,
    *,
    source_name: str | None = None,
    platform_or_vertical: str | None = None,
    account_count: int | None = None,
    content_count: int | None = None,
    now: datetime | None = None,
) -> str:
    current = now or datetime.now(UTC)
    prefix = REPORT_PREFIXES.get(report_type, report_type_label(report_type))
    parts = [safe_filename_part(prefix)]
    if report_type == "import":
        if platform_or_vertical:
            parts.append(safe_filename_part(platform_or_vertical))
        if source_name:
            parts.append(safe_filename_part(source_name))
        if account_count is not None:
            parts.append(safe_filename_part(f"{account_count}账号"))
        if content_count is not None:
            parts.append(safe_filename_part(f"{content_count}内容"))
    else:
        if source_name:
            parts.append(safe_filename_part(source_name))
        if platform_or_vertical:
            parts.append(safe_filename_part(platform_or_vertical))
    parts.append(current.strftime("%Y-%m-%d"))
    parts.append(current.strftime("%H%M"))
    return "_".join(parts) + ".md"


def _infer_report_type(name: str) -> str:
    if name.startswith("每日对标报告") or name.startswith("daily"):
        return "daily"
    if name.startswith("导入报告") or name.startswith("import"):
        return "import"
    if name.startswith("新账号内容决策") or "content-decision" in name:
        return "content_decision"
    if name.startswith("本地视频拆解") or "local-video" in name or name.startswith("local-video-analysis"):
        return "local_video"
    if name.startswith("封面范式分析") or "cover-paradigm" in name:
        return "cover_paradigm"
    return "legacy"


def _infer_title(name: str, report_type: str) -> tuple[str, str | None]:
    stem = Path(name).stem
    parts = stem.split("_")
    base = REPORT_PREFIXES.get(report_type, report_type_label(report_type))
    if report_type == "import" and len(parts) >= 5 and parts[0] == base:
        source = " / ".join(parts[1:5])
        return f"{base}：{source}", parts[2]
    if len(parts) >= 2 and parts[0] == base:
        return f"{base}：{parts[1]}", parts[1]
    return report_type_label(report_type), None


def describe_report(path: Path) -> ReportDescriptor:
    stat = path.stat()
    report_type = _infer_report_type(path.name)
    title, source_name = _infer_title(path.name, report_type)
    return ReportDescriptor(
        name=path.name,
        path=str(path),
        title=title,
        report_type=report_type,
        report_type_label=report_type_label(report_type),
        source_name=source_name,
        generated_at=stat.st_mtime,
        size_bytes=stat.st_size,
    )


def list_report_descriptors(report_dir: Path, limit: int = 20) -> list[ReportDescriptor]:
    return list_report_descriptors_page(report_dir, limit=limit, offset=0)


def count_reports(report_dir: Path) -> int:
    if not report_dir.exists():
        return 0
    return sum(1 for path in report_dir.glob("*.md") if path.is_file())


def list_report_descriptors_page(report_dir: Path, *, limit: int = 20, offset: int = 0) -> list[ReportDescriptor]:
    if not report_dir.exists():
        return []
    safe_limit = max(1, min(int(limit), 100))
    safe_offset = max(0, int(offset))
    reports = sorted(
        (path for path in report_dir.glob("*.md") if path.is_file()),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )[safe_offset : safe_offset + safe_limit]
    return [describe_report(path) for path in reports]


def delete_report(report_dir: Path, report_name: str) -> Path:
    if not report_name.endswith(".md"):
        raise ValueError("只能删除 Markdown 报告。")
    root = report_dir.resolve()
    report_path = (report_dir / report_name).resolve()
    if report_path.parent != root:
        raise ValueError("无效的报告路径。")
    if not report_path.exists():
        raise FileNotFoundError(report_name)
    report_path.unlink()
    return report_path
