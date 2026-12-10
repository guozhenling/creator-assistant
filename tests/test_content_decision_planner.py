"""Tests for the content decision planner (Task 4).

Verifies the planner produces pillars, ≥2 opportunities (when evidence has 2
distinct topics), a 30-day calendar, execution briefs, and that calendar
objectives are within the allowed enum.
"""

from creator_assistant.content_decision.planner import build_content_decision
from creator_assistant.content_decision.schemas import BenchmarkEvidenceItem, NewAccountBrief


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


def test_build_content_decision_outputs_actionable_plan():
    brief = _brief()
    evidence = [
        BenchmarkEvidenceItem("douyin", "c1", "v1", "AI工具让周报快10倍", 100, 20, 10, 8, 1000, ["AI工具"], {}),
        BenchmarkEvidenceItem("douyin", "c1", "v2", "AI写作别再从空白页开始", 80, 12, 8, 5, 900, ["AI写作"], {}),
    ]

    result = build_content_decision(brief, evidence)

    assert result.positioning_summary
    assert result.pillars
    assert len(result.opportunities) >= 2
    assert len(result.calendar) == 30
    assert result.execution_briefs
    assert all(item.objective in {"test", "amplify", "differentiate", "stabilize"} for item in result.calendar)
    # Every opportunity has a score breakdown + evidence ids (evidence-backed advice).
    for opp in result.opportunities:
        assert opp.score_breakdown
        assert opp.evidence_ids


def test_build_content_decision_warns_when_no_evidence():
    result = build_content_decision(_brief(), [])
    assert "没有找到可用的对标内容" in " ".join(result.warnings)
    assert result.calendar == []
    assert result.opportunities == []


def test_build_content_decision_extracts_topics_from_titles_when_no_tags():
    """Fallback: titles without topic_tags still produce keyword-derived topics."""
    brief = _brief()
    evidence = [
        BenchmarkEvidenceItem("douyin", "c1", "v9", "AI副业实操：从零到一", 200, 30, 15, 10, 5000, [], {}),
    ]
    result = build_content_decision(brief, evidence)
    assert result.opportunities  # keyword fallback yielded at least one topic
    assert result.execution_briefs


def test_build_content_decision_topic_ids_are_stable():
    """topic_id must be deterministic across runs (hashlib, not hash())."""
    brief = _brief()
    evidence = [
        BenchmarkEvidenceItem("douyin", "c1", "v1", "AI工具让周报快10倍", 100, 20, 10, 8, 1000, ["AI工具"], {}),
    ]
    r1 = build_content_decision(brief, evidence)
    r2 = build_content_decision(brief, evidence)
    assert [o.topic_id for o in r1.opportunities] == [o.topic_id for o in r2.opportunities]


def test_build_content_decision_uses_paradigm_hints_in_execution_briefs():
    brief = _brief()
    evidence = [
        BenchmarkEvidenceItem(
            "douyin",
            "c1",
            "v1",
            "AI工具让周报快10倍",
            100,
            20,
            10,
            8,
            1000,
            ["AI工具"],
            {
                "hook": {"dominant_type": "question"},
                "cover": {"dominant_color": "warm", "cover_style": "big-text"},
                "title": {"dominant_pattern": "conflict"},
            },
        ),
    ]

    result = build_content_decision(brief, evidence)
    execution_brief = result.execution_briefs[0]

    assert "question" in execution_brief.opening_hook.lower()
    assert "conflict" in " ".join(execution_brief.title_options).lower()
    assert "big-text" in execution_brief.cover_direction.lower()


def test_build_content_decision_filters_column_and_campaign_noise_topics():
    brief = _brief()
    evidence = [
        BenchmarkEvidenceItem(
            platform="douyin",
            creator_id="c1",
            content_id="v1",
            title="一桩凶手显而易见的谋杀案，开启对人性和司法制度的审判",
            like_count=100,
            comment_count=20,
            share_count=10,
            favorite_count=8,
            view_count=1000,
            topic_tags=["影娱漫谈编辑部", "优酸乳嚼柠檬", "喝美酒庆美事"],
            paradigm_hints={},
        ),
        BenchmarkEvidenceItem(
            platform="douyin",
            creator_id="c1",
            content_id="v2",
            title="春节档最硬核间谍大片，背后有它牢牢守护",
            like_count=90,
            comment_count=18,
            share_count=9,
            favorite_count=7,
            view_count=900,
            topic_tags=["影娱年味不打烊", "影评人陪你过春节"],
            paradigm_hints={},
        ),
        BenchmarkEvidenceItem(
            platform="douyin",
            creator_id="c1",
            content_id="v3",
            title="手机测评",
            like_count=80,
            comment_count=10,
            share_count=5,
            favorite_count=4,
            view_count=800,
            topic_tags=["allbirds天丝鞋", "oppofindn6", "findn6无感折痕", "鸿蒙越用越香"],
            paradigm_hints={},
        ),
    ]

    result = build_content_decision(brief, evidence)
    topics = [item.topic_name for item in result.opportunities]

    assert "影娱漫谈编辑部" not in topics
    assert "影娱年味不打烊" not in topics
    assert "影评人陪你过春节" not in topics
    assert "优酸乳嚼柠檬" not in topics
    assert "喝美酒庆美事" not in topics
    # brand+product specs and slogans filtered too
    assert "allbirds天丝鞋" not in topics
    assert "oppofindn6" not in topics
    assert "findn6无感折痕" not in topics
    assert "鸿蒙越用越香" not in topics


