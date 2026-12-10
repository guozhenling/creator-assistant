from creator_assistant.agents.creator_growth import select_accelerating_creators
from creator_assistant.agents.viral_content import detect_breakout_items
from creator_assistant.scoring import compute_breakout_score, compute_growth_acceleration_score


def generate_signals(
    normalized_creators: list[dict],
    normalized_content_items: list[dict],
) -> list[dict]:
    breakout_candidates = []
    for item in normalized_content_items:
        like_count = item.get("like_count") or 0
        breakout_score = compute_breakout_score(
            current_views=like_count,
            baseline_views=1000,
            current_engagement=like_count,
            baseline_engagement=500,
        )
        breakout_candidates.append(
            {
                "signal_type": "breakout_content",
                "platform": item["platform"],
                "entity_id": item["content_id"],
                "score": breakout_score,
                "reason": {
                    "title": item["title"],
                    "like_count": like_count,
                },
            }
        )

    creator_content_counts: dict[tuple[str, str], int] = {}
    for item in normalized_content_items:
        key = (item["platform"], item["creator_id"])
        creator_content_counts[key] = creator_content_counts.get(key, 0) + 1

    growth_candidates = []
    for creator in normalized_creators:
        content_count = creator_content_counts.get(
            (creator["platform"], creator["creator_id"]),
            0,
        )
        follower_count = creator.get("follower_count") or 0
        growth_score = compute_growth_acceleration_score(
            follower_delta_7d=max(follower_count / 1000, 1),
            follower_delta_30d_avg=30,
            posting_ratio=max(content_count, 1),
        )
        growth_candidates.append(
            {
                "platform": creator["platform"],
                "entity_id": creator["creator_id"],
                "nickname": creator["nickname"],
                "growth_score": growth_score,
                "reason": {
                    "nickname": creator["nickname"],
                    "follower_count": follower_count,
                    "content_count": content_count,
                },
            }
        )

    breakout_items = detect_breakout_items(
        [
            {
                **item,
                "breakout_score": item["score"],
                "content_id": item["entity_id"],
            }
            for item in breakout_candidates
        ],
        threshold=1.5,
    )
    accelerating_creators = select_accelerating_creators(growth_candidates, threshold=1.0)

    return [
        *breakout_items,
        *[
            {
                "signal_type": "creator_momentum",
                "platform": creator["platform"],
                "entity_id": creator["entity_id"],
                "score": creator["growth_score"],
                "reason": creator["reason"],
            }
            for creator in accelerating_creators
        ],
    ]
