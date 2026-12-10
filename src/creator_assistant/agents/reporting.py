from dataclasses import dataclass
from datetime import UTC, datetime
from statistics import median

from creator_assistant.api.ui.formatters import platform_label


@dataclass(frozen=True)
class ImportReportArtifact:
    body: str
    display_title: str
    filename_source: str
    platform_label: str
    account_count: int
    content_count: int
    signal_count: int
    warning_count: int


def build_daily_report(
    breakout_items: list[dict],
    rising_topics: list[dict],
    growth_creators: list[dict],
) -> str:
    return "\n".join(
        [
            "# Daily Intelligence Report",
            "## Breakout Content",
            *[f"- {item['title']}" for item in breakout_items],
            "## Rising Topics",
            *[f"- {topic['topic_name']}" for topic in rising_topics],
            "## Growth Creators",
            *[f"- {creator['nickname']}" for creator in growth_creators],
        ]
    )


def build_preview_report(
    normalized_creators: list[dict],
    normalized_content_items: list[dict],
    warnings: list[str],
) -> str:
    return "\n".join(
        [
            "# Fixture Preview Report",
            "## Creators",
            *[
                f"- {creator['platform']}: {creator['nickname']} ({creator['creator_id']})"
                for creator in normalized_creators
            ],
            "## Content Items",
            *[f"- {item['platform']}: {item['title']} ({item['content_id']})" for item in normalized_content_items],
            "## Warnings",
            *(warnings or ["- none"]),
        ]
    )


def build_import_insight_report(
    summary: dict,
    *,
    source_name: str | None = None,
    generated_at: datetime | None = None,
) -> ImportReportArtifact:
    creators = list(summary.get("normalized_creators") or [])
    items = list(summary.get("normalized_content_items") or [])
    signals = list(summary.get("signals") or [])
    warnings = list(summary.get("warnings") or [])
    persisted = dict(summary.get("persisted") or {})
    current_time = generated_at or datetime.now(UTC)
    platforms = sorted({str(c.get("platform") or "") for c in creators} | {str(i.get("platform") or "") for i in items})
    platforms = [p for p in platforms if p]
    platform_text = _platform_text(platforms)
    filename_source = _filename_source(creators, source_name)
    display_title = f"导入报告：{platform_text} / {filename_source} / {len(items)} 条内容"

    lines = [
        "# 对标数据导入洞察报告",
        "",
        f"生成时间：{current_time.astimezone().strftime('%Y-%m-%d %H:%M')}",
        f"数据来源：{platform_text} / {source_name or filename_source}",
        f"覆盖账号：{len(creators)} 个",
        f"覆盖内容：{len(items)} 条",
        "",
        "## 导入摘要",
        "",
        (
            f"本次导入 {len(platforms) or 0} 个平台、{len(creators)} 个账号、"
            f"{len(items)} 条内容，生成 {len(signals)} 条初步信号。"
        ),
        ("数据已进入账号库和内容库，可用于后续新账号内容决策、封面范式分析和视频资产包生成。"),
        "",
        "| 指标 | 数量 |",
        "|---|---:|",
        f"| 入库账号 | {persisted.get('creators', 0)} |",
        f"| 入库内容 | {persisted.get('content_items', 0)} |",
        f"| 指标快照 | {persisted.get('metric_snapshots', 0)} |",
        f"| 初步信号 | {len(signals)} |",
        f"| Warning | {len(warnings)} |",
        "",
        "## 账号清单",
        "",
        *_creator_table(creators, items),
        "",
        "## 内容概览",
        "",
        *_content_overview(items),
        "",
        "## 高表现内容 Top 10",
        "",
        *_top_content_table(items, creators),
        "",
        "## 初步信号摘要",
        "",
        *_signal_summary(signals),
        "",
        "## 初步运营判断",
        "",
        *_operational_judgement(creators, items, signals),
        "",
        "## 数据质量与 Warnings",
        "",
        *_warnings_section(warnings, items),
    ]
    return ImportReportArtifact(
        body="\n".join(lines).rstrip() + "\n",
        display_title=display_title,
        filename_source=filename_source,
        platform_label=platform_text,
        account_count=len(creators),
        content_count=len(items),
        signal_count=len(signals),
        warning_count=len(warnings),
    )


