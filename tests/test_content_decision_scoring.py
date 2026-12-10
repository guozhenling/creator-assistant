"""Tests for deterministic topic opportunity scoring (Task 3).

Scoring weights: benchmark_performance 0.25, trend_momentum 0.20,
new_account_fit 0.20, production_feasibility 0.15, differentiation 0.10,
repeatability 0.10, plus a risk_penalty for commerce/excluded topics.
"""

from creator_assistant.content_decision.schemas import BenchmarkEvidenceItem, NewAccountBrief
from creator_assistant.content_decision.scoring import score_topic_opportunity


def _brief() -> NewAccountBrief:
    return NewAccountBrief(
        account_name="AI效率观察",
        vertical="AI工具",
        target_audience="知识工作者",
        platforms=["douyin"],
        benchmark_creator_ids=["c1"],
        content_goal="验证新账号选题",
        persona="实用、理性",
        production_capacity="每天1条",
        excluded_topics=["带货"],
    )


def test_score_rewards_engagement_fit_and_repeatability():
    evidence = [
        BenchmarkEvidenceItem("douyin", "c1", "v1", "AI工具让周报快10倍", 100, 20, 10, 8, 1000, ["AI工具"], {}),
        BenchmarkEvidenceItem("douyin", "c1", "v2", "普通人怎么用AI工具做副业", 80, 5, 4, 2, 800, ["AI工具"], {}),
    ]

    score = score_topic_opportunity("AI工具", evidence, _brief())

    assert score["total"] > 70
    assert score["benchmark_performance"] > 0
    assert score["new_account_fit"] == 100
    # 1 creator × 35 + 2 items × 15 = 65 → repeatability rewards both breadth and volume
    assert score["repeatability"] == 65


def test_score_penalizes_excluded_commerce_topics():
    evidence = [
        BenchmarkEvidenceItem("douyin", "c1", "v1", "AI带货工具", 100, 20, 10, 8, 1000, ["带货"], {}),
    ]

    score = score_topic_opportunity("AI带货", evidence, _brief())

    assert score["risk_penalty"] < 0
    assert score["total"] < 60


def test_score_handles_empty_evidence():
    score = score_topic_opportunity("任意选题", [], _brief())
    assert score["benchmark_performance"] == 0
    assert score["trend_momentum"] == 0
    assert score["repeatability"] == 0
    assert 0 <= score["total"] <= 100


def test_score_clamps_within_zero_to_hundred():
    # Very high engagement shouldn't push any sub-score above 100 or total above 100.
    evidence = [
        BenchmarkEvidenceItem("douyin", "c1", "v1", "爆款", 1_000_000, 50_000, 20_000, 10_000, 1, ["爆款"], {}),
    ]
    score = score_topic_opportunity("爆款", evidence, _brief())
    for key in (
        "benchmark_performance",
        "trend_momentum",
        "new_account_fit",
        "production_feasibility",
        "differentiation",
        "repeatability",
        "total",
    ):
        assert 0 <= score[key] <= 100


def test_score_damps_single_evidence_performance():
    """A lone viral post is weak evidence of repeatability — benchmark_performance
    must be damped below full marks for n=1, even if engagement is maxed."""
    single = [
        BenchmarkEvidenceItem("douyin", "c1", "v1", "爆款", 1_000_000, 50_000, 20_000, 10_000, 1, ["爆款"], {}),
    ]
    many = [
        BenchmarkEvidenceItem("douyin", "c1", f"v{i}", "爆款", 1_000_000, 50_000, 20_000, 10_000, 1, ["爆款"], {})
        for i in range(5)
    ]
    single_score = score_topic_opportunity("爆款", single, _brief())
    many_score = score_topic_opportunity("爆款", many, _brief())

    # n=1 caps performance at 50% of the engagement score; n>=3 reaches full.
    assert single_score["benchmark_performance"] <= 50.0
    assert many_score["benchmark_performance"] >= single_score["benchmark_performance"]
    # trend_momentum: n=1 → 0, n=5 → 80 (1 - 1/5).
    assert single_score["trend_momentum"] == 0
    assert many_score["trend_momentum"] == 80.0
    # Net effect: a multi-evidence topic outscores a lone outlier.
    assert many_score["total"] > single_score["total"]
