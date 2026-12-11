import json
from pathlib import Path

from fastapi.testclient import TestClient

from creator_assistant.api.main import app
from creator_assistant.platforms.live_collect import LiveCollectError


def test_health_endpoint_returns_ok() -> None:
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_homepage_returns_dashboard_html(monkeypatch, tmp_path: Path) -> None:
    client = TestClient(app)
    database_path = tmp_path / "homepage.db"
    config_path = tmp_path / "groups.yaml"
    report_dir = tmp_path / "reports"
    config_path.write_text("groups:\n  - group_name: ai-growth\n    platform: douyin\n    creator_ids: ['creator-1']\n")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{database_path}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))

    from creator_assistant.api import routes as api_routes

    monkeypatch.setattr(api_routes, "get_default_reports_dir", lambda: report_dir)

    client.post(
        "/jobs/daily",
        json={
            "config_path": str(config_path),
            "report_dir": str(report_dir),
            "platforms": ["douyin"],
            "benchmark_group_ids": [1],
        },
    )

    response = client.get("/", params={"platform": "douyin"})

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    # Phase 2 App Shell: homepage is now the overview page. Task forms live on
    # their own routes; the shell + shared helpers are the homepage contract.
    assert 'data-shell="workbench"' in response.text
    assert "Creator Assistant" in response.text
    assert "function submitTask" in response.text
    assert "Street Food Lab" in response.text


def test_homepage_works_without_env_file(monkeypatch, tmp_path: Path) -> None:
    client = TestClient(app)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("RAW_ARCHIVE_DIR", raising=False)

    response = client.get("/")

    assert response.status_code == 200
    assert 'data-shell="workbench"' in response.text


def test_preview_fixtures_endpoint_returns_preview_summary() -> None:
    client = TestClient(app)
    fixtures_dir = Path(__file__).parent / "fixtures"
    payload = {
        "douyin": [json.loads((fixtures_dir / "douyin_creator.json").read_text())],
        "xiaohongshu": [json.loads((fixtures_dir / "xiaohongshu_creator.json").read_text())],
    }

    response = client.post("/preview/fixtures", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["jobs_started"] == 2
    assert len(body["normalized_creators"]) == 2
    assert len(body["normalized_content_items"]) == 2


def test_preview_config_endpoint_returns_config_driven_summary() -> None:
    client = TestClient(app)

    response = client.post("/preview/config")

    assert response.status_code == 200
    body = response.json()
    assert "benchmark_groups" in body
    assert body["jobs_started"] >= 1


def test_daily_job_and_query_endpoints_return_persisted_results(monkeypatch, tmp_path: Path) -> None:
    client = TestClient(app)
    database_path = tmp_path / "api-job.db"
    config_path = tmp_path / "groups.yaml"
    report_dir = tmp_path / "reports"
    config_path.write_text("groups:\n  - group_name: ai-growth\n    platform: douyin\n    creator_ids: ['creator-1']\n")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{database_path}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))

    run_response = client.post(
        "/jobs/daily",
        json={
            "config_path": str(config_path),
            "report_dir": str(report_dir),
            "platforms": ["douyin"],
            "benchmark_group_ids": [1],
        },
    )

    assert run_response.status_code == 200
    run_body = run_response.json()
    assert run_body["jobs_started"] == 1
    assert run_body["persisted"]["job_runs"] == 1
    assert run_body["persisted"]["signal_events"] >= 1
    assert Path(run_body["report_artifact"]).exists()

    job_runs_response = client.get("/job-runs")
    assert job_runs_response.status_code == 200
    job_runs_body = job_runs_response.json()
    assert len(job_runs_body["job_runs"]) == 1
    assert job_runs_body["job_runs"][0]["job_type"] == "preview_fixture"

    signal_events_response = client.get("/signal-events", params={"platform": "douyin"})
    assert signal_events_response.status_code == 200
    signal_events_body = signal_events_response.json()
    assert len(signal_events_body["signal_events"]) >= 1
    assert all(event["platform"] == "douyin" for event in signal_events_body["signal_events"])

    creators_response = client.get("/creators", params={"platform": "douyin", "limit": 1})
    assert creators_response.status_code == 200
    creators_body = creators_response.json()
    assert creators_body["limit"] == 1
    assert creators_body["offset"] == 0
    assert len(creators_body["creators"]) == 1
    creator_id = creators_body["creators"][0]["creator_id"]

    # Creator detail route (P0.3 — G4): one fetch returns creator + content + paradigms.
    creator_detail_response = client.get(f"/creators/douyin/{creator_id}")
    assert creator_detail_response.status_code == 200
    creator_detail = creator_detail_response.json()
    assert creator_detail["creator"]["creator_id"] == creator_id
    assert creator_detail["content_items"]

    # Content-item detail route (P0.3 — G6): returns the metric time series.
    content_id = creator_detail["content_items"][0]["content_id"]
    content_detail_response = client.get(f"/content-items/douyin/{content_id}")
    assert content_detail_response.status_code == 200
    content_detail = content_detail_response.json()
    assert content_detail["content_item"]["content_id"] == content_id
    assert content_detail["metric_snapshots"]  # time-series for the trend chart

    # Unknown creator / content → 404.
    assert client.get("/creators/douyin/does-not-exist").status_code == 404
    assert client.get("/content-items/douyin/does-not-exist").status_code == 404

    assert len(creators_body["creators"]) == 1
    assert creators_body["creators"][0]["platform"] == "douyin"

    creator_id = creators_body["creators"][0]["creator_id"]
    content_items_response = client.get(
        "/content-items",
        params={"platform": "douyin", "creator_id": creator_id},
    )
    assert content_items_response.status_code == 200
    content_items_body = content_items_response.json()
    assert len(content_items_body["content_items"]) == 1
    assert content_items_body["content_items"][0]["creator_id"] == creator_id


