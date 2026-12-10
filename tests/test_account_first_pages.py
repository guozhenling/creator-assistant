from creator_assistant.api.pages.accounts_page import render_accounts_page
from creator_assistant.api.pages.analysis_page import render_analysis_page
from creator_assistant.api.pages.decisions_page import render_decisions_page


def test_analysis_page_uses_account_and_group_pickers() -> None:
    html = render_analysis_page({})
    assert "选择账号" in html
    assert "选择对标分组" in html
    assert "data-account-picker" in html
    assert "data-benchmark-group-picker" in html
    assert "创作者 ID <input" not in html
    assert "账号 ID（逗号分隔）" not in html
    assert "对标分组 ID（逗号分隔）" not in html
    assert "适合" in html


def test_decision_page_uses_chinese_builder_and_pickers() -> None:
    html = render_decisions_page({"default_report_dir": "/tmp/reports"})
    assert "新账号策略生成器" in html
    assert "data-account-picker" in html
    assert "data-benchmark-group-picker" in html
    assert "Brief Builder" not in html
    assert "对标账号 ID" not in html
    assert "对标分组编号" not in html


def test_accounts_page_shows_name_before_id() -> None:
    html = render_accounts_page(
        {
            "creators": [
                {
                    "platform": "douyin",
                    "creator_id": "creator-1",
                    "nickname": "乄杺",
                    "profile_url": "",
                    "bio": "",
                }
            ],
            "content_items": [],
            "default_report_dir": "/tmp/reports",
        }
    )
    assert "乄杺" in html
    assert "账号标识" in html
