"""English UI dictionary for Creator Assistant's pages (source locale: Chinese).

Split out of ``i18n_en.py`` to keep each file readable. Only UI copy:
labels, help text, button text, status and error messages. OpenAPI route
summaries are developer docs and stay in Chinese.
"""

SHELL_EXTRA_EN: dict[str, str] = {
    "总览": "Overview",
    "账号与内容": "Accounts & content",
    "分析工作台": "Analysis",
    "新账号决策": "Content decisions",
    "本地视频拆解": "Video breakdown",
    "视频资产包": "Asset packs",
    "报告中心": "Reports",
    "采集数据": "Collecting data",
    # task types
    "每日对标任务": "Daily benchmark job",
    "多模态分析": "Multimodal analysis",
    "手动采集": "Manual collection",
    "封面范式分析": "Cover pattern analysis",
    "JSON 导入": "JSON import",
    # report types
    "每日对标报告": "Daily benchmark report",
    "导入报告": "Import report",
    "新账号内容决策": "Content decision",
    "本地视频拆解报告": "Video breakdown report",
    "封面范式分析报告": "Cover pattern report",
    # shared pickers (ui/components.py)
    "请选择已采集账号": "Choose a collected account",
    "搜索账号名称 / 账号标识": "Search by name or handle",
    "输入关键词搜索已采集账号。": "Type to search collected accounts.",
    "高级：手动输入账号 ID": "Advanced: enter account IDs",
    "请选择对标分组": "Choose a benchmark group",
    "搜索分组名称 / 垂类": "Search by group or niche",
    "输入关键词搜索对标分组。": "Type to search benchmark groups.",
    "高级：手动输入分组编号": "Advanced: enter group IDs",
    "还没有匹配账号，请先去账号与内容页面采集。": "No matching accounts. Collect some on Accounts & content first.",
    "还没有匹配分组。": "No matching groups.",
    # form validation (ui/scripts.py)
    "请至少选择一个对标分组。": "Choose at least one benchmark group.",
    "分组标识必须为数字。": "Group IDs must be numbers.",
    "请选择支持的平台（抖音 / 小红书 / YouTube）。": "Choose a supported platform (Douyin / Xiaohongshu / YouTube).",
    "抖音暂不支持实时采集，请使用 JSON 导入或油猴导出脚本生成 JSON 后导入。": (
        "Douyin cannot be collected live yet. Export JSON with the userscript and import it instead."
    ),
    "请至少选择一个平台。": "Choose at least one platform.",
    "请选择至少一个对标账号或对标分组。": "Choose at least one benchmark account or group.",
    "请选择一个已采集账号。": "Choose a collected account.",
    "请选择至少一个账号或对标分组。": "Choose at least one account or benchmark group.",
    "每账号样本量必须是 10、20 或 50。": "Samples per account must be 10, 20 or 50.",
    "模板数量必须是 1 到 10 的整数。": "Template count must be a whole number from 1 to 10.",
    "垂类分析需要填写垂类名称。": "Enter a niche for niche-level analysis.",
    "请至少选择一个模态。": "Choose at least one modality.",
    "文件过大，请拆分后上传（上限 50MB）。": "The file is too large. Split it and upload again (50 MB max).",
    "图表未能加载（Chart.js CDN 不可达），数据见上方表格。": "The chart could not load (Chart.js CDN unreachable). The data is in the table above.",
    # result box summaries
    "证据": "Evidence",
    "选题": "Topics",
    "日历": "Calendar",
    "定位": "Positioning",
    "入库": "Saved",
    "LLM打磨": "LLM-polished",
}

