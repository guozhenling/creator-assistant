from creator_assistant.api.pages.video_assets_page import render_video_assets_page


def test_video_assets_page_empty_state_explains_next_steps() -> None:
    html = render_video_assets_page({"asset_packages": []})
    assert "还没有视频资产包" in html
    assert "去本地视频拆解" in html
    assert "去分析工作台" in html
    assert "去新账号决策" in html
    assert "Vertical talking-head shot" not in html
    assert "Negative Prompt" not in html


def test_video_assets_page_groups_real_asset_sections() -> None:
    html = render_video_assets_page(
        {
            "asset_packages": [
                {
                    "title": "乄杺爆款视频资产包",
                    "summary": "强钩子 + 快节奏转折。",
                    "storyboard": [
                        {
                            "shot_no": 1,
                            "time_range": "0-3s",
                            "visual_prompt": "人物近景，屏幕上方留标题区。",
                            "camera_prompt": "轻微推近。",
                            "action_prompt": "直接抛出痛点。",
                        }
                    ],
                    "prompts": {
                        "cover_prompt": "生成原创封面。",
                        "video_prompt": "生成竖屏短视频。",
                        "bgm_prompt": "轻快但克制的节奏。",
                        "character_prompt": "可信赖的知识型出镜人。",
                        "negative_prompt": "不要复制真人脸、声音、水印、logo、原始文案和镜头序列。",
                    },
                }
            ]
        }
    )
    assert "复刻策略摘要" in html
    assert "分镜时间线" in html
    assert "封面生产方案" in html
    assert "BGM/声音方案" in html
    assert "人物/出镜人设" in html
    assert "视频生成提示词" in html
    assert "反向约束" in html
    assert "复制整套资产包" in html
