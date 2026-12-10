"""Server-rendered page modules for the workbench App Shell.

Each module owns one destination and exposes a ``render_*_page(payload)``
function that returns the page-specific ``body_html`` (the App Shell wraps it).
Routes in ``api/routes.py`` call these and pass the shared dashboard payload.

The legacy single-file detail pages (creator / content-item / content-decision
list+detail / paradigm viewer) live in ``detail_pages`` and keep their own
``_page_common`` rendering — they predate the App Shell and are not part of
the redesign, but remain reachable from the nav and from cross-links.
"""

from creator_assistant.api.pages.detail_pages import (
    render_content_decision_detail_page,
    render_content_item_detail_page,
    render_creator_detail_page,
    render_paradigm_view_page,
)

__all__ = [
    "render_content_decision_detail_page",
    "render_content_item_detail_page",
    "render_creator_detail_page",
    "render_paradigm_view_page",
]