OVERVIEW_EN: dict[str, str] = {
    "按流程推进：账号与内容、分析工作台、新账号决策、视频资产包。": "Work through the flow: accounts and content, analysis, content decisions, asset packs.",
    "创作者": "Creators",
    "内容条目": "Content items",
    "系统准备度": "Setup checklist",
    "完成": "Done",
    "已有对标账号": "Benchmark accounts added",
    "已有内容数据": "Content collected",
    "已有报告": "Reports generated",
    "模型配置": "Models configured",
    "先添加对标账号": "Add a benchmark account first",
    "添加或导入至少一个对标账号，后续才能进行分析和内容决策。": "Add or import at least one benchmark account before analysis and content decisions.",
    "去添加账号": "Add an account",
    "采集账号内容": "Collect account content",
    "账号已存在，但还没有内容数据。建议先执行采集或 JSON 导入。": "Accounts exist but have no content yet. Run a collection or a JSON import.",
    "去采集 / 导入": "Collect / import",
    "运行多模态分析": "Run multimodal analysis",
    "已有内容数据，可以拆解封面、视频结构、BGM 和视频生成资产包。": (
        "Content is ready. Break down covers, video structure and music, and build video asset packs."
    ),
    "去分析工作台": "Open Analysis",
    "快速入口": "Shortcuts",
    "添加对标账号": "Add benchmark account",
    "创建新账号决策": "New content decision",
}

ACCOUNTS_EN: dict[str, str] = {
    "管理对标账号、内容库存和数据完整度。": "Manage benchmark accounts, their content and data coverage.",
    "对已支持的平台执行真实采集、入库和报告导出。抖音暂不支持实时采集。": (
        "Collect from supported platforms, save the results and export a report. Douyin cannot be collected live yet."
    ),
    "平台": "Platform",
    "账号标识（逗号分隔）": "Account handles (comma-separated)",
    "YouTube: @MrBeast / UCxxxxxxx / 频道链接；小红书: 主页链接 / 小红书号": (
        "YouTube: @MrBeast / UCxxxxxxx / channel URL; Xiaohongshu: profile URL / ID"
    ),
    "报告输出目录": "Report folder",
    "执行采集": "Collect",
    "上传 .json 文件（油猴导出脚本或 yt-dlp 导出的 payload）直接导入，上限 50MB。导入完成后会生成中文导入报告，并在结果区提供查看和下载入口。": (
        "Upload a .json file (from the userscript or yt-dlp) to import it directly, up to 50 MB. "
        "An import report is generated and linked in the results area."
    ),
    "JSON 文件": "JSON file",
    "报告默认保存到": "Reports are saved to",
    "上传并导入": "Upload and import",
    "导入完成": "Import finished",
    "查看报告": "View report",
    "去报告中心": "Open Reports",
    "继续做新账号决策": "Continue to content decisions",
    "数据完整度": "Data coverage",
    "每条内容可具备的维度，后续按需扩展。": "What each content item can carry. More will be added as needed.",
    "有标题": "Title",
    "有封面": "Cover",
    "有视频": "Video",
    "有指标": "Metrics",
    "已多模态分析": "Multimodal analysis",
    "可生成资产包": "Asset pack ready",
    "账号库": "Accounts",
    "账号名称": "Account",
    "账号标识": "Handle",
    "操作": "Actions",
    "查看": "View",
    "暂无对标账号": "No benchmark accounts yet",
    "先添加或采集一个对标账号，后续才能进行采集和分析。": "Add or collect a benchmark account to start collecting and analysing.",
    "内容库": "Content",
    "内容 ID": "Content ID",
    "标题": "Title",
    "暂无内容数据": "No content yet",
    "账号已存在时，可以执行采集或 JSON 导入。": "Once an account exists, run a collection or a JSON import.",
}

