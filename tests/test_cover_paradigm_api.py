from datetime import UTC, datetime, timedelta
from pathlib import Path
import sys
import types

from fastapi.testclient import TestClient

from creator_assistant.api.main import create_app
from creator_assistant.db.models import CreatorParadigm
from creator_assistant.db.session import session_scope
from creator_assistant.db.workbench_repositories import create_workbench_task
from creator_assistant.workbench.runner import WorkbenchTaskRunner


def _configure_env(monkeypatch, tmp_path: Path) -> str:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", database_url)
    return database_url


def test_submit_cover_paradigm_analysis_validates_depth(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    response = client.post(
        "/workbench/tasks/cover-paradigm-analysis",
        json={
            "scope": "account",
            "platforms": ["douyin"],
            "creator_ids": ["creator-1"],
            "items_per_creator": 7,
            "template_count": 5,
        },
    )

    assert response.status_code == 422


def test_submit_cover_paradigm_analysis_requires_vertical_for_vertical_scope(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    response = client.post(
        "/workbench/tasks/cover-paradigm-analysis",
        json={
            "scope": "vertical",
            "platforms": ["douyin"],
            "creator_ids": ["creator-1"],
            "items_per_creator": 20,
            "template_count": 5,
        },
    )

    assert response.status_code == 422


def test_cover_paradigm_list_starts_empty(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    response = client.get("/cover-paradigms?scope=account")

    assert response.status_code == 200
    assert response.json() == {"paradigms": []}


def test_cover_paradigm_detail_404(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    response = client.get("/cover-paradigms/404")

    assert response.status_code == 404


def test_cover_paradigm_list_and_detail_serialize_seeded_rows(tmp_path, monkeypatch) -> None:
    database_url = _configure_env(monkeypatch, tmp_path)
    older = datetime.now(UTC) - timedelta(minutes=5)
    newer = datetime.now(UTC)
    with session_scope(database_url) as session:
        session.add(
            CreatorParadigm(
                platform="douyin",
                creator_id="creator-1",
                paradigm_type="cover_multimodal",
                paradigm_data={
                    "scope": "account",
                    "template_library": [{"name": "大字情绪封面"}, {"name": "产品截图封面"}],
                    "analysis_depth": {"analyzed_items": 20, "failed_items": 2},
                },
                generated_at=older,
            )
        )
        session.add(
            CreatorParadigm(
                platform="douyin",
                creator_id="vertical:ai_tools",
                paradigm_type="cover_vertical",
                paradigm_data={
                    "scope": "vertical",
                    "template_library": [{"name": "行业痛点封面"}],
                    "vertical": "AI tools",
                },
                generated_at=newer,
            )
        )
        session.add(
            CreatorParadigm(
                platform="douyin",
                creator_id="vertical:food",
                paradigm_type="cover_vertical",
                paradigm_data={
                    "scope": "vertical",
                    "template_library": [{"name": "美食质感封面"}],
                    "vertical": "美食",
                },
                generated_at=newer,
            )
        )
        session.add(
            CreatorParadigm(
                platform="douyin",
                creator_id="creator-1",
                paradigm_type="hook",
                paradigm_data={"scope": "not-cover"},
                generated_at=newer,
            )
        )

    client = TestClient(create_app())
    account_response = client.get("/cover-paradigms?scope=account&platform=douyin&creator_id=creator-1")
    vertical_response = client.get("/cover-paradigms?scope=vertical&vertical=AI tools")

    assert account_response.status_code == 200
    account_rows = account_response.json()["paradigms"]
    assert len(account_rows) == 1
    assert account_rows[0]["creator_id"] == "creator-1"
    assert account_rows[0]["paradigm_type"] == "cover_multimodal"
    assert account_rows[0]["scope"] == "account"
    assert account_rows[0]["template_count"] == 2
    assert account_rows[0]["analyzed_items"] == 20
    assert account_rows[0]["failed_items"] == 2
    assert account_rows[0]["generated_at"]

    vertical_rows = vertical_response.json()["paradigms"]
    assert len(vertical_rows) == 1
    assert vertical_rows[0]["creator_id"] == "vertical:ai_tools"
    assert vertical_rows[0]["paradigm_type"] == "cover_vertical"

    detail_response = client.get(f"/cover-paradigms/{account_rows[0]['id']}")
    assert detail_response.status_code == 200
    assert detail_response.json()["paradigm_data"]["analysis_depth"]["analyzed_items"] == 20


def test_cover_paradigm_view_renders_template_library(tmp_path, monkeypatch) -> None:
    database_url = _configure_env(monkeypatch, tmp_path)
    with session_scope(database_url) as session:
        session.add(
            CreatorParadigm(
                platform="douyin",
                creator_id="creator-1",
                paradigm_type="cover_multimodal",
                paradigm_data={
                    "scope": "account",
                    "analysis_depth": {"requested_items": 10, "analyzed_items": 8, "failed_items": 2},
                    "account_style_summary": "大字强情绪 + 人物视觉锚点",
                    "template_library": [
                        {
                            "template_name": "人物强情绪大字封面",
                            "template_formula": "人物表情 + 顶部大字 + 高对比背景",
                            "production_recipe": {
                                "image_prompt_template": "Original vertical cover with bold Chinese hook text.",
                                "negative_prompt": "No copied face, voice, watermark, logo, exact room, exact outfit, exact cover text, or exact composition.",
                            },
                            "representative_samples": [{"content_id": "content-1", "title": "样本标题"}],
                        }
                    ],
                    "risks": ["互动指标仅作相关性参考。"],
                },
                generated_at=datetime.now(UTC),
            )
        )

    client = TestClient(create_app())

    response = client.get("/cover-paradigms/view")

    assert response.status_code == 200
    html = response.text
    assert "多模态封面范式" in html
    assert "人物强情绪大字封面" in html
    assert "已分析 8" in html
    assert "失败 2" in html
    assert "<pre>Original vertical cover with bold Chinese hook text.</pre>" in html
    assert "No copied face" in html


def test_analysis_page_links_to_cover_paradigm_view(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    response = client.get("/analysis/view")

    assert response.status_code == 200
    assert "查看封面范式结果" in response.text
    assert 'href="/cover-paradigms/view"' in response.text


def test_cover_paradigm_vertical_filter_applies_before_limit(tmp_path, monkeypatch) -> None:
    database_url = _configure_env(monkeypatch, tmp_path)
    now = datetime.now(UTC)
    with session_scope(database_url) as session:
        session.add(
            CreatorParadigm(
                platform="douyin",
                creator_id="vertical:target",
                paradigm_type="cover_vertical",
                paradigm_data={
                    "scope": "vertical",
                    "template_library": [{"name": "目标垂类封面"}],
                    "vertical": "目标垂类",
                },
                generated_at=now - timedelta(days=1),
            )
        )
        for index in range(55):
            session.add(
                CreatorParadigm(
                    platform="douyin",
                    creator_id=f"vertical:other_{index}",
                    paradigm_type="cover_vertical",
                    paradigm_data={
                        "scope": "vertical",
                        "template_library": [{"name": "其它垂类封面"}],
                        "vertical": "其它垂类",
                    },
                    generated_at=now + timedelta(minutes=index),
                )
            )

    client = TestClient(create_app())

    response = client.get("/cover-paradigms?scope=vertical&vertical=目标垂类")

    assert response.status_code == 200
    rows = response.json()["paradigms"]
    assert len(rows) == 1
    assert rows[0]["creator_id"] == "vertical:target"


def test_cover_paradigm_detail_rejects_non_cover_row(tmp_path, monkeypatch) -> None:
    database_url = _configure_env(monkeypatch, tmp_path)
    with session_scope(database_url) as session:
        row = CreatorParadigm(
            platform="douyin",
            creator_id="creator-1",
            paradigm_type="hook",
            paradigm_data={"dominant_type": "question"},
            generated_at=datetime.now(UTC),
        )
        session.add(row)
        session.flush()
        row_id = row.id

    client = TestClient(create_app())

    response = client.get(f"/cover-paradigms/{row_id}")

    assert response.status_code == 404


def test_submit_cover_paradigm_analysis_calls_runner(tmp_path, monkeypatch) -> None:
    _configure_env(monkeypatch, tmp_path)
    calls = []

    def _submit_cover_paradigm_analysis(**kwargs):
        calls.append(kwargs)
        return {
            "task_id": "task-cover",
            "task_type": "cover_paradigm_analysis",
            "status": "queued",
            "input_payload": kwargs,
        }

    from creator_assistant.api import workbench_routes

    monkeypatch.setattr(
        workbench_routes.runner,
        "submit_cover_paradigm_analysis",
        _submit_cover_paradigm_analysis,
    )
    client = TestClient(create_app())

    response = client.post(
        "/workbench/tasks/cover-paradigm-analysis",
        json={
            "scope": "vertical",
            "platforms": ["douyin"],
            "creator_ids": ["creator-1"],
            "benchmark_group_ids": [1],
            "vertical": "AI工具",
            "items_per_creator": 20,
            "template_count": 5,
            "include_metrics": False,
            "skip_existing": False,
        },
    )

    assert response.status_code == 200
    assert response.json()["task_id"] == "task-cover"
    assert calls == [
        {
            "scope": "vertical",
            "platforms": ["douyin"],
            "creator_ids": ["creator-1"],
            "benchmark_group_ids": [1],
            "vertical": "AI工具",
            "items_per_creator": 20,
            "template_count": 5,
            "include_metrics": False,
            "skip_existing": False,
        }
    ]


def test_cover_paradigm_success_event_uses_cover_summary_counts(tmp_path, monkeypatch) -> None:
    database_url = _configure_env(monkeypatch, tmp_path)
    runner = WorkbenchTaskRunner()
    with session_scope(database_url) as session:
        create_workbench_task(
            session,
            task_id="cover-task",
            task_type="cover_paradigm_analysis",
            input_payload={},
            input_summary={},
        )

    runner._record_success_cover_paradigm(
        "cover-task",
        {
            "analyzed": 3,
            "failed": 1,
            "skipped": 2,
            "account_paradigms": 1,
            "vertical_paradigms": 1,
        },
    )

    task = runner.get_task("cover-task")

    assert task is not None
    assert task["status"] == "succeeded"
    assert task["progress_message"] == "封面范式分析已完成"
    assert "分析 3" in task["events"][-1]["message"]
    assert "账号范式 1" in task["events"][-1]["message"]
    assert task["result_summary"]["analyzed"] == 3
    assert task["result_summary"]["vertical_paradigms"] == 1


def test_cover_paradigm_worker_uses_cover_success_recorder(tmp_path, monkeypatch) -> None:
    database_url = _configure_env(monkeypatch, tmp_path)
    runner = WorkbenchTaskRunner()
    with session_scope(database_url) as session:
        create_workbench_task(
            session,
            task_id="cover-worker-task",
            task_type="cover_paradigm_analysis",
            input_payload={},
            input_summary={},
        )

    fake_job_module = types.ModuleType("creator_assistant.jobs.cover_paradigm_analysis")

    def _run_cover_paradigm_analysis(*args, **kwargs):
        return {
            "analyzed": 3,
            "failed": 1,
            "skipped": 2,
            "account_paradigms": 1,
            "vertical_paradigms": 1,
        }

    fake_job_module.run_cover_paradigm_analysis = _run_cover_paradigm_analysis
    monkeypatch.setitem(sys.modules, "creator_assistant.jobs.cover_paradigm_analysis", fake_job_module)

    class FakeMimoMultimodalClient:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

    fake_adapter_module = types.ModuleType("creator_assistant.multimodal.adapters")
    fake_adapter_module.MimoMultimodalClient = FakeMimoMultimodalClient
    monkeypatch.setitem(sys.modules, "creator_assistant.multimodal.adapters", fake_adapter_module)

    runner._run_cover_paradigm_analysis(
        "cover-worker-task",
        scope="vertical",
        platforms=["douyin"],
        creator_ids=["creator-1"],
        benchmark_group_ids=[],
        vertical="AI工具",
        items_per_creator=20,
        template_count=5,
        include_metrics=True,
        skip_existing=True,
    )

    task = runner.get_task("cover-worker-task")

    assert task is not None
    assert task["progress_message"] == "封面范式分析已完成"
    assert "封面范式分析完成" in task["events"][-1]["message"]
    assert "分析 3" in task["events"][-1]["message"]
    assert task["result_summary"]["account_paradigms"] == 1
