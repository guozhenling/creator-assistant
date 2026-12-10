import argparse
import json
from pathlib import Path

from creator_assistant.jobs.daily import main as run_daily_job


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the fixture-backed daily intelligence job.")
    parser.add_argument("--config-path", type=Path, default=None)
    parser.add_argument("--report-dir", type=Path, default=None)
    parser.add_argument("--platform", action="append", dest="platforms")
    parser.add_argument("--benchmark-group-id", action="append", type=int, dest="benchmark_group_ids")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    summary = run_daily_job(
        config_path=args.config_path,
        platforms=args.platforms,
        benchmark_group_ids=args.benchmark_group_ids,
        report_dir=args.report_dir,
    )
    print(json.dumps(summary, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
