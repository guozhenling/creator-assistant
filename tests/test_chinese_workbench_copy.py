from creator_assistant.api.pages.analysis_page import render_analysis_page
from creator_assistant.api.pages.decisions_page import render_decisions_page
from creator_assistant.api.pages.reports_page import render_reports_page
from creator_assistant.api.pages.task_center_page import render_task_center_page
from creator_assistant.api.pages.video_assets_page import render_video_assets_page
from creator_assistant.api.ui.nav import render_side_nav


def test_nav_brand_and_items_are_chinese() -> None:
    html = render_side_nav("overview")
    assert "内容情报工作台" in html
    assert "Content Intel" not in html


def test_main_pages_do_not_show_core_english_product_copy() -> None:
    html = "\n".join(
        [
            render_analysis_page({}),
            render_decisions_page({"default_report_dir": "/tmp/reports"}),
            render_reports_page({"reports": []}),
            render_video_assets_page({"asset_packages": []}),
            render_task_center_page({"default_report_dir": "/tmp/reports"}),
        ]
    )
    forbidden = [
        "Brief Builder",
        "Video Prompt",
        "Negative Prompt",
        "Daily Job",
        "Creator ID",
        "creator ID",
    ]
    for phrase in forbidden:
        assert phrase not in html


def test_platform_labels_are_chinese_in_pages() -> None:
    html = render_analysis_page({})
    assert "抖音" in html
    assert "小红书" in html
    assert ">youtube</option>" not in html
