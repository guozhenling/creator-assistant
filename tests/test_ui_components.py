from creator_assistant.api.ui.components import (
    render_account_picker,
    render_benchmark_group_picker,
    render_empty_state,
    render_platform_choices,
)


def test_account_picker_renders_hidden_field_and_chinese_copy() -> None:
    html = render_account_picker(name="creator_id", mode="single", label="选择账号", platform_field="platform")
    assert "data-account-picker" in html
    assert 'data-name="creator_id"' in html
    assert 'name="creator_id"' in html
    assert "请选择已采集账号" in html
    assert "高级：手动输入账号 ID" in html


def test_benchmark_group_picker_renders_hidden_field() -> None:
    html = render_benchmark_group_picker(name="benchmark_group_ids", mode="multiple", label="选择对标分组")
    assert "data-benchmark-group-picker" in html
    assert 'name="benchmark_group_ids"' in html
    assert "请选择对标分组" in html


def test_platform_choices_render_chinese_labels_and_hidden_input() -> None:
    html = render_platform_choices(name="platforms", values=["douyin", "xiaohongshu"])
    assert "data-platform-choices" in html
    assert 'name="platforms"' in html
    assert "抖音" in html
    assert "小红书" in html


def test_empty_state_has_guided_actions() -> None:
    html = render_empty_state("还没有视频资产包", "先去本地视频拆解生成。", [("去拆解", "/local-video/view")])
    assert "还没有视频资产包" in html
    assert "先去本地视频拆解生成。" in html
    assert 'href="/local-video/view"' in html
