from creator_assistant.agents.reporting import build_daily_report, build_preview_report


def test_build_daily_report_contains_sections() -> None:
    report = build_daily_report(
        breakout_items=[{"title": "A"}],
        rising_topics=[{"topic_name": "AI agents"}],
        growth_creators=[{"nickname": "Alice"}],
    )

    assert "Breakout Content" in report
    assert "Rising Topics" in report
    assert "Growth Creators" in report


def test_build_preview_report_contains_sections() -> None:
    report = build_preview_report(
        normalized_creators=[{"platform": "douyin", "nickname": "Alice", "creator_id": "a1"}],
        normalized_content_items=[{"platform": "douyin", "title": "Clip", "content_id": "c1"}],
        warnings=[],
    )

    assert "Fixture Preview Report" in report
    assert "Creators" in report
    assert "Content Items" in report
