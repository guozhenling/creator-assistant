from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Scope = Literal["account", "vertical"]
AnalysisStatus = Literal["success", "failed", "skipped"]
PerformanceLabel = Literal["high", "medium", "low", "unknown"]


class _SchemaModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AnalysisDepth(_SchemaModel):
    requested_items: Literal[10, 20, 50] = 20
    analyzed_items: int = Field(default=0, ge=0)
    failed_items: int = Field(default=0, ge=0)
    template_count: int = Field(default=5, ge=0)


_ENGLISH_PROHIBITION = re.compile(
    r"\b(?:no|not|without|avoid|prohibit|forbid|exclude|do not|must not)\b",
    re.IGNORECASE,
)
_ENGLISH_POSITIVE_INTENT = re.compile(
    r"\b(?:but|instead|however|and)\b[^.!?;]*?\b(?:use|include|copy|replicate|clone|borrow)\b",
    re.IGNORECASE,
)
_CHINESE_PROHIBITION = re.compile(
    r"禁止|不得|不要|严禁|拒绝|不复制|请勿|不可",
)
_CHINESE_POSITIVE_INTENT = re.compile(
    r"(?:但|但是|然而|并且|以及|和|，|,)\s*"
    r"(?:使用|采用|复制|照搬|复刻)",
)
_CHINESE_BROAD_POSITIVE_COPY = re.compile(
    r"(?:但|但是|然而|并且|以及|和|，|,)\s*"
    r"[^。！？；]*?(?:使用|采用|复制|照搬|复刻)[^。！？；]*?"
    r"(?:所有|全部|一切)(?:元素|内容|特征|细节)",
)
_ENGLISH_POSITIVE_COPY_VERB = re.compile(
    r"\b(?:use|include|copy|replicate|clone|borrow|reuse|reproduce|duplicate|"
    r"imitate|recreate|preserve|retain|keep)\b",
    re.IGNORECASE,
)
_CHINESE_POSITIVE_COPY_VERB = re.compile(
    r"使用|采用|复制|照搬|复刻|仿照|模仿|还原|沿用|保留",
)
_ENGLISH_NON_CAUSAL_LIMIT = re.compile(
    r"\b(?:not\s+causal|non[- ]causal|does\s+not\s+establish\s+causation|"
    r"does\s+not\s+prove\s+causation)\b",
    re.IGNORECASE,
)
_CHINESE_NON_CAUSAL_LIMIT = re.compile(
    r"不代表[^。！？；,，]{0,12}因果|不构成因果|不能证明因果|不证明因果|非因果|不做因果判断",
)
_AFFIRMATIVE_CAUSAL_CLAIM = re.compile(
    r"\b(?:causal\s+(?:contribution|effect|impact|driver|cause)|causation\s+(?:exists|is\s+proven))\b"
    r"|\b(?:cover|thumbnail|style|layout|visual)[^.!?;。！？；]{0,24}"
    r"(?:drives?|causes?|leads?\s+to|boosts?|increases?|creates?)\b"
    r"|存在[^。！？；,，]{0,8}因果|证明因果|构成因果",
    re.IGNORECASE,
)
_CHINESE_AFFIRMATIVE_CAUSAL_RESULT = re.compile(
    r"(?:封面|样式|视觉|构图|模板)[^。！？；,，]{0,12}(?:导致|带来|驱动|提升|造成)[^。！？；,，]{0,12}(?:爆款|点赞|互动|转化|增长)"
)


def _category_is_prohibited(sentence: str, terms: tuple[str, ...]) -> bool:
    """Require each category to be covered by its own prohibition phrase."""
    for term in terms:
        term_pattern = re.escape(term)
        for match in re.finditer(term_pattern, sentence, re.IGNORECASE):
            prefix = sentence[: match.start()]
            prohibition = list(_ENGLISH_PROHIBITION.finditer(prefix))
            if prohibition:
                gap = sentence[prohibition[-1].end() : match.start()]
                if not _ENGLISH_POSITIVE_INTENT.search(gap):
                    return True

            chinese_prohibition = list(_CHINESE_PROHIBITION.finditer(prefix))
            if chinese_prohibition:
                gap = sentence[chinese_prohibition[-1].end() : match.start()]
                if not _CHINESE_POSITIVE_INTENT.search(gap):
                    return True
    return False


