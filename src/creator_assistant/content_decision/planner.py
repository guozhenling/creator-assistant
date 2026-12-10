"""Content decision planner: turns brief + benchmark evidence into a 30-day plan.

Pipeline (pure functions, no LLM, no DB):
1. Group evidence by topic (prefer topic_tags; fall back to title keywords).
2. Score each topic via scoring.score_topic_opportunity → TopicOpportunityDraft.
3. Sort opportunities by score desc.
4. Derive content pillars (vertical + top opportunity pillars).
5. Build a 30-day calendar cycling through top opportunities with rotated
   objectives (test → amplify → differentiate → stabilize).
6. Build an execution brief per top opportunity (hook / title options / cover /
   structure / benchmark refs / anti-copy note).

Deterministic by design — LLM-assisted refinement is a later layer on top of this.
"""

from __future__ import annotations

from collections import defaultdict
import hashlib
import re

from creator_assistant.content_decision.schemas import (
    BenchmarkEvidenceItem,
    ContentCalendarDraft,
    ContentDecisionResult,
    ExecutionBriefDraft,
    NewAccountBrief,
    TopicOpportunityDraft,
)
from creator_assistant.content_decision.scoring import score_topic_opportunity
from creator_assistant.cover_semantics.decision import (
    build_pillar_cover_recommendations,
    build_topic_cover_plans,
)
from creator_assistant.cover_semantics.schemas import VerticalCoverParadigm