def _platform_text(platforms: list[str]) -> str:
    if not platforms:
        return "未知平台"
    if len(platforms) == 1:
        return platform_label(platforms[0])
    return "多平台"


def _filename_source(creators: list[dict], source_name: str | None) -> str:
    if len(creators) == 1 and creators[0].get("nickname"):
        return str(creators[0]["nickname"])
    if source_name:
        return source_name
    if len(creators) > 1:
        return "多账号"
    return "外部JSON"


def _creator_table(creators: list[dict], items: list[dict]) -> list[str]:
    if not creators:
        return ["暂无账号数据。"]
    content_counts: dict[tuple[str, str], int] = {}
    for item in items:
        key = (str(item.get("platform") or ""), str(item.get("creator_id") or ""))
        content_counts[key] = content_counts.get(key, 0) + 1
    lines = ["| 账号 | 平台 | 内容数 | 粉丝数 | 数据完整度 |", "|---|---|---:|---:|---|"]
    for creator in creators:
        key = (str(creator.get("platform") or ""), str(creator.get("creator_id") or ""))
        creator_items = [
            item for item in items if (str(item.get("platform") or ""), str(item.get("creator_id") or "")) == key
        ]
        lines.append(
            "| {name} | {platform} | {content_count} | {followers} | {quality} |".format(
                name=creator.get("nickname") or "(未命名)",
                platform=platform_label(str(creator.get("platform") or "")),
                content_count=content_counts.get(key, 0),
                followers=creator.get("follower_count") if creator.get("follower_count") is not None else "未知",
                quality="、".join(_quality_tags(creator_items)) or "数据不足",
            )
        )
    return lines


def _content_overview(items: list[dict]) -> list[str]:
    if not items:
        return ["暂无内容数据，无法生成运营判断。"]
    likes = [int(item["like_count"]) for item in items if item.get("like_count") is not None]
    with_title = sum(1 for item in items if str(item.get("title") or "").strip())
    with_cover = sum(1 for item in items if (item.get("video_details") or {}).get("cover_url"))
    with_video = sum(1 for item in items if (item.get("video_details") or {}).get("video_url"))
    with_metrics = sum(1 for item in items if _best_metric(item) is not None)
    lines = [
        f"- 内容总数：{len(items)}",
        f"- 有标题内容：{with_title}",
        f"- 有封面链接内容：{with_cover}",
        f"- 有视频链接内容：{with_video}",
        f"- 有互动指标内容：{with_metrics}",
    ]
    if likes:
        lines.extend(
            [
                f"- 最高点赞：{max(likes)}",
                f"- 平均点赞：{round(sum(likes) / len(likes), 1)}",
                f"- 中位点赞：{median(likes)}",
            ]
        )
    else:
        lines.append("- 当前 JSON 缺少点赞数据，无法计算高互动内容排序。")
    if not any(item.get("create_time") for item in items):
        lines.append("- 当前 JSON 缺少发布时间，无法计算发布节奏。")
    return lines


