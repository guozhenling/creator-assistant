"""New Account Content Decision System — public API surface.

Layers:
- schemas:    domain types (brief, evidence, opportunities, calendar, briefs, result).
- evidence:   loads benchmark content + latest metrics + paradigm hints from the DB.
- scoring:    deterministic topic opportunity scoring.
- planner:    assembles pillars / opportunities / 30-day calendar / execution briefs.
- reporting:  renders a Markdown decision report.
"""

from creator_assistant.content_decision.schemas import (
    BenchmarkEvidenceItem,
    ContentCalendarDraft,
    ContentDecisionResult,
    ExecutionBriefDraft,
    NewAccountBrief,
    TopicOpportunityDraft,
)

__all__ = [
    "BenchmarkEvidenceItem",
    "ContentCalendarDraft",
    "ContentDecisionResult",
    "ExecutionBriefDraft",
    "NewAccountBrief",
    "TopicOpportunityDraft",
]