_CALENDAR_DAYS = 30
_MAX_OPPORTUNITIES = (
    12  # cap the opportunity pool to a focused top-N (spec: avoid 80+ noise topics flooding the report)
)
_MAX_EXECUTION_BRIEFS = 10
# A tag that appears on almost every video of a single creator is a channel
# self-promo / format tag (e.g. youtube's "peanutoons", "animation", "peanut";
# douyin's "峰哥亡命天涯"), not a topic a viewer would search. If a tag covers
# >= this fraction of one creator's content, drop it from the topic pool — it
# tells you nothing about *which* video to make, only *whose* channel it is.
# 0.8 keeps a tag recurring on 2 of 3 videos (a legit pillar theme) while still
# catching full-coverage channel signatures (3/3, 5/5, 8/8).
_SELF_PROMO_TAG_FRACTION = 0.8
# Short, generic format/medium words that aren't topics regardless of spread.
# "animation"/"shorts"/"vlog" describe the *how*, not the *what*.
_GENERIC_FORMAT_TAGS = {
    "animation",
    "animated",
    "shorts",
    "vlog",
    "vlogs",
    "tutorial",
    "compilation",
    "reaction",
    "review",
    "explained",
    "documentary",
    "动画",
    "短视频",
    "合集",
    "解说",
    "测评",
    "科普",
}
_OBJECTIVES = ["test", "test", "amplify", "differentiate", "stabilize"]
_NOISE_SUBSTRINGS = (
    "编辑部",
    "精讲团",
    "不打烊",
    "陪你过春节",
    "补完计划",
    "万字精讲",
    "喝美酒",
    "碰个杯",
    "请1000万人",
    "免费嚼柠檬",
    "首选白酒",
    "举杯万事轻",
    "跨时空",
    "年终大赏",
)
_BRAND_TERMS = (
    "优酸乳",
    "水井坊",
    "毛铺",
    "美团",
    "香奈儿",
    "Nike",
    "vivo",
    "比亚迪",
    "零跑",
    "劲仔",
    "奔驰",
    "AMG",
    "莲花",
)
# Activity / campaign / marketing tag patterns — these are platform promo tags
# (品牌活动、抽奖、节日活动、官方话题) masquerading as content topics. A real
# topic reads like a noun phrase a viewer would search (AI、关税、人形机器人);
# an activity tag reads like a slogan or event name (米其林寻找追月搭子、
# allbirds天丝鞋、买进口家具上京东、抖音精选宠粉福利).
_ACTIVITY_KEYWORDS = (
    "宠粉",
    "福利",
    "抽奖",
    "活动",
    "盛典",
    "大赏",
    "年终",
    "新春",
    "春节",
    "狂欢",
    "季",
    "计划",
    "阶梯",
    "好物",
    "热销",
    "到店",
    "上市",
    "新品",
    "首发",
    "赞助",
    "合作伙伴",
    "全球伙伴",
    "宠粉福利",
    "精选",
    "上新",
    "年味",
    "不打烊",
    "搭子",
    "寻找",
    "宠粉节",
)
# A tag that is purely a brand+product spec (e.g. "allbirds天丝鞋", "oppofindn6",
# "findn6无感折痕") — a brand/model glued to a marketing descriptor. Match by
# detecting known brand tokens OR an alphanumeric-model + chinese-descriptor mix.
_BRAND_TOKENS = (
    "allbirds",
    "oppo",
    "findn",
    "vivo",
    "华为",
    "小米",
    "苹果",
    "iPhone",
    "tcl",
    "奥乐齐",
    "山姆",
    "胖东来",
    "方太",
    "暗影精灵",
    "hyperx",
    "一汽奥迪",
    "奥迪",
    "新长安",
    "京东",
    "携程",
    "智谱",
    "千问",
    "火山引擎",
    "懂车帝",
    "星巴克",
    "金龙鱼",
    "米其林",
    "鸿蒙",
    "三折叠",
)
# Marketing-slogan shapes: "越用越香", "怎么折都全面", "无感折痕" — these are ad
# copy attached to a product, not a topic a viewer would search.
_SLOGAN_PATTERNS = (
    re.compile(r"越.+越"),  # 越用越香、越用越顺
    re.compile(r"怎么.+都"),  # 怎么折都全面
    re.compile(r".+无感.+", re.DOTALL),  # findn6无感折痕
    re.compile(r".+真显好", re.DOTALL),  # 豹有AI全能真显好
)
_TITLE_THEME_RULES = (
    ("影视热点点评", ("电影", "新剧", "上映", "大银幕", "春节档", "大片", "首播", "开播", "银幕")),
    ("悬疑反转", ("谋杀", "凶手", "尸体", "间谍", "特务", "反转", "秘密", "凶宅", "绑架", "谜案", "血债")),
    ("司法审判", ("审判", "司法", "法官", "正义", "制度", "罪行", "国安", "人性")),
    ("家庭情感", ("阿嬷", "家庭", "父", "母", "亲情", "情书", "一家")),
    ("人物成长", ("人生", "成长", "命运", "勇敢", "和解", "坚持", "重来")),
)
_TITLE_STOPWORDS = {
    "这个",
    "这部",
    "一个",
    "一种",
    "终于",
    "还是",
    "真正",
    "背后",
    "开始",
    "看到",
    "一场",
    "一桩",
    "一次",
    "整个",
    "再次",
    "显而易见",
}