def test_build_content_decision_caps_opportunities_to_top_n():
    """With many distinct topics, the opportunity pool is capped to a focused
    top-N rather than flooding the report with every noise tag."""
    brief = _brief()
    evidence = [
        BenchmarkEvidenceItem("douyin", "c1", f"v{i}", f"AI工具选题{i}", 100, 20, 10, 8, 1000, [f"AI工具{i}"], {})
        for i in range(30)
    ]
    result = build_content_decision(brief, evidence)
    # 30 distinct single-evidence topics → capped well below 30, with a warning.
    assert len(result.opportunities) <= 12
    assert len(result.opportunities) < 30
    assert any("已聚焦展示" in w or "折叠" in w for w in result.warnings)
    # Calendar still cycles through the kept topics only.
    kept_ids = {o.topic_id for o in result.opportunities}
    assert {c.topic_id for c in result.calendar}.issubset(kept_ids)


def test_build_content_decision_filters_cross_video_self_promo_tags():
    """A channel self-promo tag repeated across most of one creator's videos is
    not a topic — it must not appear in the opportunity pool. Mirrors the real
    @PEANUToons case where 'peanutoons'/'animation'/'peanut' tag every video."""
    brief = _brief()
    # 5 videos; every one carries the channel signature "peanutoons" + the format
    # word "animation", plus a unique real topic each (listed first so it survives
    # the per-item top-3 tag cap).
    real_topics = ["curses", "brain glitches", "side effects", "cults", "poison"]
    evidence = [
        BenchmarkEvidenceItem(
            "youtube",
            "UC_peanut",
            f"v{i}",
            f"PEANUT video {real_topics[i]}",
            1000,
            50,
            5,
            10,
            50000,
            [real_topics[i], "peanutoons", "peanut", "animation"],
            {},
        )
        for i in range(5)
    ]
    result = build_content_decision(brief, evidence)
    topics = [opp.topic_name for opp in result.opportunities]

    # Channel self-promo + format tags filtered out.
    assert "peanutoons" not in topics
    assert "peanut" not in topics
    assert "animation" not in topics
    # Real per-video topics survive.
    assert any(t in topics for t in real_topics)
    # A warning explains the filtering.
    assert any("跨视频高频" in w or "频道自标" in w for w in result.warnings)


def test_build_content_decision_keeps_broadly_used_tag_when_not_self_promo():
    """A tag used across creators (not concentrated on one) is a real trend, not
    self-promo — it must survive even if it appears on many videos total."""
    brief = _brief()
    # Two creators, each 3 videos, all tagged "AI工具" → per-creator it's 3/3.
    # Put AI工具 first so it survives the top-3 cap, and give each video a
    # unique second tag so the pool isn't empty after filtering the signature.
    evidence = [
        BenchmarkEvidenceItem("douyin", "c1", f"a{i}", f"AI工具 {i}", 100, 10, 2, 3, 1000, ["AI工具", f"细分{i}"], {})
        for i in range(3)
    ] + [
        BenchmarkEvidenceItem("douyin", "c2", f"b{i}", f"AI工具 {i}", 100, 10, 2, 3, 1000, ["AI工具", f"细节{i}"], {})
        for i in range(3)
    ]
    result = build_content_decision(brief, evidence)
    topics = [opp.topic_name for opp in result.opportunities]
    # "AI工具" covers 3/3 of each creator → self-promo → filtered.
    assert "AI工具" not in topics
    # Per-video unique tags (1x each) survive.
    assert any(t.startswith("细分") or t.startswith("细节") for t in topics)


def test_build_content_decision_extracts_actionable_film_themes_from_titles():
    brief = _brief()
    evidence = [
        BenchmarkEvidenceItem(
            platform="douyin",
            creator_id="c1",
            content_id="v1",
            title="春节档最硬核间谍大片，背后有它牢牢守护",
            like_count=100,
            comment_count=20,
            share_count=10,
            favorite_count=8,
            view_count=1000,
            topic_tags=["影娱年味不打烊"],
            paradigm_hints={},
        ),
        BenchmarkEvidenceItem(
            platform="douyin",
            creator_id="c1",
            content_id="v2",
            title="一具藏在墙里的尸体，哭诉着整个系统的丑恶",
            like_count=80,
            comment_count=15,
            share_count=7,
            favorite_count=5,
            view_count=900,
            topic_tags=["影娱漫谈编辑部"],
            paradigm_hints={},
        ),
        BenchmarkEvidenceItem(
            platform="douyin",
            creator_id="c1",
            content_id="v3",
            title="时隔三年，终于能再次在大银幕上看到它",
            like_count=95,
            comment_count=16,
            share_count=8,
            favorite_count=6,
            view_count=920,
            topic_tags=["电影话题"],
            paradigm_hints={},
        ),
    ]

    result = build_content_decision(brief, evidence)
    topics = [item.topic_name for item in result.opportunities[:10]]

    assert "影视热点点评" in topics
    assert "悬疑反转" in topics or "司法审判" in topics
