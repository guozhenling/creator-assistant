"""Tests for content decision run persistence (Task 6).

Verifies create_content_decision_run + save_content_decision_outputs persist
the run header and all child rows (opportunities / calendar / briefs).
"""

from creator_assistant.content_decision.planner import build_content_decision
from creator_assistant.content_decision.schemas import BenchmarkEvidenceItem, NewAccountBrief
from creator_assistant.cover_semantics.schemas import PillarCoverRecommendation, TopicCoverProductionPlan
from creator_assistant.db.models import (
    ContentCalendarItem,
    ContentDecisionRun,
    TopicExecutionBrief,
    TopicOpportunity,
)
from creator_assistant.db.repositories import (
    create_content_decision_run,
    list_content_decision_runs,
    save_content_decision_outputs,
)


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


def test_save_content_decision_outputs_persists_run_opportunity_calendar_and_brief(db_session):
    brief = _brief()
    result = build_content_decision(
        brief,
        [
            BenchmarkEvidenceItem("douyin", "c1", "v1", "AI工具让周报快10倍", 100, 20, 10, 8, 1000, ["AI工具"], {}),
        ],
    )

    run = create_content_decision_run(db_session, brief=brief, report_path="/tmp/report.md")
    save_content_decision_outputs(db_session, run_id=run.run_id, result=result)

    assert run.run_id
    assert run.account_name == "AI效率观察"
    assert run.vertical == "AI工具"
    assert run.platforms == ["douyin"]
    assert run.report_path == "/tmp/report.md"

    opps = db_session.query(TopicOpportunity).filter_by(run_id=run.run_id).all()
    cal = db_session.query(ContentCalendarItem).filter_by(run_id=run.run_id).all()
    briefs = db_session.query(TopicExecutionBrief).filter_by(run_id=run.run_id).all()

    assert len(opps) == len(result.opportunities)
    assert len(cal) == 30
    assert len(briefs) == len(result.execution_briefs)
    # child data carries the full serialized draft
    assert opps[0].data["topic_name"] == result.opportunities[0].topic_name
    assert opps[0].score == result.opportunities[0].score
    assert cal[0].data["day"] == 1
    assert cal[-1].data["day"] == 30


def test_save_content_decision_outputs_persists_cover_outputs_on_run(db_session):
    brief = _brief()
    result = build_content_decision(brief, [])
    object.__setattr__(
        result,
        "cover_recommendations",
        [
            PillarCoverRecommendation(
                pillar="AI工具",
                recommended_templates=[{"template_name": "结果对比封面"}],
            )
        ],
    )
    object.__setattr__(
        result,
        "cover_production_plans",
        [
            TopicCoverProductionPlan(
                topic_id="topic-ai",
                suggested_title="AI周报自动化",
                selected_cover_template="结果对比封面",
                cover_copy={"headline": "AI周报"},
                image_generation_prompt="Original image prompt for AI效率观察.",
                layout={"canvas": "9:16"},
                negative_prompt=(
                    "Do not copy the face, voice, watermark, logo, exact room, exact outfit or clothing, "
                    "exact cover text, or exact composition; create original assets."
                ),
                adaptation_notes=["学习结构，不复制表达。"],
            )
        ],
    )

    run = create_content_decision_run(db_session, brief=brief)
    save_content_decision_outputs(db_session, run_id=run.run_id, result=result)

    outputs = run.brief["_outputs"]
    assert outputs["cover_recommendations"][0]["pillar"] == "AI工具"
    assert outputs["cover_production_plans"][0]["selected_cover_template"] == "结果对比封面"


def test_list_content_decision_runs_orders_newest_first(db_session):
    brief = _brief()
    run1 = create_content_decision_run(db_session, brief=brief)
    run2 = create_content_decision_run(db_session, brief=brief)

    runs = list_content_decision_runs(db_session)
    assert runs[0].id == run2.id
    assert runs[1].id == run1.id


def test_save_outputs_with_empty_result_persists_only_run(db_session):
    brief = _brief()
    result = build_content_decision(brief, [])  # no evidence → no children

    run = create_content_decision_run(db_session, brief=brief)
    save_content_decision_outputs(db_session, run_id=run.run_id, result=result)

    assert db_session.query(TopicOpportunity).filter_by(run_id=run.run_id).count() == 0
    assert db_session.query(ContentCalendarItem).filter_by(run_id=run.run_id).count() == 0
    assert db_session.query(TopicExecutionBrief).filter_by(run_id=run.run_id).count() == 0
    assert db_session.query(ContentDecisionRun).count() == 1
