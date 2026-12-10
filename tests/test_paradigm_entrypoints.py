"""Tests for the paradigm CLI and API route entry points.

Both wrap ``analyze_creator_paradigms`` — these tests verify the wrapping (nickname
fallback, item loading from DB, summary shape) without touching the real LLM or network.
"""

import json
from pathlib import Path

from creator_assistant.db.models import CreatorParadigm
from creator_assistant.db.session import session_scope
from creator_assistant.jobs.import_json import main as run_import_json
from creator_assistant.jobs.paradigm_cli import main as run_paradigm_cli


def _configure_env(monkeypatch, tmp_path: Path) -> str:
    db = f"sqlite+pysqlite:///{tmp_path / 'paradigm.db'}"
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", db)
    monkeypatch.setenv("RAW_ARCHIVE_DIR", str(tmp_path / "raw"))
    return db


def _payload() -> dict:
    posts = []
    titles = [
        ("峰哥：现在顶流是峰哥小迷弟！", 9000),
        ("谁懂啊！韩国女家人来找峰哥", 1900),
        ("峰哥，女主播应该怎么追？", 160),
        ("57场面试后入职OpenAI", 19),
        ("刚刚 DeepSeek 开源神器", 12),
        ("峰哥：那咋了？我就喜欢张元英！", 79000),
    ]
    for i, (title, likes) in enumerate(titles, start=1):
        posts.append(
            {
                "external_id": f"aweme_{i}",
                "title": title,
                "like_count": likes,
                "cover_url": f"https://x.douyinpic.com/cover_{i}.jpeg",
                "create_time": f"2026-06-0{i}T00:00:00.000Z",
            }
        )
    return {
        "douyin": [
            {
                "platform": "douyin",
                "creator": {
                    "external_id": "sec_uid_cli",
                    "display_name": "峰哥小迷弟",
                    "followers": 183092,
                },
                "posts": posts,
            }
        ]
    }


def _mock_llm():
    def chat_fn(messages, **kwargs):
        return {
            "paradigms": [
                {
                    "name": "称谓陈述式",
                    "template": "{称谓}：{事件}",
                    "frequency": "3/6",
                    "why_effective": "称谓建立人设",
                    "examples": ["峰哥：现在顶流是峰哥小迷弟！"],
                }
            ],
            "overall_style": "称谓开头为主",
        }

    return chat_fn


def _mock_fetcher():
    def fetcher(url, *, timeout=15.0):
        import io

        from PIL import Image

        img = Image.new("RGB", (300, 400), (200, 60, 40))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    return fetcher


def test_cli_runs_paradigms_and_writes_summary(monkeypatch, tmp_path: Path, capsys) -> None:
    db = _configure_env(monkeypatch, tmp_path)
    import_path = tmp_path / "in.json"
    import_path.write_text(json.dumps(_payload()), encoding="utf-8")
    run_import_json(import_path=import_path, report_dir=tmp_path / "reports")

    # Patch the LLM client the CLI imports + the cover fetcher the orchestrator reads
    from creator_assistant.llm import client as llm_client

    monkeypatch.setattr(llm_client, "chat_json", _mock_llm())
    from creator_assistant.agents.paradigm import cover_paradigm as cp

    monkeypatch.setattr(cp, "_fetch_image_bytes", _mock_fetcher())

    report_dir = tmp_path / "cli-reports"
    rc = run_paradigm_cli(
        [
            "--platform",
            "douyin",
            "--creator-id",
            "sec_uid_cli",
            # nickname intentionally omitted to exercise DB fallback
            "--report-dir",
            str(report_dir),
        ]
    )
    assert rc == 0

    out = capsys.readouterr().out
    assert "峰哥小迷弟" in out  # nickname resolved from DB
    assert "hook dominant" in out
    # title paradigm should run now that like_count is joined from MetricSnapshot
    assert "title paradigms" in out

    # Summary file written
    summaries = list(report_dir.glob("paradigm_summary_*.json"))
    assert len(summaries) == 1
    summary = json.loads(summaries[0].read_text(encoding="utf-8"))
    assert summary["creator_id"] == "sec_uid_cli"
    assert "hook" in summary and "cover" in summary and "title" in summary

    # Paradigms persisted to DB
    with session_scope(db) as session:
        rows = session.query(CreatorParadigm).filter_by(creator_id="sec_uid_cli").all()
        types = {r.paradigm_type for r in rows}
        assert types == {"hook", "cover", "title"}


def test_cli_no_title_skips_llm(monkeypatch, tmp_path: Path, capsys) -> None:
    db = _configure_env(monkeypatch, tmp_path)
    import_path = tmp_path / "in.json"
    import_path.write_text(json.dumps(_payload()), encoding="utf-8")
    run_import_json(import_path=import_path, report_dir=tmp_path / "reports")

    from creator_assistant.agents.paradigm import cover_paradigm as cp

    monkeypatch.setattr(cp, "_fetch_image_bytes", _mock_fetcher())

    rc = run_paradigm_cli(
        [
            "--platform",
            "douyin",
            "--creator-id",
            "sec_uid_cli",
            "--no-title",
            "--no-cover",
            "--report-dir",
            str(tmp_path / "cli-reports"),
        ]
    )
    assert rc == 0
    out = capsys.readouterr().out
    assert "hook dominant" in out
    # only hook persisted (cover+title skipped)
    with session_scope(db) as session:
        rows = session.query(CreatorParadigm).filter_by(creator_id="sec_uid_cli").all()
        assert {r.paradigm_type for r in rows} == {"hook"}


def test_api_analyze_and_query_routes(monkeypatch, tmp_path: Path) -> None:
    """Exercise POST /paradigms/analyze and GET /paradigms via FastAPI TestClient."""
    _configure_env(monkeypatch, tmp_path)
    import_path = tmp_path / "in.json"
    import_path.write_text(json.dumps(_payload()), encoding="utf-8")
    run_import_json(import_path=import_path, report_dir=tmp_path / "reports")

    from creator_assistant.llm import client as llm_client

    monkeypatch.setattr(llm_client, "chat_json", _mock_llm())
    from creator_assistant.agents.paradigm import cover_paradigm as cp

    monkeypatch.setattr(cp, "_fetch_image_bytes", _mock_fetcher())

    from fastapi.testclient import TestClient

    from creator_assistant.api.main import create_app

    client = TestClient(create_app())

    # Analyze
    resp = client.post(
        "/paradigms/analyze",
        json={
            "platform": "douyin",
            "creator_id": "sec_uid_cli",
            "run_cover": True,
            "run_title": True,
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["creator_id"] == "sec_uid_cli"
    assert "hook" in body and "cover" in body and "title" in body
    assert body["loaded_content_count"] == 6

    # Query persisted paradigms
    resp = client.get("/paradigms", params={"creator_id": "sec_uid_cli"})
    assert resp.status_code == 200
    paradigms = resp.json()["paradigms"]
    types = {p["paradigm_type"] for p in paradigms}
    assert types == {"hook", "cover", "title"}