ANALYSIS_EN: dict[str, str] = {
    "从对标内容中提取标题、封面、视频结构、音频和创作资产规律。": (
        "Find the patterns in benchmark titles, covers, video structure, audio and creative assets."
    ),
    "范式分析": "Pattern analysis",
    "对已导入内容的标题钩子 / 封面 / 标题结构进行范式提取，结果在范式查看页与创作者详情页查看。": (
        "Extract title-hook, cover and title-structure patterns from imported content. "
        "Results appear in the pattern viewer and on creator pages."
    ),
    "适合：快速查看某个账号的标题钩子、封面和标题结构范式。": "Use it to see one account’s title hooks, covers and title structures at a glance.",
    "选择账号": "Choose an account",
    "封面范式": "Cover patterns",
    "标题范式（LLM）": "Title patterns (LLM)",
    "运行范式分析": "Run pattern analysis",
    "查看范式结果": "View patterns",
    "多模态拆解": "Multimodal breakdown",
    "用配置好的多模态模型拆解封面、视频结构、音频风格与视频生成资产包（分镜 / BGM / 人物 / 口播 / 封面提示词 / 视频生成提示词 / 反向约束）。失败会记录为失败，绝不伪造成功。": (
        "Use the multimodal model to break down covers, video structure and audio, and build asset packs "
        "(storyboard, music, characters, voice-over, cover and video prompts, negative prompts). "
        "Failures are recorded as failures, never reported as success."
    ),
    "适合：拆解某个账号内容的视频结构、封面、音频和可复刻资产。": "Use it to break down an account’s video structure, covers, audio and reusable assets.",
    "分析数量（1-100）": "Items to analyse (1–100)",
    "按账号或垂类聚合封面语义模板，支持从已采集账号或对标分组批量运行。": (
        "Group cover templates by account or niche, in bulk from collected accounts or benchmark groups."
    ),
    "适合：沉淀账号级或垂类级封面模板库，供新账号决策和图片生成使用。": (
        "Use it to build cover template libraries per account or niche for content decisions and image generation."
    ),
    "分析范围": "Scope",
    "账号": "Account",
    "垂类": "Niche",
    "选择对标分组": "Choose benchmark groups",
    "垂类（scope=vertical 时必填）": "Niche (required for niche scope)",
    "每账号样本量": "Samples per account",
    "模板数量（1-10）": "Templates (1–10)",
    "纳入指标证据": "Include metric evidence",
    "跳过已分析账号": "Skip analysed accounts",
    "运行封面范式分析": "Run cover pattern analysis",
    "查看封面范式结果": "View cover patterns",
    "分析视图": "Views",
    "对标概览 / 标题范式 / 封面范式 / 视频结构 / 多模态拆解 / 差异机会": (
        "Benchmark overview / title patterns / cover patterns / video structure / multimodal breakdown / gaps"
    ),
    "多模态封面范式": "Multimodal cover patterns",
    "这里展示多模态模型沉淀的账号级/垂类级封面模板库、成功失败样本数和可用于图片生成的封面 Prompt。": (
        "Account- and niche-level cover templates from the multimodal model, with sample counts and cover prompts for image generation."
    ),
    "返回分析工作台": "Back to Analysis",
    "暂无封面范式": "No cover patterns yet",
    "请先在分析工作台运行封面范式分析。": "Run a cover pattern analysis on the Analysis page first.",
    "查看封面模板库、代表样本与封面生产提示词。": "Browse cover templates, example samples and cover prompts.",
    "暂无可用模板。": "No templates yet.",
    "互动指标仅作相关性参考，不代表封面因果贡献。": "Engagement metrics show correlation only, not the cover’s causal effect.",
    "模板库": "Templates",
    "代表样本": "Example samples",
    "封面 Prompt": "Cover prompt",
    "生产配方": "Production recipe",
    "有效封面样本不足，范式仅供参考。": "Too few usable cover samples; treat these patterns as a rough guide.",
    "范围": "Scope",
    "风险提示": "Caveats",
}

