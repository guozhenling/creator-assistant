from fastapi.testclient import TestClient

from creator_assistant.api.main import create_app
from creator_assistant.db.models import BenchmarkGroup, ContentItem, Creator
from creator_assistant.db.session import session_scope


def test_account_options_show_account_name_and_chinese_platform(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'ui-options.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    with session_scope(db_url) as session:
        session.add(
            Creator(
                platform="douyin",
                creator_id="creator-1",
                nickname="乄杺",
                profile_url="https://example.test/u/1",
                bio="",
            )
        )
        session.add(
            ContentItem(
                platform="douyin",
                content_id="content-1",
                creator_id="creator-1",
                title="爆款视频",
                caption="",
                video_details={},
            )
        )

    client = TestClient(create_app())
    response = client.get("/ui/options/accounts?platform=douyin&q=乄杺")

    assert response.status_code == 200
    data = response.json()
    assert data["accounts"][0]["label"] == "乄杺 · 抖音"
    assert data["accounts"][0]["value"] == "creator-1"
    assert "1 条内容" in data["accounts"][0]["secondary_label"]


def test_account_options_can_search_by_creator_id(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'ui-options-search.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    with session_scope(db_url) as session:
        session.add(
            Creator(
                platform="xiaohongshu",
                creator_id="5816133e6a6a695dcfabaeac",
                nickname="小红书作者",
                profile_url="",
                bio="",
            )
        )

    client = TestClient(create_app())
    response = client.get("/ui/options/accounts?q=5816133e")

    assert response.status_code == 200
    assert response.json()["accounts"][0]["label"] == "小红书作者 · 小红书"


def test_benchmark_group_options_show_business_context(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'ui-groups.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    with session_scope(db_url) as session:
        session.add(
            BenchmarkGroup(
                group_id="ai-tools",
                group_name="AI 工具对标组",
                platform="douyin",
                vertical="AI工具",
                creator_ids=["creator-1", "creator-2"],
                priority=1,
                owner="codex",
            )
        )

    client = TestClient(create_app())
    response = client.get("/ui/options/benchmark-groups?q=AI")

    assert response.status_code == 200
    data = response.json()
    assert data["groups"][0]["label"] == "AI 工具对标组"
    assert data["groups"][0]["secondary_label"] == "AI工具 · 抖音 · 2 个账号"
