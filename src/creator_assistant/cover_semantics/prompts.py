"""Prompt builders for cover-semantic analysis and aggregation."""

from __future__ import annotations


def build_single_cover_prompt(*, platform: str, title: str, metrics: dict) -> str:
    """Build the provider-facing instruction for one cover image."""
    return f"""
请分析这张短视频/图文封面，输出结构化封面语义结果。

内容上下文：
- platform: {platform}
- title: {title}
- metrics: {metrics}

请重点分析：
- 封面类型
- 构图规则
- 文字钩子和封面文案结构
- 情绪钩子
- 视觉锚点
- 色彩光影
- 移动端可读性
- 可复用生产配方

要求：
- 互动指标只作为相关性参考，不要做因果判断；这是弱关联参考，不代表封面因果贡献。
- 不要复制具体创作者身份。
- 不要复制真人脸（copied face）。
- 不要复制声音（voice）。
- 不要复制水印（watermark）。
- 不要复制 logo（logo）。
- 不要复制原房间或精确场景（exact room）。
- 不要复制原服装或穿搭（exact clothing/outfit）。
- 不要复制原封面文字（exact cover text）。
- 不要复制原构图或精确布局（exact composition）。
- 输出应服务新账号原创改编：提取结构，不复制表达。
- cover_style 中必须包含 cover_archetype、visual_summary、composition、text_overlay、emotion_hook、visual_anchor、color_lighting_style、layout_rule、production_assets。
- cover_style.composition、text_overlay、emotion_hook、visual_anchor、color_lighting_style、layout_rule、production_assets 必须输出 JSON object，不要输出纯字符串。
- production_assets.image_generation_prompt 必须是 production-grade image-generation prompt，不是一句摘要。
- image_generation_prompt 必须包含 shot type、camera language、subject consistency、text safe area、mobile thumbnail readability、lighting、color palette、texture、style quality 和 original adaptation。
- image_generation_prompt 应像给图片生成模型的完整英文/中英混合提示词，可直接复制使用；描述画幅、主体、构图、前中后景、文字区域、色彩光影、材质质感、平台缩略图可读性和安全改编边界。
- production_assets.negative_prompt 必须逐项禁止 copied face、voice、watermark、logo、exact room、exact clothing/outfit、exact cover text、exact composition，并使用原创改编语言。
- 如果某项无法判断，请输出空对象 {{}} 或空字符串 ""，不要输出 null。
- 严格输出一个合法 JSON 对象，不要输出 Markdown，不要添加解释文字。

输出示例结构：
{{
  "cover_style": {{
    "cover_archetype": "人物强情绪大字封面",
    "visual_summary": "一句话描述封面整体视觉。",
    "composition": {{"summary": "主体位置、前中后景、视觉动线。"}},
    "text_overlay": {{"summary": "文字大小、位置、层级和可读性。"}},
    "emotion_hook": {{"summary": "主要情绪和点击诱因。"}},
    "visual_anchor": {{"summary": "最先吸引注意力的视觉元素。"}},
    "color_lighting_style": {{"summary": "主色、对比、光影风格。"}},
    "layout_rule": {{"summary": "适合移动端复用的版式规则。"}},
    "production_assets": {{
      "image_generation_prompt": "Vertical short-video cover, medium shot, original subject with consistent face and hairstyle, bold Chinese title text safe area, high mobile thumbnail readability, cinematic lighting, coherent color palette, realistic texture, original adaptation of the composition pattern, not a copy of the benchmark image.",
      "cover_copy_templates": ["可改写的封面文案结构"],
      "font_layout_guidance": "字体与排版建议。",
      "negative_prompt": "No copied face, voice, watermark, logo, exact room, exact clothing/outfit, exact cover text, or exact composition.",
      "adaptation_notes": ["只复用结构，不复制具体表达。"]
    }}
  }},
  "video_structure": {{}},
  "audio_style": {{}},
  "shot_storyboard": {{}},
  "creative_patterns": {{}},
  "generation_assets": null
}}
""".strip()


def build_account_aggregation_prompt(*, creator_id: str, template_count: int, analyses: list[dict]) -> str:
    """Build the prompt for aggregating one creator's cover analyses."""
    return f"""
请从账号 {creator_id} 的封面样本中归纳 {template_count} 个可复用封面模板。
每个模板必须包含 template_name、template_formula、best_for_topics、composition_rule、
text_rule、visual_anchor_rule、color_lighting_rule、production_recipe、
representative_samples、performance_hint。
互动指标只作弱关联参考，不代表封面因果贡献，不做因果判断。
不要复制具体创作者身份、真人脸、声音、水印、logo、原房间、原服装、原封面文字或原构图。
样本：{analyses}
""".strip()


def build_vertical_aggregation_prompt(*, vertical: str, template_count: int, account_paradigms: list[dict]) -> str:
    """Build the prompt for aggregating cover patterns across accounts."""
    return f"""
请从垂类 {vertical} 的多个账号封面范式中归纳 {template_count} 个跨账号可迁移封面模板。
输出 vertical、platforms、source_accounts、template_library、selection_guidance。
优先选择跨账号出现、且高表现样本较多的结构。互动表现仅作弱关联参考，
不代表封面因果贡献，不做因果判断。不要复制具体创作者身份、真人脸、声音、水印、logo、
原房间、原服装、原封面文字或原构图。
账号范式：{account_paradigms}
""".strip()