def build_content_decision(
    brief: NewAccountBrief,
    evidence: list[BenchmarkEvidenceItem],
) -> ContentDecisionResult:
    self_promo_tags = _detect_self_promo_tags(evidence)
    grouped = _group_evidence_by_topic(evidence, self_promo_tags)
    all_opportunities = [_build_opportunity(topic, items, brief) for topic, items in grouped.items()]
    all_opportunities.sort(key=lambda item: item.score, reverse=True)
    # Cap to a focused top-N: a 89-topic pool dominated by marketing tags floods
    # the report and dilutes the calendar. Keep the strongest, drop the rest.
    dropped_count = max(0, len(all_opportunities) - _MAX_OPPORTUNITIES)
    opportunities = all_opportunities[:_MAX_OPPORTUNITIES]
    pillars = _build_pillars(brief, opportunities)
    calendar = _build_calendar(opportunities)
    execution_briefs = [
        _build_execution_brief(item, grouped[item.topic_name]) for item in opportunities[:_MAX_EXECUTION_BRIEFS]
    ]
    warnings: list[str] = []
    vertical_cover, cover_warning = _first_vertical_cover_paradigm(evidence)
    if cover_warning:
        warnings.append(cover_warning)
    cover_recommendations = build_pillar_cover_recommendations(pillars, vertical_cover)
    cover_production_plans = build_topic_cover_plans(
        execution_briefs,
        cover_recommendations,
        brief,
    )
    if not evidence:
        warnings.append("没有找到可用的对标内容，请先导入或采集对标账号数据。")
    if self_promo_tags:
        warnings.append(
            f"已过滤 {len(self_promo_tags)} 个跨视频高频标签（频道自标/格式词，"
            f"如 {', '.join(sorted(self_promo_tags)[:3])}），这类标签不是可搜索选题。"
        )
    if dropped_count:
        warnings.append(
            f"共识别 {len(all_opportunities)} 个候选选题，已聚焦展示得分最高的 {len(opportunities)} 个，"
            f"其余 {dropped_count} 个低分/噪音选题已折叠（可在选题机会池查看完整列表）。"
        )

    return ContentDecisionResult(
        brief=brief,
        positioning_summary=(
            f"{brief.account_name} 应先围绕「{brief.vertical}」服务「{brief.target_audience}」，"
            f"用 {brief.production_capacity} 验证可重复选题。"
        ),
        pillars=pillars,
        opportunities=opportunities,
        calendar=calendar,
        execution_briefs=execution_briefs,
        warnings=warnings,
        evidence=list(evidence),
        cover_recommendations=cover_recommendations,
        cover_production_plans=cover_production_plans,
    )


def _detect_self_promo_tags(
    evidence: list[BenchmarkEvidenceItem],
) -> set[str]:
    """Find channel self-promo / format tags that span most of one creator's videos.

    A tag attached to >= _SELF_PROMO_TAG_FRACTION of a single creator's content is
    a channel signature (e.g. youtube's "peanutoons", "peanut", "animation") or a
    medium/format word, not a searchable topic. These flood the opportunity pool
    with near-duplicate near-max-score entries that all point at the same videos.

    Computed per-creator so a tag used broadly by *one* creator (their brand) is
    caught even if rare across the whole evidence set. Generic format/medium words
    (animation/shorts/vlog…) are always blocked regardless of spread. Requires
    >= 3 videos from a creator before any tag there counts as a "signature" —
    with only 1-2 videos you can't tell a signature from a real topic.
    """
    by_creator: dict[str, list[BenchmarkEvidenceItem]] = defaultdict(list)
    for item in evidence:
        by_creator[item.creator_id].append(item)

    self_promo: set[str] = set()
    for items in by_creator.values():
        total = len(items)
        if total < 3:
            continue  # too few videos to call a tag a "channel signature"
        counts: dict[str, int] = defaultdict(int)
        for item in items:
            for tag in _extract_topics_for_item(item):
                counts[tag] += 1
        for tag, count in counts.items():
            if count / total >= _SELF_PROMO_TAG_FRACTION or tag.lower() in _GENERIC_FORMAT_TAGS:
                self_promo.add(tag)
    return self_promo


def _group_evidence_by_topic(
    evidence: list[BenchmarkEvidenceItem],
    self_promo_tags: set[str] | None = None,
) -> dict[str, list[BenchmarkEvidenceItem]]:
    blocked = self_promo_tags or set()
    grouped: dict[str, list[BenchmarkEvidenceItem]] = defaultdict(list)
    for item in evidence:
        tags = _extract_topics_for_item(item)
        kept = [tag for tag in tags[:3] if tag not in blocked]
        for tag in kept:
            grouped[tag].append(item)
    return dict(grouped)


