def compute_breakout_score(
    current_views: float,
    baseline_views: float,
    current_engagement: float,
    baseline_engagement: float,
) -> float:
    views_ratio = current_views / max(baseline_views, 1)
    engagement_ratio = current_engagement / max(baseline_engagement, 0.001)
    return (views_ratio * 0.7) + (engagement_ratio * 0.3)


def compute_growth_acceleration_score(
    follower_delta_7d: float,
    follower_delta_30d_avg: float,
    posting_ratio: float,
) -> float:
    baseline = max(follower_delta_30d_avg, 1)
    return (follower_delta_7d / baseline) * 0.8 + posting_ratio * 0.2
