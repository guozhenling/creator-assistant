"""Structural tests for the workbench App Shell and page modules.

The repo has no JS test harness, so these verify the server-rendered HTML
contains the right landmarks, routes, state hooks, and security behavior.
Full interaction (polling, task submission, copy) is verified manually via
``./run-web.sh``.
"""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from creator_assistant.api.main import create_app


def _configure_env(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'shell.db'}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))
    monkeypatch.setenv("REPORT_DIR", str(tmp_path / "reports"))


# ---------------------------------------------------------------- App Shell (Task 1)


def test_homepage_renders_workbench_app_shell(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    response = client.get("/")

    assert response.status_code == 200
    html = response.text
    assert 'data-shell="workbench"' in html
    assert "data-side-nav" in html
    assert "data-task-drawer" in html
    # Primary nav destinations are present.
    assert "总览" in html
    assert "账号与内容" in html
    assert "分析工作台" in html
    assert "新账号决策" in html
    assert "视频资产包" in html
    assert "模型设置" in html


def test_app_shell_has_task_and_copy_helpers(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    html = client.get("/").text

    # The shared state machine + helpers are defined inline on every page.
    assert "function submitTask" in html
    assert "function startTaskPolling" in html
    assert "function copyText" in html
    # The workbench task endpoints the poller hits.
    assert "/workbench/tasks/" in html
    assert "/workbench/tasks/latest" in html


# ---------------------------------------------------------------- overview (Task 2)


def test_overview_renders_readiness_and_next_action(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    response = client.get("/")

    assert response.status_code == 200
    html = response.text
    assert "data-readiness" in html
    assert "data-next-action" in html
    # Readiness surfaces the downstream destinations.
    assert "模型配置" in html
    assert "添加对标账号" in html
    assert "运行多模态分析" in html


# ---------------------------------------------------------------- accounts (Task 3)


def test_accounts_page_renders_inventory_controls(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    response = client.get("/accounts/view")

    assert response.status_code == 200
    html = response.text
    assert 'aria-current="page">账号与内容' in html
    assert "data-account-table" in html
    assert "data-content-table" in html
    assert "手动采集" in html
    assert "JSON 导入" in html
    # Completeness chips include the multimodal/asset dimensions.
    assert "有封面" in html
    assert "已多模态分析" in html
    # The manual-collect form is a shared task form posting to its endpoint.
    assert "data-task-form" in html
    assert 'data-endpoint="/workbench/tasks/manual-collect"' in html
    # JSON upload uses a file input posting to the multipart endpoint.
    assert 'type="file"' in html
    assert "/imports/json/upload" in html
    assert "查看报告" in html
    assert "下载报告" in html
    assert "导入完成" in html
    assert "/content-decisions/view" in html


# ---------------------------------------------------------------- analysis (Task 4)


def test_analysis_workspace_renders_multimodal_controls(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    response = client.get("/analysis/view")

    assert response.status_code == 200
    html = response.text
    assert "分析工作台" in html
    # Both the paradigm sub-nav text and the cover paradigm checkbox.
    assert "封面范式" in html
    assert "视频结构" in html
    assert "多模态拆解" in html
    # Shared task-form wiring posts to the two analysis endpoints.
    assert 'data-endpoint="/workbench/tasks/multimodal-analysis"' in html
    assert 'data-endpoint="/paradigms/analyze"' in html
    assert "运行多模态分析" in html
    assert "运行范式分析" in html
    assert "封面范式分析" in html
    assert 'data-endpoint="/workbench/tasks/cover-paradigm-analysis"' in html
    assert "items_per_creator" in html
    assert "template_count" in html
    assert "benchmark_group_ids" in html
    assert 'data-platform-field="platforms"' in html
    assert 'name="platforms" value="douyin"' in html


# ---------------------------------------------------------------- decisions (Task 5)


def test_decisions_page_renders_workflow_sections(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    response = client.get("/content-decisions/view")

    assert response.status_code == 200
    html = response.text
    assert "新账号决策" in html
    assert "新账号策略生成器" in html
    # The workflow result sections are referenced by name in the result-view panel.
    assert "结果视图" in html
    assert "视频资产包" in html
    # The brief form is a shared task form posting to the content-decision task.
    assert 'data-endpoint="/workbench/tasks/content-decision"' in html
    assert "生成新账号决策" in html
    # Recent-runs table loads client-side from the JSON endpoint.
    assert 'id="runs-table"' in html
    assert "/content-decisions?limit=20" in html


# ---------------------------------------------------------------- video assets (Task 6)


def test_video_assets_page_renders_prompt_surfaces(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    response = client.get("/video-assets/view")

    assert response.status_code == 200
    html = response.text
    assert "视频资产包" in html
    assert "分镜" in html
    assert "还没有视频资产包" in html
    assert "去本地视频拆解" in html
    assert "去分析工作台" in html


# ---------------------------------------------------------------- model settings (Task 7)


def test_model_settings_page_renders_without_api_key_leak(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    monkeypatch.setenv("LLM_API_KEY", "text-secret")
    monkeypatch.setenv("MULTIMODAL_API_KEY", "multi-secret")
    client = TestClient(create_app())

    response = client.get("/settings/models/view")

    assert response.status_code == 200
    html = response.text
    assert "模型设置" in html
    assert "文本模型" in html
    assert "多模态模型" in html
    assert "mimo-v2.5" in html
    assert "API Key" in html
    # API key fields are password inputs (never pre-filled).
    assert 'type="password"' in html
    # The real key values must never reach the rendered HTML.
    assert "text-secret" not in html
    assert "multi-secret" not in html


# ---------------------------------------------------------------- reports + tasks (Task 8)


def test_reports_page_renders_report_center(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    # Seed a report file so the table has a row.
    report_dir = tmp_path / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "daily-report-demo.md").write_text("# daily report\n")
    client = TestClient(create_app())

    response = client.get("/reports/view")

    assert response.status_code == 200
    html = response.text
    assert "报告中心" in html
    assert "下载" in html
    # Each report row links to the download route.
    assert "/reports/" in html
    assert "/download" in html


def test_task_center_page_renders_task_history(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    response = client.get("/tasks/view")

    assert response.status_code == 200
    html = response.text
    assert "任务中心" in html
    # The full observation layer is present on this page (drawer is suppressed).
    assert "data-task-status-card" in html
    assert "data-event-log" in html
    assert "data-result-box" in html
    # The Daily Job form posts to its workbench task.
    assert 'data-endpoint="/workbench/tasks/daily-job"' in html
    assert "执行每日对标任务" in html
    # The global drawer is suppressed here (no rendered <aside data-task-drawer>).
    # The shared JS still references the selector in a qs() call, so check the
    # element itself isn't emitted.
    assert '<aside class="task-drawer" data-task-drawer>' not in html


# ---------------------------------------------------------------- shared task wiring (Task 9)


def test_task_forms_have_shared_state_hooks(monkeypatch, tmp_path: Path) -> None:
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    html = client.get("/analysis/view").text + client.get("/content-decisions/view").text

    # The shared JS binds every [data-task-form] and reads [data-endpoint].
    assert "data-task-form" in html
    assert 'data-endpoint="/workbench/tasks/multimodal-analysis"' in html
    assert 'data-endpoint="/workbench/tasks/content-decision"' in html
    assert 'data-endpoint="/workbench/tasks/cover-paradigm-analysis"' in html
    assert "cover_paradigm_analysis" in html
    # The DOMReady interceptor attaches a submit listener to those forms.
    assert 'addEventListener("submit"' in html or "addEventListener('submit'" in html


def test_all_nav_routes_resolve(monkeypatch, tmp_path: Path) -> None:
    """Every side-nav link returns 200 — no dead nav entries."""
    _configure_env(monkeypatch, tmp_path)
    client = TestClient(create_app())

    for href in [
        "/",
        "/accounts/view",
        "/analysis/view",
        "/content-decisions/view",
        "/video-assets/view",
        "/reports/view",
        "/settings/models/view",
        "/tasks/view",
    ]:
        response = client.get(href)
        assert response.status_code == 200, f"{href} -> {response.status_code}"
        assert 'data-shell="workbench"' in response.text, href