def _build_opportunity(
    topic: str,
    items: list[BenchmarkEvidenceItem],
    brief: NewAccountBrief,
) -> TopicOpportunityDraft:
    score = score_topic_opportunity(topic, items, brief)
    return TopicOpportunityDraft(
        topic_id=_slug_topic(topic),
        topic_name=topic,
        pillar=_pillar_for_topic(topic, brief),
        evidence_ids=[item.content_id for item in items[:5]],
        score=score["total"],
        score_breakdown=score,
        rationale=(
            f"该选题在 {len(items)} 条对标内容中出现，互动中位数反映了可复制的需求强度，适合用作新账号早期验证方向。"
        ),
        risk_notes=["避免逐字复刻对标标题和脚本，只借鉴选题角度与结构。"],
    )


def _build_pillars(brief: NewAccountBrief, opportunities: list[TopicOpportunityDraft]) -> list[str]:
    base = [brief.vertical]
    for item in opportunities[:4]:
        if item.pillar not in base:
            base.append(item.pillar)
    return base[:5]


def _build_calendar(
    opportunities: list[TopicOpportunityDraft],
) -> list[ContentCalendarDraft]:
    if not opportunities:
        return []
    calendar: list[ContentCalendarDraft] = []
    for day in range(1, _CALENDAR_DAYS + 1):
        opportunity = opportunities[(day - 1) % len(opportunities)]
        calendar.append(
            ContentCalendarDraft(
                day=day,
                topic_id=opportunity.topic_id,
                suggested_title=f"{opportunity.topic_name}：新账号第{day}天验证角度",
                format="短视频",
                objective=_OBJECTIVES[(day - 1) % len(_OBJECTIVES)],
            )
        )
    return calendar


def _build_execution_brief(
    opportunity: TopicOpportunityDraft,
    evidence: list[BenchmarkEvidenceItem],
) -> ExecutionBriefDraft:
    references = [f"{item.platform}:{item.creator_id}:{item.content_id}" for item in evidence[:3]]
    paradigm_summary = _summarize_paradigm_hints(evidence)
    hook_hint = paradigm_summary.get("hook", "question")
    title_pattern = paradigm_summary.get("title", "conflict")
    cover_style = paradigm_summary.get("cover", "big-text")
    return ExecutionBriefDraft(
        topic_id=opportunity.topic_id,
        opening_hook=(
            f"先用一个具体场景切入，并延续对标里更常见的 {hook_hint} 开场："
            f"为什么现在要关注「{opportunity.topic_name}」？"
        ),
        title_options=[
            f"{opportunity.topic_name}，新手最该先做哪一步（{title_pattern}）",
            f"别急着复制爆款，先看懂{opportunity.topic_name}的底层逻辑（{title_pattern}）",
            f"我会这样验证{opportunity.topic_name}这个方向（{title_pattern}）",
        ],
        cover_direction=(
            f"延续对标封面风格 {cover_style}：大字关键词 + 单一冲突句 + 清晰人物/工具主体，避免信息堆满。"
        ),
        structure=["痛点场景", "对标观察", "可执行方法", "评论区互动问题"],
        benchmark_references=references,
        avoid_copying="只复用结构和问题意识，不复刻标题、口播、镜头和封面文案。",
    )


def _extract_keywords(title: str) -> list[str]:
    """Fallback topic extraction when topic_tags are absent: split on punctuation."""
    tokens = [token.strip("#") for token in re.split(r"[\s，。！？、:：|/]+", title) if len(token) >= 2]
    tokens = [
        token for token in tokens if token and token not in _TITLE_STOPWORDS and not _looks_like_noise_topic(token)
    ]
    return tokens[:2] or ["未分类选题"]


def _pillar_for_topic(topic: str, brief: NewAccountBrief) -> str:
    if brief.vertical in topic:
        return brief.vertical
    return f"{brief.vertical} / {topic}"


def _slug_topic(topic: str) -> str:
    """Deterministic topic id (sha1-derived). ``hash()`` is salted per-process —
    avoid it so persisted topic_ids stay stable across runs."""
    digest = hashlib.sha1(topic.encode("utf-8")).hexdigest()
    return "topic-" + digest[:10]


