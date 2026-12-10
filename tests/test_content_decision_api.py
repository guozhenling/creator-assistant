"""Tests for the content-decision query API (P0.2 — G2).

The pipeline persists a run via ``run_content_decision``; these tests assert the
new read endpoints surface that structured data: list, detail, and the report
markdown sub-route.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from creator_assistant.api.main import app
from creator_assistant.config import Settings
from creator_assistant.content_decision.schemas import NewAccountBrief
from creator_assistant.cover_semantics.schemas import CoverTemplate, VerticalCoverParadigm
from creator_assistant.db.repositories import (
    create_creator_paradigm,
    create_metric_snapshot,
    upsert_content_item,
    upsert_creator,
)
from creator_assistant.db.session import session_scope
from creator_assistant.jobs.content_decision import run_content_decision
from creator_assistant.normalization import NormalizedContentItem, NormalizedCreator


def _seed_db(db_path: Path, monkeypatch) -> Settings:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{db_path}")
    monkeypatch.setenv("REPORT_DIR", str(db_path.parent / "reports"))
    settings = Settings()
    with session_scope(settings.database_url) as session:
        upsert_creator(session, NormalizedCreator("douyin", "c1", "账号1", "https://x", None))
        upsert_content_item(
            session,
            NormalizedContentItem(
                platform="douyin",
                content_id="v1",
                creator_id="c1",
                title="AI工具让周报快10倍",
                video_details={"topic_tags": ["AI工具"]},
            ),
        )
        create_metric_snapshot(
            session,
            entity_type="content",
            entity_id="v1",
            snapshot_time=datetime(2026, 7, 2, tzinfo=UTC),
            like_count=100,
            comment_count=20,
            share_count=10,
            favorite_count=8,
            view_count=1000,
        )
    return settings


def _brief() -> NewAccountBrief:
    return NewAccountBrief(
        account_name="AI效率观察",
        vertical="AI工具",
        target_audience="知识工作者",
        platforms=["douyin"],
        benchmark_creator_ids=["c1"],
        content_goal="30天验证AI工具选题",
        persona="实用、理性",
        production_capacity="每天1条",
    )


def _cover_vertical() -> VerticalCoverParadigm:
    return VerticalCoverParadigm(
        vertical="AI工具",
        platforms=["douyin"],
        template_library=[
            CoverTemplate(
                template_id="tpl-result-compare",
                template_name="结果对比封面",
                template_formula="人物半身 + 前后结果对比 + 一句收益型大字",
                best_for_topics=["AI工具"],
                production_recipe={
                    "image_prompt_template": "Original creator in a clean office.",
                    "copywriting_templates": ["不用熬夜，也能交周报"],
                    "layout_guidance": "9:16, headline right 55%",
                    "negative_prompt": (
                        "Do not copy the face, voice, watermark, logo, exact room, exact outfit or clothing, "
                        "exact cover text, or exact composition; create original assets."
                    ),
                    "adaptation_notes": ["Adapt the structure to the new account."],
                },
                performance_hint={"sample_size": 1, "note": "弱关联，不做因果判断"},
            )
        ],
    )


def test_content_decisions_list_and_detail(monkeypatch, tmp_path: Path) -> None:
    settings = _seed_db(tmp_path / "cd.db", monkeypatch)
    with session_scope(settings.database_url) as session:
        create_creator_paradigm(
            session,
            creator_id="vertical:ai工具",
            platform="douyin",
            paradigm_type="cover_vertical",
            paradigm_data=_cover_vertical().model_dump(mode="json"),
            generated_at=datetime(2026, 7, 3, tzinfo=UTC),
        )
        summary = run_content_decision(session, brief=_brief())
    run_id = summary["run_id"]

    client = TestClient(app)

    # List returns the run.
    list_resp = client.get("/content-decisions")
    assert list_resp.status_code == 200
    runs = list_resp.json()["runs"]
    assert any(r["run_id"] == run_id for r in runs)

    # Detail returns the full structured outputs.
    detail_resp = client.get(f"/content-decisions/{run_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["run_id"] == run_id
    assert detail["opportunities"]
    assert detail["calendar"]
    assert detail["execution_briefs"]
    assert detail["cover_recommendations"]
    assert detail["cover_production_plans"]
    assert detail["cover_production_plans"][0]["selected_cover_template"] == "结果对比封面"
    assert detail["report_name"]  # derived from report_path basename

    # Unknown run → 404.
    assert client.get("/content-decisions/does-not-exist").status_code == 404


def test_content_decision_report_subroute_returns_markdown(monkeypatch, tmp_path: Path) -> None:
    settings = _seed_db(tmp_path / "cd_report.db", monkeypatch)
    with session_scope(settings.database_url) as session:
        summary = run_content_decision(session, brief=_brief())
    run_id = summary["run_id"]

    client = TestClient(app)
    resp = client.get(f"/content-decisions/{run_id}/report")
    assert resp.status_code == 200
    body = resp.json()
    assert "新账号内容决策报告" in body["body"]
    assert body["name"].startswith("新账号内容决策")