def _has_affirmative_protected_copy(sentence: str, terms: tuple[str, ...]) -> bool:
    """Reject positive protected-copy instructions, but allow prohibitions."""
    for verb_pattern, prohibition_pattern in (
        (
            _ENGLISH_POSITIVE_COPY_VERB,
            re.compile(r"(?:\b(?:no|not|without|avoid|prohibit|forbid|exclude|do not|must not)\s*)$", re.IGNORECASE),
        ),
        (
            _CHINESE_POSITIVE_COPY_VERB,
            re.compile(r"(?:禁止|不得|不要|严禁|拒绝|不|请勿|不可)$"),
        ),
    ):
        for verb in verb_pattern.finditer(sentence):
            prefix = sentence[: verb.start()]
            if prohibition_pattern.search(prefix):
                continue
            target = sentence[verb.end() :]
            if any(re.search(re.escape(term), target, re.IGNORECASE) for term in terms):
                return True
            if re.search(
                r"benchmark|基准账号|基准|all\s+(?:elements|content|features|details)|所有元素|全部元素|一切元素",
                target,
                re.IGNORECASE,
            ):
                return True
            prefix_window = prefix[-24:]
            if any(re.search(re.escape(term), prefix_window, re.IGNORECASE) for term in terms):
                return True
    protected_terms = "|".join(re.escape(term) for term in terms)
    passive_copy = re.compile(
        rf"(?:benchmark|基准账号|基准)[^.!?;。！？；]{{0,32}}(?:{protected_terms})"
        rf"[^.!?;。！？；]{{0,32}}\b(?:is|are|be|being)?\s*"
        rf"(?:preserved|retained|kept|copied|replicated|cloned|reused|reproduced|duplicated|imitated|recreated)\b",
        re.IGNORECASE,
    )
    chinese_object_first_copy = re.compile(
        rf"(?:{protected_terms})[^。！？；]{{0,20}}(?:复刻|复制|保留|照搬|还原|沿用)",
    )
    return bool(passive_copy.search(sentence) or chinese_object_first_copy.search(sentence))


def _validate_originality_prompt(prompt: str, field_name: str) -> str:
    requirements = {
        "copied face": ("face", "脸", "脸部", "面孔"),
        "voice": ("voice", "声音", "语音"),
        "watermark": ("watermark", "水印"),
        "logo": ("logo", "标志", "商标"),
        "exact room": ("room", "房间", "场景"),
        "exact clothing/outfit": ("outfit", "clothing", "服装", "衣服", "穿搭"),
        "exact cover text": ("cover text", "封面文字", "标题文字"),
        "exact composition/copying": ("composition", "构图", "layout", "布局"),
    }
    sentences = re.split(r"[.!?;。！？；\n]+", prompt.lower())
    for label, terms in requirements.items():
        if not any(_category_is_prohibited(sentence, terms) for sentence in sentences):
            raise ValueError(f"{field_name} must prohibit {label}.")
        if any(_has_affirmative_protected_copy(sentence, terms) for sentence in sentences):
            raise ValueError(f"{field_name} must not affirm copying protected categories.")
    if any(_CHINESE_BROAD_POSITIVE_COPY.search(sentence) for sentence in sentences):
        raise ValueError(f"{field_name} must not affirm copying protected categories.")
    return prompt


def _validate_metric_caveat(value: dict[str, Any], field_name: str) -> dict[str, Any]:
    metric_keys = {
        "like_count",
        "comment_count",
        "favorite_count",
        "share_count",
        "view_count",
        "sample_size",
        "performance_label",
        "performance_score",
    }

    def contains_metric(item: Any) -> bool:
        if isinstance(item, dict):
            return bool(metric_keys.intersection(item)) or any(contains_metric(child) for child in item.values())
        if isinstance(item, list):
            return any(contains_metric(child) for child in item)
        return False

    if contains_metric(value):
        caveat = str(value.get("caveat") or value.get("note") or "").lower()
        has_association = "weak association" in caveat or "弱关联" in caveat or "相关性" in caveat
        has_causal_limit = bool(_ENGLISH_NON_CAUSAL_LIMIT.search(caveat) or _CHINESE_NON_CAUSAL_LIMIT.search(caveat))
        if (
            _AFFIRMATIVE_CAUSAL_CLAIM.search(caveat)
            or _CHINESE_AFFIRMATIVE_CAUSAL_RESULT.search(caveat)
            or not (has_association and has_causal_limit)
        ):
            raise ValueError(f"{field_name} must include a weak-association and non-causal caveat.")
    return value