def _summarize_paradigm_hints(
    evidence: list[BenchmarkEvidenceItem],
) -> dict[str, str]:
    for item in evidence:
        hints = item.paradigm_hints or {}
        if not hints:
            continue
        summary: dict[str, str] = {}
        hook = hints.get("hook")
        if isinstance(hook, dict):
            summary["hook"] = str(hook.get("dominant_type") or hook.get("type") or "question")
        title = hints.get("title")
        if isinstance(title, dict):
            summary["title"] = str(
                title.get("dominant_pattern") or title.get("pattern") or title.get("top_pattern") or "conflict"
            )
        cover = hints.get("cover")
        if isinstance(cover, dict):
            summary["cover"] = str(
                cover.get("cover_style") or cover.get("dominant_color") or cover.get("style") or "big-text"
            )
        if summary:
            return summary
    return {}


def _first_vertical_cover_paradigm(
    evidence: list[BenchmarkEvidenceItem],
) -> tuple[VerticalCoverParadigm | None, str | None]:
    for item in evidence:
        hints = item.paradigm_hints or {}
        raw = hints.get("cover_vertical")
        if raw is None:
            continue
        if not isinstance(raw, dict):
            return None, "封面范式数据格式异常，已跳过封面模板推荐。"
        try:
            return VerticalCoverParadigm.model_validate(raw), None
        except Exception:
            return None, "封面范式数据无法解析，已跳过封面模板推荐。"
    return None, None


def _extract_topics_for_item(item: BenchmarkEvidenceItem) -> list[str]:
    topics: list[str] = []
    for tag in item.topic_tags:
        normalized = _normalize_topic_tag(tag)
        if normalized and normalized not in topics:
            topics.append(normalized)

    for theme in _derive_semantic_topics_from_title(item.title):
        if theme not in topics:
            topics.append(theme)

    if not topics:
        topics.extend(_extract_keywords(item.title))
    return topics


def _normalize_topic_tag(tag: str) -> str | None:
    text = str(tag).strip().strip("#")
    if not text:
        return None
    if text == "电影话题":
        return "影视热点点评"
    if _looks_like_noise_topic(text):
        return None
    if text.startswith(("电影", "电视剧")) and len(text) > 4 and not text.endswith(("解说", "点评", "推荐")):
        return None
    return text


def _looks_like_noise_topic(text: str) -> bool:
    if any(fragment in text for fragment in _NOISE_SUBSTRINGS):
        return True
    if any(brand in text for brand in _BRAND_TERMS):
        return True
    if text.startswith("影娱"):
        return True
    if "代言" in text or "联名" in text or "免费" in text:
        return True
    # Activity / campaign / marketing tag (节日活动、官方话题、抽奖福利、赞助).
    if any(kw in text for kw in _ACTIVITY_KEYWORDS):
        return True
    # Brand + product/model spec glued together (allbirds天丝鞋、oppofindn6、
    # findn6无感折痕). Detect a known brand token anywhere, OR an alnum-model
    # token followed by a Chinese descriptor.
    lower = text.lower()
    if any(brand.lower() in lower for brand in _BRAND_TOKENS):
        return True
    if re.search(r"[a-z0-9]{2,}[一-鿿]", text) and not _is_generic_topic(text):
        return True
    # Marketing slogan / ad-copy shape (越用越香、怎么折都全面、无感折痕、真显好).
    if any(pattern.search(text) for pattern in _SLOGAN_PATTERNS):
        return True
    return False


def _is_generic_topic(text: str) -> bool:
    """A short, generic noun topic (AI、GDP、CES、vlog) stays even if it mixes
    latin + chinese — these are real searchable topics, not product specs."""
    # Pure ASCII/Latin short tokens (AI, GDP, CES, vlog, TCL) are real topics.
    stripped = text.strip()
    if re.fullmatch(r"[A-Za-z0-9]{1,6}", stripped):
        return True
    return False


def _derive_semantic_topics_from_title(title: str) -> list[str]:
    themes: list[str] = []
    for theme, keywords in _TITLE_THEME_RULES:
        if any(keyword in title for keyword in keywords):
            themes.append(theme)
    return themes
