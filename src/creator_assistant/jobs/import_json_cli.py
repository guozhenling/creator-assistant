import argparse
import json
from pathlib import Path

from creator_assistant.jobs.import_json import main as run_import_json


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Import external JSON payloads into the intelligence pipeline.")
    parser.add_argument("import_path", type=Path)
    parser.add_argument("--report-dir", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    summary = run_import_json(
        import_path=args.import_path,
        report_dir=args.report_dir,
    )
    print(json.dumps(summary, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