def _validate_representative_sample_caveat(samples: list[dict[str, Any]], performance_hint: dict[str, Any]) -> None:
    metric_keys = {
        "like_count",
        "comment_count",
        "favorite_count",
        "share_count",
        "view_count",
        "sample_size",
        "performance_label",
        "performance_score",
    }

    def contains_metric(item: Any) -> bool:
        if isinstance(item, dict):
            return bool(metric_keys.intersection(item)) or any(contains_metric(child) for child in item.values())
        if isinstance(item, list):
            return any(contains_metric(child) for child in item)
        return False

    if not contains_metric(samples):
        return

    caveat_parts = [str(performance_hint.get(key) or "") for key in ("performance_hint", "note", "caveat")]
    for sample in samples:
        caveat_parts.extend(str(sample.get(key) or "") for key in ("performance_hint", "note", "caveat"))
    caveat = " ".join(caveat_parts).lower()
    has_association = "weak association" in caveat or "弱关联" in caveat or "相关性" in caveat
    has_causal_limit = bool(_ENGLISH_NON_CAUSAL_LIMIT.search(caveat) or _CHINESE_NON_CAUSAL_LIMIT.search(caveat))
    if (
        _AFFIRMATIVE_CAUSAL_CLAIM.search(caveat)
        or _CHINESE_AFFIRMATIVE_CAUSAL_RESULT.search(caveat)
        or not (has_association and has_causal_limit)
    ):
        raise ValueError("representative_samples metrics must include a weak-association and non-causal caveat.")


class SingleCoverAnalysis(_SchemaModel):
    platform: str
    creator_id: str
    content_id: str
    source_url: str = Field(min_length=1)
    status: AnalysisStatus = "success"
    error: str | None = None
    cover_archetype: str | None = None
    visual_summary: str | None = None
    composition: dict = Field(default_factory=dict)
    text_overlay: dict = Field(default_factory=dict)
    emotion_hook: dict = Field(default_factory=dict)
    visual_anchor: dict = Field(default_factory=dict)
    color_lighting_style: dict = Field(default_factory=dict)
    layout_rule: dict = Field(default_factory=dict)
    production_assets: dict = Field(default_factory=dict)
    performance_context: dict = Field(default_factory=dict)
    raw_model_response: dict = Field(default_factory=dict)

    @field_validator("source_url")
    @classmethod
    def _require_source_url(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("source_url must be non-empty.")
        return value

    @field_validator("performance_context")
    @classmethod
    def _require_metric_caveat(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _validate_metric_caveat(value, "performance_context")

    @model_validator(mode="after")
    def _validate_status(self) -> SingleCoverAnalysis:
        if self.status == "failed" and not self.error:
            raise ValueError("failed cover analyses must include error.")
        if self.status == "success":
            if not self.cover_archetype or not self.visual_summary:
                raise ValueError("successful cover analyses must include semantic results.")
            _validate_originality_prompt(str(self.production_assets.get("negative_prompt") or ""), "negative_prompt")
        return self


class CoverTemplate(_SchemaModel):
    template_id: str
    template_name: str
    template_formula: str
    best_for_topics: list[str] = Field(default_factory=list)
    composition_rule: dict = Field(default_factory=dict)
    text_rule: dict = Field(default_factory=dict)
    visual_anchor_rule: dict = Field(default_factory=dict)
    color_lighting_rule: dict = Field(default_factory=dict)
    production_recipe: dict = Field(default_factory=dict)
    representative_samples: list[dict] = Field(default_factory=list)
    performance_hint: dict = Field(default_factory=dict)

    @field_validator("production_recipe")
    @classmethod
    def _require_recipe_negative_prompt(cls, value: dict) -> dict:
        _validate_originality_prompt(str(value.get("negative_prompt") or ""), "production_recipe.negative_prompt")
        return value

    @field_validator("performance_hint")
    @classmethod
    def _require_metric_caveat(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _validate_metric_caveat(value, "performance_hint")

    @model_validator(mode="after")
    def _require_representative_sample_metric_caveat(self) -> CoverTemplate:
        _validate_representative_sample_caveat(self.representative_samples, self.performance_hint)
        return self


class AccountCoverParadigm(_SchemaModel):
    platform: str
    creator_id: str
    scope: Literal["account"] = "account"
    analysis_depth: AnalysisDepth = Field(default_factory=AnalysisDepth)
    template_library: list[CoverTemplate] = Field(default_factory=list)
    account_style_summary: str = ""
    risks: list[str] = Field(default_factory=list)


class VerticalCoverParadigm(_SchemaModel):
    vertical: str
    platforms: list[str] = Field(default_factory=list)
    scope: Literal["vertical"] = "vertical"
    source_accounts: list[dict] = Field(default_factory=list)
    template_library: list[CoverTemplate] = Field(default_factory=list)
    selection_guidance: dict = Field(default_factory=dict)


class PillarCoverRecommendation(_SchemaModel):
    pillar: str
    recommended_templates: list[dict] = Field(default_factory=list)


class TopicCoverProductionPlan(_SchemaModel):
    topic_id: str
    suggested_title: str
    selected_cover_template: str
    cover_copy: dict
    image_generation_prompt: str
    layout: dict
    negative_prompt: str
    adaptation_notes: list[str] = Field(default_factory=list)

    @field_validator("negative_prompt")
    @classmethod
    def _require_negative_prompt_boundaries(cls, value: str) -> str:
        _validate_originality_prompt(value, "negative_prompt")
        return value
