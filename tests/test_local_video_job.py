"""Tests for local video analysis job."""

from pathlib import Path

from creator_assistant.db.repositories import (
    create_local_video_analysis_run,
    get_local_video_analysis_run,
    list_local_video_analysis_runs,
    update_local_video_analysis_run,
)
from creator_assistant.db.session import session_scope
from creator_assistant.jobs.local_video_analysis import run_local_video_analysis
from creator_assistant.local_video.schemas import LocalVideoAnalysisOutput


def test_create_local_video_analysis_run(tmp_path):
    """Test creating a local video analysis run."""
    db_path = tmp_path / "test.db"
    db_url = f"sqlite+pysqlite:///{db_path}"

    with session_scope(db_url) as session:
        run = create_local_video_analysis_run(
            session,
            run_id="test-run-1",
            source_platform="douyin",
            source_title="Test Video",
            source_note="Test note",
            tags=["tag1", "tag2"],
            original_filename="test.mp4",
            mime_type="video/mp4",
            file_size_bytes=1024,
            base64_size_bytes=1368,
            local_video_path="/tmp/test.mp4",
            retain_video=True,
            model_provider="mimo",
            model_name="mimo-v2.5",
            fps=2.0,
            media_resolution="default",
            analysis_mode="full",
        )

        assert run.run_id == "test-run-1"
        assert run.source_platform == "douyin"
        assert run.source_title == "Test Video"
        assert run.tags_json == ["tag1", "tag2"]
        assert run.analysis_status == "pending"
        assert run.parse_status == "pending"


def test_get_local_video_analysis_run(tmp_path):
    """Test retrieving a local video analysis run."""
    db_path = tmp_path / "test.db"
    db_url = f"sqlite+pysqlite:///{db_path}"

    with session_scope(db_url) as session:
        create_local_video_analysis_run(
            session,
            run_id="test-run-2",
            source_platform="douyin",
            source_title="Test Video",
            source_note=None,
            tags=[],
            original_filename="test.mp4",
            mime_type="video/mp4",
            file_size_bytes=1024,
            base64_size_bytes=1368,
            local_video_path=None,
            retain_video=False,
            model_provider="mimo",
            model_name="mimo-v2.5",
            fps=2.0,
            media_resolution="default",
            analysis_mode="full",
        )

    with session_scope(db_url) as session:
        run = get_local_video_analysis_run(session, "test-run-2")
        assert run is not None
        assert run.run_id == "test-run-2"
        assert run.source_platform == "douyin"

        # Test non-existent run
        missing = get_local_video_analysis_run(session, "non-existent")
        assert missing is None


def test_update_local_video_analysis_run(tmp_path):
    """Test updating a local video analysis run."""
    db_path = tmp_path / "test.db"
    db_url = f"sqlite+pysqlite:///{db_path}"

    with session_scope(db_url) as session:
        create_local_video_analysis_run(
            session,
            run_id="test-run-3",
            source_platform="douyin",
            source_title="Test Video",
            source_note=None,
            tags=[],
            original_filename="test.mp4",
            mime_type="video/mp4",
            file_size_bytes=1024,
            base64_size_bytes=1368,
            local_video_path=None,
            retain_video=False,
            model_provider="mimo",
            model_name="mimo-v2.5",
            fps=2.0,
            media_resolution="default",
            analysis_mode="full",
        )

    with session_scope(db_url) as session:
        update_local_video_analysis_run(
            session,
            "test-run-3",
            analysis_status="success",
            parse_status="structured",
            summary_json={"core_template": "氛围开场 -> 团队亮相"},
            markdown_report="# 报告",
            report_path="/tmp/report.md",
        )

        run = get_local_video_analysis_run(session, "test-run-3")
        assert run.analysis_status == "success"
        assert run.parse_status == "structured"
        assert run.summary_json["core_template"] == "氛围开场 -> 团队亮相"
        assert run.markdown_report == "# 报告"
        assert run.report_path == "/tmp/report.md"