def test_report_endpoints_return_exported_daily_report(monkeypatch, tmp_path: Path) -> None:
    client = TestClient(app)
    database_path = tmp_path / "api-report.db"
    config_path = tmp_path / "groups.yaml"
    report_dir = tmp_path / "reports"
    config_path.write_text("groups:\n  - group_name: ai-growth\n    platform: douyin\n    creator_ids: ['creator-1']\n")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{database_path}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))

    from creator_assistant.api import routes as api_routes

    monkeypatch.setattr(api_routes, "get_default_reports_dir", lambda: report_dir)

    run_response = client.post(
        "/jobs/daily",
        json={
            "config_path": str(config_path),
            "report_dir": str(report_dir),
            "platforms": ["douyin"],
            "benchmark_group_ids": [1],
        },
    )
    assert run_response.status_code == 200

    recent_response = client.get("/reports/recent")
    assert recent_response.status_code == 200
    recent_body = recent_response.json()
    assert len(recent_body["reports"]) == 1

    report_name = recent_body["reports"][0]["name"]
    report_response = client.get(f"/reports/{report_name}")
    assert report_response.status_code == 200
    report_body = report_response.json()
    assert report_body["name"] == report_name
    assert "Daily Intelligence Report" in report_body["body"]

    # Download endpoint: returns the markdown as an attachment (G1).
    dl_response = client.get(f"/reports/{report_name}/download")
    assert dl_response.status_code == 200
    assert "text/markdown" in dl_response.headers["content-type"]
    assert "filename*=UTF-8''" in dl_response.headers["content-disposition"]
    assert "Daily Intelligence Report" in dl_response.text


def test_dashboard_endpoint_aggregates_recent_data(monkeypatch, tmp_path: Path) -> None:
    client = TestClient(app)
    database_path = tmp_path / "api-dashboard.db"
    config_path = tmp_path / "groups.yaml"
    report_dir = tmp_path / "reports"
    config_path.write_text("groups:\n  - group_name: ai-growth\n    platform: douyin\n    creator_ids: ['creator-1']\n")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{database_path}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))

    from creator_assistant.api import routes as api_routes

    monkeypatch.setattr(api_routes, "get_default_reports_dir", lambda: report_dir)

    run_response = client.post(
        "/jobs/daily",
        json={
            "config_path": str(config_path),
            "report_dir": str(report_dir),
            "platforms": ["douyin"],
            "benchmark_group_ids": [1],
        },
    )
    assert run_response.status_code == 200

    dashboard_response = client.get("/dashboard", params={"platform": "douyin"})
    assert dashboard_response.status_code == 200
    body = dashboard_response.json()
    assert body["platform"] == "douyin"
    assert body["summary"]["job_runs_count"] == 1
    assert body["summary"]["signal_events_count"] >= 1
    assert body["summary"]["creators_count"] == 1
    assert body["summary"]["content_items_count"] == 1
    assert body["summary"]["reports_count"] == 1
    assert body["latest_job_run"]["job_type"] == "preview_fixture"
    assert body["latest_report"]["name"].endswith(".md")
    assert len(body["job_runs"]) == 1
    assert len(body["creators"]) == 1


