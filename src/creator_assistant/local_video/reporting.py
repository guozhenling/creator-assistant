"""Markdown report renderer for local video analysis.

Renders a ``LocalVideoAnalysisOutput`` into a Markdown report. Sections that
failed to parse are emitted as empty JSON blocks so the report is still a
complete document even on a markdown-fallback run.
"""

from __future__ import annotations

import json

from creator_assistant.local_video.schemas import LocalVideoAnalysisOutput, LocalVideoAnalysisRequest


def _pretty(value: dict) -> str:
    return json.dumps(value or {}, ensure_ascii=False, indent=2)


def render_local_video_report(request: LocalVideoAnalysisRequest, output: LocalVideoAnalysisOutput) -> str:
    """Render the analysis output as a Markdown report."""
    return f"""# 本地视频多模态分析报告

- 标题：{request.title or request.run_id}
- 来源平台：{request.source_platform or "unknown"}
- 分析模式：{request.analysis_mode}
- fps：{request.fps}
- media_resolution：{request.media_resolution}
- 状态：{output.analysis_status}
- 解析状态：{output.parse_status}

## 总览

```json
{_pretty(output.summary)}
```

## 3 秒钩子

```json
{_pretty(output.hook)}
```

## 分镜时间轴

```json
{_pretty(output.storyboard)}
```

## 画面与封面风格

```json
{_pretty(output.visual_style)}
```

## BGM 与节奏

```json
{_pretty(output.audio_style)}
```

## 留存设计

```json
{_pretty(output.retention)}
```

## 可复用模板

```json
{_pretty(output.creative_patterns)}
```

## 视频生成资产 Prompt

```json
{_pretty(output.generation_assets)}
```

> 提示：以上 Prompt 用于结构改编，不用于照搬原视频。禁止复制具体真人脸、声音、水印、logo、房间、服装或完整镜头序列。
"""