def test_list_local_video_analysis_runs(tmp_path):
    """Test listing local video analysis runs."""
    db_path = tmp_path / "test.db"
    db_url = f"sqlite+pysqlite:///{db_path}"

    with session_scope(db_url) as session:
        # Create multiple runs
        for i in range(3):
            create_local_video_analysis_run(
                session,
                run_id=f"test-run-{i}",
                source_platform="douyin",
                source_title=f"Test Video {i}",
                source_note=None,
                tags=[],
                original_filename=f"test{i}.mp4",
                mime_type="video/mp4",
                file_size_bytes=1024,
                base64_size_bytes=1368,
                local_video_path=None,
                retain_video=False,
                model_provider="mimo",
                model_name="mimo-v2.5",
                fps=2.0,
                media_resolution="default",
                analysis_mode="full",
            )

    with session_scope(db_url) as session:
        runs = list_local_video_analysis_runs(session)
        assert len(runs) == 3
        # Should be ordered by created_at desc, id desc
        assert runs[0].run_id == "test-run-2"
        assert runs[1].run_id == "test-run-1"
        assert runs[2].run_id == "test-run-0"

    # Test with limit
    with session_scope(db_url) as session:
        runs = list_local_video_analysis_runs(session, limit=2)
        assert len(runs) == 2

    # Test with offset
    with session_scope(db_url) as session:
        runs = list_local_video_analysis_runs(session, offset=1, limit=2)
        assert len(runs) == 2
        assert runs[0].run_id == "test-run-1"


def test_run_local_video_analysis_persists_success(tmp_path) -> None:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    video_path = tmp_path / "clip.mp4"
    video_path.write_bytes(b"video-bytes")
    report_dir = tmp_path / "reports"

    def fake_analyzer(**_kwargs):
        return LocalVideoAnalysisOutput(
            analysis_status="success",
            parse_status="structured",
            summary={"core_template": "团队亮相"},
            markdown_report="# 报告",
            raw_model_response={"id": "fake"},
        )

    summary = run_local_video_analysis(
        database_url=database_url,
        video_path=video_path,
        original_filename="clip.mp4",
        mime_type="video/mp4",
        file_size_bytes=len(b"video-bytes"),
        base64_size_bytes=16,
        source_platform="douyin",
        title="clip",
        source_note="test",
        tags=["团队"],
        analysis_mode="full",
        fps=2.0,
        media_resolution="default",
        generate_assets=True,
        retain_video=False,
        report_dir=report_dir,
        analyzer=fake_analyzer,
    )

    assert summary["analysis_status"] == "success"
    assert Path(summary["report_path"]).exists()
    with session_scope(database_url) as session:
        row = get_local_video_analysis_run(session, summary["run_id"])
        assert row is not None
        assert row.analysis_status == "success"
        assert row.summary_json["core_template"] == "团队亮相"
        assert row.markdown_report == "# 报告"


def test_run_local_video_analysis_persists_failure_and_unlinks(tmp_path) -> None:
    """A raising analyzer marks the run failed and still cleans up the upload
    (unless retain_video). Never fake success."""
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    video_path = tmp_path / "clip.mp4"
    video_path.write_bytes(b"video-bytes")
    report_dir = tmp_path / "reports"

    def raising_analyzer(**_kwargs):
        raise RuntimeError("model unreachable")

    import pytest

    with pytest.raises(RuntimeError, match="model unreachable"):
        run_local_video_analysis(
            database_url=database_url,
            video_path=video_path,
            original_filename="clip.mp4",
            mime_type="video/mp4",
            file_size_bytes=len(b"video-bytes"),
            base64_size_bytes=16,
            source_platform="douyin",
            title="clip",
            source_note="test",
            tags=[],
            analysis_mode="full",
            fps=2.0,
            media_resolution="default",
            generate_assets=True,
            retain_video=False,
            report_dir=report_dir,
            analyzer=raising_analyzer,
        )

    # Upload cleaned up because retain_video=False.
    assert not video_path.exists()
    with session_scope(database_url) as session:
        rows = list_local_video_analysis_runs(session)
        assert len(rows) == 1
        assert rows[0].analysis_status == "failed"
        assert "model unreachable" in rows[0].error_message


def test_run_local_video_analysis_retains_video_when_requested(tmp_path) -> None:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'db.sqlite'}"
    video_path = tmp_path / "clip.mp4"
    video_path.write_bytes(b"video-bytes")
    report_dir = tmp_path / "reports"

    def fake_analyzer(**_kwargs):
        return LocalVideoAnalysisOutput(
            analysis_status="success",
            parse_status="structured",
            summary={},
            markdown_report="# 报告",
            raw_model_response={"id": "fake"},
        )

    run_local_video_analysis(
        database_url=database_url,
        video_path=video_path,
        original_filename="clip.mp4",
        mime_type="video/mp4",
        file_size_bytes=len(b"video-bytes"),
        base64_size_bytes=16,
        source_platform=None,
        title="clip",
        source_note=None,
        tags=[],
        analysis_mode="full",
        fps=2.0,
        media_resolution="default",
        generate_assets=True,
        retain_video=True,
        report_dir=report_dir,
        analyzer=fake_analyzer,
    )

    # Upload retained because retain_video=True.
    assert video_path.exists()