DECISIONS_EN: dict[str, str] = {
    "把对标证据转成定位、选题、日历、执行方案和视频资产包。": (
        "Turn benchmark evidence into positioning, topics, a calendar, execution briefs and asset packs."
    ),
    "新账号策略生成器": "New account plan",
    "基于已导入/采集的对标账号数据，为新账号生成选题机会池、30天内容日历和单条执行卡。可叠加 LLM 打磨与多模态证据。": (
        "From imported or collected benchmark data, generate topic opportunities, a 30-day calendar and per-post briefs. "
        "Optionally add LLM polish and multimodal evidence."
    ),
    "新账号名称": "Account name",
    "例如：AI效率观察": "e.g. AI Productivity Notes",
    "例如：AI工具、职场成长、生活方式": "e.g. AI tools, career growth, lifestyle",
    "目标人群": "Audience",
    "例如：想提升效率的知识工作者": "e.g. knowledge workers who want to save time",
    "内容目标": "Goal",
    "例如：30天验证3个选题方向": "e.g. validate 3 topic directions in 30 days",
    "账号人设/表达风格": "Persona / voice",
    "例如：理性、短句、强信息密度": "e.g. rational, short sentences, information-dense",
    "生产能力": "Capacity",
    "排除话题（逗号分隔）": "Excluded topics (comma-separated)",
    "选择对标账号": "Choose benchmark accounts",
    "用 LLM 打磨定位总结与标题（失败自动回退模板）": "Polish positioning and titles with the LLM (falls back to the template on failure)",
    "生成新账号决策": "Generate plan",
    "结果视图 · 最近决策": "Recent plans",
    "机会评分 / 30 天日历 / 执行方案 / 证据 / 视频资产包 —— 点击查看结构化详情与下载报告。": (
        "Opportunity scores, 30-day calendar, execution briefs, evidence and asset packs. Open a plan for details and the report."
    ),
    "新建计划": "New plan",
    "生成时间": "Generated",
    "增强": "Polish",
    "模板": "Template",
    "加载更多": "Load more",
    "加载中…": "Loading…",
    "还没有决策记录，先用下方表单生成一份。": "No plans yet. Use the form below to generate one.",
    "加载失败": "Failed to load",
    "内容决策": "Content decisions",
    "新账号决策记录": "Content decision runs",
    "每次生成的选题机会池 / 30天日历 / 执行卡都会留存为一条 run。点击进入查看结构化详情与下载报告。": (
        "Each generated topic pool, 30-day calendar and brief set is saved as a run. Open one for details and the report."
    ),
    "最近决策": "Recent plans",
    "内容决策记录": "Content decision",
    "内容决策详情": "Content decision",
    "选题得分": "Topic scores",
    "选题机会池": "Topic opportunities",
    "支柱": "Pillar",
    "得分": "Score",
    "评分明细": "Score breakdown",
    "推荐理由": "Why",
    "30天内容日历": "30-day calendar",
    "单条执行卡": "Execution briefs",
    "报告正文（Markdown）": "Report (Markdown)",
    "展开": "Expand",
    "LLM 打磨": "LLM-polished",
    "无日历": "No calendar",
    "钩子": "Hook",
    "封面方向": "Cover direction",
    "标题选项": "Title options",
    "结构": "Structure",
    "对标参考": "Benchmark references",
    "避免照抄": "Do not copy",
    "无执行卡": "No briefs",
    "报告加载失败": "Could not load the report",
}

DETAILS_EN: dict[str, str] = {
    "创作者详情": "Creator",
    "标题钩子范式分布": "Title hook patterns",
    "高赞内容 Top 20": "Top 20 by likes",
    "点赞": "Likes",
    "评论": "Comments",
    "播放": "Views",
    "范式快链": "Pattern links",
    "查看 hook 范式": "View hook patterns",
    "查看 cover 范式": "View cover patterns",
    "查看 title 范式": "View title patterns",
    "万": "×10k",
    "未知": "Unknown",
    "钩子类型": "Hook type",
    "主导钩子": "Leading hook",
    "尚未运行 hook 范式，可在范式页运行。": "Hook patterns have not been run yet. Run them from the pattern viewer.",
    "暂无内容": "No content",
    "内容条目详情": "Content item",
    "互动指标趋势": "Engagement over time",
    "每次导入写入一条快照，趋势线展示点赞/评论/播放随时间变化。": "Each import adds a snapshot; the lines show likes, comments and views over time.",
    "封面特征": "Cover features",
    "展开 JSON": "Show JSON",
    "主色": "Main colour",
    "宽高比": "Aspect ratio",
    "亮度": "Brightness",
    "饱和度": "Saturation",
    "人脸": "Face",
    "有": "Yes",
    "未运行封面范式（封面特征在范式分析后写入）。": "Cover patterns have not been run (cover features are saved after pattern analysis).",
    "创作者范式查看器": "Pattern viewer",
    "选择创作者与范式类型，查看已持久化的分析结果；或直接运行一次新的范式分析。": (
        "Pick a creator and pattern type to view saved results, or run a new analysis."
    ),
    "选择与运行": "Choose and run",
    "范式类型": "Pattern type",
    "hook（标题钩子）": "hook (title hooks)",
    "cover（封面）": "cover",
    "title（标题结构）": "title (structure)",
    "compare（跨账号对比）": "compare (across accounts)",
    "查看结果": "View results",
    "最近分析过的创作者": "Recently analysed creators",
    "结果": "Results",
    "选择创作者与范式类型后查看。": "Pick a creator and pattern type to see results.",
    "暂无创作者，先导入数据": "No creators yet. Import data first",
    "还没有范式记录": "No pattern records yet",
    "请先选择创作者。": "Choose a creator first.",
    "范式": "Pattern",
    "频率": "Frequency",
    "为什么有效": "Why it works",
    "案例": "Examples",
    "无范式": "No patterns",
    "宽高比均值": "Mean aspect ratio",
    "亮度均值": "Mean brightness",
    "饱和度均值": "Mean saturation",
    "运行中…": "Running…",
    "创作者不存在。": "Creator not found.",
    "内容条目不存在。": "Content item not found.",
    "内容决策记录不存在。": "Content decision not found.",
    "该记录未关联报告文件。": "This run has no report file.",
    "报告文件不存在。": "Report file not found.",
    "报告不存在。": "Report not found.",
    "封面范式不存在。": "Cover pattern not found.",
    "本地视频分析不存在。": "Video breakdown not found.",
}