def test_manual_collect_endpoint_ingests_platform_and_creator_ids(monkeypatch, tmp_path: Path) -> None:
    client = TestClient(app)
    database_path = tmp_path / "api-collect.db"
    report_dir = tmp_path / "reports"
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{database_path}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))
    monkeypatch.setattr(
        "creator_assistant.platforms.douyin.extract_creator_payload",
        lambda platform, external_id: {
            "platform": platform,
            "profile_url": f"https://www.douyin.com/user/{external_id}",
            "creator": {
                "external_id": external_id,
                "display_name": "Street Food Lab",
                "handle": external_id,
                "followers": 128400,
            },
            "posts": [
                {
                    "external_id": f"{external_id}-post-1",
                    "title": "Night market skewers",
                    "like_count": 3421,
                }
            ],
        },
    )

    response = client.post(
        "/collect/creators",
        json={
            "platform": "douyin",
            "creator_ids": ["manual-demo-1"],
            "report_dir": str(report_dir),
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["jobs_started"] == 1
    assert body["persisted"]["creators"] == 1
    assert body["persisted"]["content_items"] == 1
    assert body["requested_creator_ids"] == ["manual-demo-1"]
    assert body["normalized_creators"][0]["creator_id"] == "manual-demo-1"
    assert Path(body["report_artifact"]).exists()


def test_manual_collect_endpoint_supports_xiaohongshu_red_id(monkeypatch, tmp_path: Path) -> None:
    client = TestClient(app)
    database_path = tmp_path / "api-collect-xhs.db"
    report_dir = tmp_path / "reports"
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{database_path}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))
    monkeypatch.setattr(
        "creator_assistant.platforms.live_collect._search_xiaohongshu_profile_id_by_red_id",
        lambda red_id: "5816133e6a6a695dcfabaeac",
    )
    monkeypatch.setattr(
        "creator_assistant.platforms.live_collect._fetch_profile_page",
        lambda url, headers: (
            """
            <html>
              <head>
                <title>测试用户 - 小红书</title>
                <meta name="description" content="测试用户在「小红书」上有1.2万位粉丝，来「小红书」查看更多测试用户分享的视频和笔记" />
              </head>
              <body>
                <script>window.__INITIAL_STATE__={"user":{"notes":[[{"noteCard":{"displayTitle":"标题A","noteId":"note-a","interactInfo":{"likedCount":"123"},"user":{"userId":"5816133e6a6a695dcfabaeac","nickname":"测试用户"}}}],[],[],[],[]]}}</script>
              </body>
            </html>
            """,
            url,
        ),
    )

    response = client.post(
        "/collect/creators",
        json={
            "platform": "xiaohongshu",
            "creator_ids": ["103482336"],
            "report_dir": str(report_dir),
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["requested_creator_ids"] == ["103482336"]
    assert body["normalized_creators"][0]["creator_id"] == "5816133e6a6a695dcfabaeac"


def test_manual_collect_endpoint_returns_upstream_error_when_live_collection_fails(monkeypatch) -> None:
    client = TestClient(app)
    monkeypatch.setattr(
        "creator_assistant.api.routes.run_manual_collect",
        lambda **kwargs: (_ for _ in ()).throw(
            LiveCollectError("Profile live collection is not supported by the current yt-dlp path.")
        ),
    )

    response = client.post(
        "/collect/creators",
        json={
            "platform": "douyin",
            "creator_ids": ["some-id"],
            "report_dir": None,
        },
    )

    assert response.status_code == 502
    assert "not supported" in response.json()["detail"]


# ----------------------------------------------------------------- JSON upload import (P0.4 — G3)


def _minimal_douyin_import_payload() -> bytes:
    return json.dumps(
        {
            "douyin": [
                {
                    "platform": "douyin",
                    "creator": {
                        "external_id": "sec_upload_1",
                        "display_name": "上传测试账号",
                        "followers": 128400,
                    },
                    "posts": [
                        {
                            "external_id": "aweme_upload_1",
                            "title": "夜市烤串",
                            "like_count": 3421,
                        }
                    ],
                }
            ]
        },
        ensure_ascii=False,
    ).encode("utf-8")


def test_upload_import_json_accepts_multipart(monkeypatch, tmp_path: Path) -> None:
    client = TestClient(app)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'api-upload.db'}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))
    report_dir = tmp_path / "reports"

    response = client.post(
        "/imports/json/upload",
        files={"file": ("payload.json", _minimal_douyin_import_payload(), "application/json")},
        data={"report_dir": str(report_dir)},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["persisted"]["creators"] == 1
    assert body["persisted"]["content_items"] == 1
    report_path = Path(body["report_artifact"])
    assert report_path.exists()
    assert "上传测试账号" in report_path.name
    assert "tmp" not in report_path.name.lower()
    assert "# 对标数据导入洞察报告" in report_path.read_text(encoding="utf-8")


def test_upload_rejects_non_json(monkeypatch, tmp_path: Path) -> None:
    client = TestClient(app)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'api-upload-tail.db'}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))

    response = client.post(
        "/imports/json/upload",
        files={"file": ("payload.txt", b"not json", "text/plain")},
    )

    assert response.status_code == 400
    assert ".json" in response.json()["detail"]


def test_upload_validates_douyin_payload(monkeypatch, tmp_path: Path) -> None:
    client = TestClient(app)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'api-upload-validate.db'}")
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))

    # Valid JSON + .json suffix, but the douyin payload is missing creator.external_id.
    bad_payload = json.dumps(
        {"douyin": [{"platform": "douyin", "creator": {"display_name": "无 id"}, "posts": []}]}
    ).encode("utf-8")

    response = client.post(
        "/imports/json/upload",
        files={"file": ("bad.json", bad_payload, "application/json")},
    )

    assert response.status_code == 400
    assert "creator.external_id" in response.json()["detail"]