def _top_content_table(items: list[dict], creators: list[dict]) -> list[str]:
    ranked = sorted(
        [item for item in items if _best_metric(item) is not None],
        key=lambda item: int(_best_metric(item) or 0),
        reverse=True,
    )[:10]
    if not ranked:
        return ["当前内容缺少互动指标，无法生成高表现内容排序。"]
    creator_names = {
        (str(c.get("platform") or ""), str(c.get("creator_id") or "")): c.get("nickname") or "(未命名)"
        for c in creators
    }
    lines = [
        "| 内容 | 账号 | 点赞 | 评论 | 收藏 | 分享 | 播放 | 初步可学习点 |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for item in ranked:
        key = (str(item.get("platform") or ""), str(item.get("creator_id") or ""))
        lines.append(
            "| {title} | {creator} | {like} | {comment} | {favorite} | {share} | {view} | {lesson} |".format(
                title=item.get("title") or "(无标题)",
                creator=creator_names.get(key, item.get("creator_id") or "未知账号"),
                like=item.get("like_count") if item.get("like_count") is not None else "-",
                comment=item.get("comment_count") if item.get("comment_count") is not None else "-",
                favorite=item.get("favorite_count") if item.get("favorite_count") is not None else "-",
                share=item.get("share_count") if item.get("share_count") is not None else "-",
                view=item.get("view_count") if item.get("view_count") is not None else "-",
                lesson=_lesson_for_item(item),
            )
        )
    return lines


def _signal_summary(signals: list[dict]) -> list[str]:
    if not signals:
        return ["暂未生成初步信号。建议补充互动指标后重新导入。"]
    grouped: dict[str, int] = {}
    for signal in signals:
        key = str(signal.get("signal_type") or "unknown")
        grouped[key] = grouped.get(key, 0) + 1
    labels = {
        "breakout_content": "爆发内容信号",
        "creator_momentum": "创作者增长信号",
        "topic_trend": "主题趋势信号",
        "benchmark_gap": "对标差距信号",
    }
    lines = [f"- {labels.get(signal_type, signal_type)}：{count} 条" for signal_type, count in sorted(grouped.items())]
    lines.append("这些信号适合作为后续多模态拆解和新账号内容决策的样本入口。")
    return lines


def _operational_judgement(creators: list[dict], items: list[dict], signals: list[dict]) -> list[str]:
    lines = []
    if len(creators) >= 2 and len(items) >= 20:
        lines.append("当前数据量已具备进入新账号内容决策的基础，可以生成定位、选题池和 30 天测试计划。")
    elif creators and items:
        lines.append("当前数据可以支撑初步对标样本筛选，但还不足以单独生成稳定的新账号 30 天运营计划。")
    else:
        lines.append("当前数据不足，建议先补充账号和内容后再做运营判断。")
    if signals:
        lines.append("建议优先拆解高互动内容，提取标题开头、封面结构、视频节奏和评论触发点。")
    if any((item.get("video_details") or {}).get("cover_url") for item in items):
        lines.append("建议下一步执行多模态封面范式分析，沉淀可用于图片生成的封面 prompt 范式。")
    else:
        lines.append("建议补充封面链接或本地视频文件，否则封面范式和视频资产包能力会受限。")
    lines.append("建议下一步：进入“新账号决策”或“封面范式分析”，把导入数据转成可执行选题和生产资产。")
    return [f"- {line}" for line in lines]


def _warnings_section(warnings: list[str], items: list[dict]) -> list[str]:
    lines = []
    if warnings:
        lines.extend(f"- {warning}" for warning in warnings)
    else:
        lines.append("- 未发现解析 warning。")
    if items and not any((item.get("video_details") or {}).get("cover_url") for item in items):
        lines.append("- 数据质量提示：当前内容缺少封面链接，无法直接支撑封面范式分析。")
    if items and not any(item.get("create_time") for item in items):
        lines.append("- 数据质量提示：当前内容缺少发布时间，无法判断发布节奏。")
    return lines


def _quality_tags(items: list[dict]) -> list[str]:
    tags = []
    if any(str(item.get("title") or "").strip() for item in items):
        tags.append("有标题")
    if any(_best_metric(item) is not None for item in items):
        tags.append("有指标")
    if any((item.get("video_details") or {}).get("cover_url") for item in items):
        tags.append("有封面")
    if any((item.get("video_details") or {}).get("video_url") for item in items):
        tags.append("有视频")
    return tags


def _best_metric(item: dict) -> int | None:
    for key in ("like_count", "favorite_count", "comment_count", "share_count", "view_count"):
        value = item.get(key)
        if value is not None:
            return int(value)
    return None


def _lesson_for_item(item: dict) -> str:
    details = item.get("video_details") or {}
    if details.get("cover_url") and details.get("video_url"):
        return "适合做封面和视频结构拆解"
    if details.get("cover_url"):
        return "适合进入封面范式分析"
    return "适合提炼标题和选题方向"