VIDEO_EN: dict[str, str] = {
    "从本地视频中提取可复用的内容结构、视觉语言和视频生成资产。": "Extract reusable structure, visual language and generation assets from local videos.",
    "上传浏览器插件下载的视频，用多模态模型拆解钩子、分镜、画面风格、BGM、留存设计和可复刻 Prompt。仅用于结构改编，不用于照搬原视频。": (
        "Upload a video saved by the browser extension. The multimodal model breaks down the hook, shots, look, music, "
        "retention design and reusable prompts. For adapting structure only, not copying the video."
    ),
    "上传视频": "Upload video",
    "本地视频": "Local video",
    "视频标题": "Video title",
    "默认使用文件名": "Defaults to the file name",
    "来源平台": "Source platform",
    "分析模式": "Mode",
    "完整分析": "Full analysis",
    "结构拆解": "Structure only",
    "创作复刻": "Creative adaptation",
    "max（更慢、更贵）": "max (slower, more expensive)",
    "标签": "Tags",
    "电影感": "cinematic",
    "团队亮相": "team intro",
    "AI短剧": "AI short drama",
    "备注": "Notes",
    "这个视频为什么值得分析？": "Why is this video worth analysing?",
    "生成分镜 / BGM / 人物 / 视频 Prompt": "Generate storyboard / music / character / video prompts",
    "保留本地视频副本": "Keep a local copy",
    "执行视频拆解": "Run breakdown",
    "结果区": "Results",
    "完成后可查看报告、复制 Prompt，并在下一阶段保存为视频资产包。": (
        "When it finishes you can view the report, copy prompts and save them as an asset pack."
    ),
    "复制 Prompt": "Copy prompt",
    "用于结构改编，不用于照搬原视频。禁止复制真人脸、声音、水印、logo、房间、服装或完整镜头序列。": (
        "For adapting structure, not copying. Do not reuse real faces, voices, watermarks, logos, rooms, outfits or full shot sequences."
    ),
    "历史记录": "History",
    "把分析和决策结果转成可复制、可改编、可导出的创作资产。": "Turn analysis and decisions into creative assets you can copy, adapt and export.",
    "复刻策略摘要": "Adaptation summary",
    "暂无摘要。": "No summary yet.",
    "借鉴结构，不复制真人脸、声音、水印、logo、原始文案和镜头序列。": (
        "Borrow the structure; never copy real faces, voices, watermarks, logos, original copy or shot sequences."
    ),
    "分镜时间线": "Storyboard timeline",
    "封面生产方案": "Cover plan",
    "BGM/声音方案": "Music and sound plan",
    "人物/出镜人设": "Characters and on-screen persona",
    "把本地视频拆解、多模态分析或新账号决策结果，整理成可以复制到视频生成工具里的分镜、封面、BGM、人物和提示词资产。": (
        "Collect storyboards, covers, music, characters and prompts from video breakdowns, multimodal analysis "
        "and content decisions, ready to paste into a video generator."
    ),
    "还没有视频资产包": "No asset packs yet",
    "你可以先上传本地视频做拆解，或在分析工作台运行多模态拆解，也可以从新账号决策生成执行卡。": (
        "Upload a local video for a breakdown, run a multimodal breakdown on Analysis, or generate briefs from a content decision."
    ),
    "去本地视频拆解": "Open Video breakdown",
    "去新账号决策": "Open Content decisions",
    "analysis_mode 必须是 full、structure 或 creative。": "analysis_mode must be full, structure or creative.",
    "media_resolution 必须是 default 或 max。": "media_resolution must be default or max.",
    "fps 必须在 0.1 到 10 之间。": "fps must be between 0.1 and 10.",
}

