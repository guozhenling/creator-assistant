from creator_assistant.scoring import compute_breakout_score, compute_growth_acceleration_score


def test_compute_breakout_score_exceeds_one_when_content_outperforms_baseline() -> None:
    score = compute_breakout_score(
        current_views=3000,
        baseline_views=1000,
        current_engagement=0.12,
        baseline_engagement=0.06,
    )
    assert score > 1.0


def test_compute_growth_acceleration_score_increases_with_growth() -> None:
    score = compute_growth_acceleration_score(
        follower_delta_7d=300,
        follower_delta_30d_avg=100,
        posting_ratio=1.5,
    )
    assert score > 1.0
