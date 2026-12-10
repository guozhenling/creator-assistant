from pathlib import Path
from urllib.parse import quote

from fastapi.testclient import TestClient

from creator_assistant.api.main import create_app


def test_reports_view_shows_descriptor_and_delete_button(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("REPORT_DIR", str(tmp_path))
    report = tmp_path / "新账号内容决策_AI效率观察_AI工具_2026-07-23_1530.md"
    report.write_text("# 决策报告", encoding="utf-8")
    client = TestClient(create_app())

    response = client.get("/reports/view")

    assert response.status_code == 200
    assert "新账号内容决策：AI效率观察" in response.text
    assert "文件名" in response.text
    assert report.name in response.text
    assert "删除" in response.text
    assert "data-report-delete" in response.text
    assert f'data-report-delete-url="/reports/{quote(report.name)}"' in response.text


def test_reports_view_escapes_report_name_in_delete_action(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("REPORT_DIR", str(tmp_path))
    report = tmp_path / "新账号内容决策_AI & 增长 #1_2026-07-23_1530.md"
    report.write_text("# 决策报告", encoding="utf-8")
    client = TestClient(create_app())

    response = client.get("/reports/view")

    assert response.status_code == 200
    assert f'data-report-delete-url="/reports/{quote(report.name)}"' in response.text
    assert "AI &amp; 增长 #1" in response.text
    assert f'data-report-name="{report.name}"' not in response.text


def test_delete_report_endpoint_physically_deletes_file(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("REPORT_DIR", str(tmp_path))
    report = tmp_path / "每日对标报告_抖音_AI工具_2026-07-23_1530.md"
    report.write_text("# report", encoding="utf-8")
    client = TestClient(create_app())

    response = client.delete(f"/reports/{report.name}")

    assert response.status_code == 200
    assert response.json() == {"deleted": True, "name": report.name}
    assert not report.exists()


def test_delete_report_endpoint_rejects_non_markdown(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("REPORT_DIR", str(tmp_path))
    text_file = tmp_path / "not-report.txt"
    text_file.write_text("x", encoding="utf-8")
    client = TestClient(create_app())

    response = client.delete("/reports/not-report.txt")

    assert response.status_code == 400
    assert text_file.exists()


def test_recent_reports_supports_offset_pagination(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("REPORT_DIR", str(tmp_path))
    for index in range(3):
        report = tmp_path / f"每日对标报告_账号{index}_2026-07-23_153{index}.md"
        report.write_text(f"# report {index}", encoding="utf-8")
    client = TestClient(create_app())

    first = client.get("/reports/recent?limit=1&offset=0")
    second = client.get("/reports/recent?limit=1&offset=1")

    assert first.status_code == 200
    assert second.status_code == 200
    first_body = first.json()
    second_body = second.json()
    assert first_body["total"] == 3
    assert first_body["limit"] == 1
    assert first_body["offset"] == 0
    assert first_body["has_next"] is True
    assert first_body["has_prev"] is False
    assert second_body["offset"] == 1
    assert second_body["has_prev"] is True
    assert first_body["reports"][0]["name"] != second_body["reports"][0]["name"]


def test_reports_view_renders_pagination_controls(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("REPORT_DIR", str(tmp_path))
    for index in range(12):
        report = tmp_path / f"导入报告_账号{index}_2026-07-23_15{index:02d}.md"
        report.write_text("# report", encoding="utf-8")
    client = TestClient(create_app())

    response = client.get("/reports/view?limit=5&offset=5")

    assert response.status_code == 200
    assert "第 2 页" in response.text
    assert "上一页" in response.text
    assert "下一页" in response.text
    assert "共 12 份报告" in response.text
