"""Layer B — creator 范式分析 agents.

Each paradigm agent is a pure function taking normalized content items (+ creator)
and returning structured paradigm data. The orchestrator persists results into
``creator_paradigms`` (one row per (creator, paradigm_type, run)).

Paradigm coverage (v1):
- hook:    title opening structure (rule-based; "title hook", not video hook —
           upgrades to real video hook once ASR is wired)
- cover:   local PIL image features from cover_url (no VLM)
- title:   LLM归纳高赞标题结构范式 (depends on creator_assistant.llm.client)
- compare: cross-creator stats by topic (depends on the three above)

Video design paradigm is deferred (needs video download + ASR, not in v1).
"""
