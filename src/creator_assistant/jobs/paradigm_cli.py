"""Run paradigm analysis for a creator. CLI entry point for ``ca-run-paradigms``.

Usage: ca-run-paradigms --platform douyin --creator-id <creator_id> --nickname <name>

Loads a creator's content items from the DB, runs hook/cover/title paradigms via
the orchestrator, and persists results to the ``creator_paradigms`` table.
Writes a structured JSON summary to the report dir.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from creator_assistant.agents.paradigm.paradigm_orchestrator import analyze_creator_paradigms
from creator_assistant.config import Settings, get_default_reports_dir
from creator_assistant.db.repositories import list_creators, load_paradigm_items
from creator_assistant.db.session import session_scope
from creator_assistant.llm import client as llm_client


def _load_items(session, *, platform: str, creator_id: str, limit: int) -> list[dict[str, Any]]:
    """Load persisted content + latest metrics, shaped for the orchestrator.

    Delegates to ``load_paradigm_items`` which joins the latest MetricSnapshot per
    content item so the title paradigm can rank by real like_count.
    """
    return load_paradigm_items(session, platform=platform, creator_id=creator_id, limit=limit)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run paradigm analysis (hook/cover/title) for a creator and persist results.",
    )
    parser.add_argument(
        "--platform",
        required=True,
        choices=["douyin", "xiaohongshu", "youtube"],
        help="Platform identifier.",
    )
    parser.add_argument(
        "--creator-id",
        required=True,
        help="Creator external_id (sec_uid for Douyin).",
    )
    parser.add_argument(
        "--nickname",
        default=None,
        help="Creator nickname (defaults to DB value if present).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=500,
        help="Max content items to load (default 500).",
    )
    parser.add_argument(
        "--no-cover",
        action="store_true",
        help="Skip cover paradigm (avoids network cover fetches).",
    )
    parser.add_argument(
        "--no-title",
        action="store_true",
        help="Skip title paradigm (avoids LLM call).",
    )
    parser.add_argument(
        "--report-dir",
        type=Path,
        default=None,
        help="Directory for summary JSON (default ./work/reports, or $REPORT_DIR).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = Settings()

    with session_scope(settings.database_url) as session:
        # Resolve nickname from DB if not provided
        nickname = args.nickname
        if not nickname:
            creators = list_creators(session, platform=args.platform, limit=500)
            match = next((c for c in creators if c.creator_id == args.creator_id), None)
            nickname = match.nickname if match else "(unknown)"

        items = _load_items(
            session,
            platform=args.platform,
            creator_id=args.creator_id,
            limit=args.limit,
        )

        # chat_fn resolves the real LLM client at call time via the module attribute
        # so tests can monkeypatch llm_client.chat_json and have it take effect here.
        # --no-title short-circuits (None) before any network call.
        chat_fn = None if args.no_title else llm_client.chat_json

        results = analyze_creator_paradigms(
            session,
            platform=args.platform,
            creator_id=args.creator_id,
            nickname=nickname,
            items=items,
            run_cover=not args.no_cover,
            run_title=not args.no_title,
            chat_fn=chat_fn,
        )
        results["loaded_content_count"] = len(items)

    # Write summary JSON
    report_dir = args.report_dir or get_default_reports_dir()
    report_dir.mkdir(parents=True, exist_ok=True)
    summary_path = report_dir / f"paradigm_summary_{args.platform}_{args.creator_id[:8]}.json"
    summary_path.write_text(
        json.dumps(results, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )

    print(f"Paradigm analysis complete for {nickname} ({args.creator_id})")
    print(f"  loaded content items: {len(items)}")
    if "hook" in results:
        print(f"  hook dominant: {results['hook'].get('dominant_type')}")
    if "cover" in results:
        print(f"  cover analyzed: {results.get('cover_features_count')}")
    if "title" in results:
        title = results["title"]
        if title.get("skipped"):
            print(f"  title skipped: {title.get('reason')}")
        else:
            print(f"  title paradigms: {len(title.get('paradigms') or [])}")
    print(f"  summary written to: {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