REPORTS_EN: dict[str, str] = {
    "查看、预览和下载历史报告。": "View, preview and download past reports.",
    "大小": "Size",
    "文件名": "File name",
    "删除": "Delete",
    "暂无报告": "No reports yet",
    "运行任务后，报告会出现在这里。": "Reports appear here after you run a task.",
    "按 benchmark 分组驱动每日采集、入库与报告导出。": "Collect, save and report on each benchmark group daily.",
    "执行每日对标任务": "Run daily job",
}

MODEL_SETTINGS_EN: dict[str, str] = {
    "配置文本模型、多模态模型、分析策略和使用范围。": "Configure the text and multimodal models and how they are used.",
    "文本模型": "Text model",
    "OpenAI-compatible 文本模型，用于标题范式归纳与决策定位打磨。": "OpenAI-compatible text model for title patterns and polishing content decisions.",
    "模型名称": "Model name",
    "留空则保留已有 Key": "Leave blank to keep the current key",
    "启用文本模型": "Enable text model",
    "保存文本模型": "Save text model",
    "多模态模型": "Multimodal model",
    "用于封面、视频结构、音频风格与视频生成资产包。默认 mimo-v2.5。": "Used for cover, video structure and audio analysis and asset packs. Defaults to mimo-v2.5.",
    "最大视频秒数": "Max video seconds",
    "最大抽帧数": "Max sampled frames",
    "分析音频/BGM": "Analyse audio / music",
    "输出视频生成资产包": "Output a video asset pack",
    "启用多模态模型": "Enable multimodal model",
    "保存多模态模型": "Save multimodal model",
    "API Key：已配置": "API key: set",
    "API Key：未配置": "API key: not set",
    "保存失败": "Save failed",
    "保存成功": "Saved",
    "模型设置暂时无法保存：当前有长时间任务正在写入数据库，请等待任务进入下一状态后重试。": (
        "Settings cannot be saved right now: a long task is writing to the database. Try again when it moves to its next stage."
    ),
    # advanced inputs
    "scope=vertical 时必填": "required for niche scope",
    "仅排查时使用，会同步到 creator_id": "For troubleshooting only; syncs to creator_id",
    "仅排查时使用，会同步到 creator_ids": "For troubleshooting only; syncs to creator_ids",
    "仅排查时使用，会同步到 benchmark_creator_ids": "For troubleshooting only; syncs to benchmark_creator_ids",
    "例如 1,2，会同步到 benchmark_group_ids": "e.g. 1,2; syncs to benchmark_group_ids",
    "电影感, 团队亮相, AI短剧": "cinematic, team intro, AI short drama",
}

PAGES_EN: dict[str, str] = {
    **MODEL_SETTINGS_EN,
    **SHELL_EXTRA_EN,
    **OVERVIEW_EN,
    **ACCOUNTS_EN,
    **ANALYSIS_EN,
    **DECISIONS_EN,
    **DETAILS_EN,
    **VIDEO_EN,
    **REPORTS_EN,
}
