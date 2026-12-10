from creator_assistant.agents.signal_generation import generate_signals


def test_generate_signals_returns_breakout_and_creator_momentum() -> None:
    signals = generate_signals(
        normalized_creators=[
            {
                "platform": "douyin",
                "creator_id": "douyin_123456",
                "nickname": "Street Food Lab",
                "profile_url": "",
                "bio": None,
                "follower_count": 128400,
            },
            {
                "platform": "xiaohongshu",
                "creator_id": "xhs_654321",
                "nickname": "Wander Notes",
                "profile_url": "",
                "bio": None,
                "follower_count": 56300,
            },
        ],
        normalized_content_items=[
            {
                "platform": "douyin",
                "content_id": "video_1001",
                "creator_id": "douyin_123456",
                "title": "Night market skewers",
                "like_count": 3421,
            },
            {
                "platform": "xiaohongshu",
                "content_id": "note_2001",
                "creator_id": "xhs_654321",
                "title": "Weekend cafe guide",
                "like_count": 887,
            },
        ],
    )

    assert len(signals) == 3
    assert {signal["signal_type"] for signal in signals} == {
        "breakout_content",
        "creator_momentum",
    }
    assert any(signal["entity_id"] == "video_1001" for signal in signals)
    assert any(signal["entity_id"] == "douyin_123456" for signal in signals)
