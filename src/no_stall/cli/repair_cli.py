from __future__ import annotations

import argparse
import json
import shlex
from pathlib import Path
from typing import Any

from no_stall.repair.engine import RepairEngine


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="NoStall CLI repair engine")
    subparsers = parser.add_subparsers(dest="subcommand")

    repair_parser = subparsers.add_parser("repair", help="Run a registered repair strategy")
    repair_parser.add_argument("error_type", help="Registered error type, e.g. missing_pytest")
    repair_parser.add_argument("--error-output", default="")
    repair_parser.add_argument("--cwd", default="")
    repair_parser.add_argument("--command", default="")
    repair_parser.add_argument("--input-path", default="")
    repair_parser.add_argument("--dry-run", action="store_true")
    repair_parser.add_argument("--fallback", action=argparse.BooleanOptionalAction, default=True)
    repair_parser.add_argument("--success-threshold", type=float, default=0.8)
    repair_parser.add_argument("--json", action="store_true", dest="as_json")
    repair_parser.add_argument("--no-markdown-log", action="store_true")
    repair_parser.add_argument("--log-dir", default="")
    return parser


def run_repair_from_args(
    args: argparse.Namespace,
    engine: RepairEngine | None = None,
) -> dict[str, Any]:
    command = shlex.split(args.command, posix=False) if args.command else []
    cwd = Path(args.cwd).resolve() if args.cwd else None
    engine = engine or RepairEngine()
    return engine.repair(
        args.error_type,
        args.error_output,
        cwd=cwd,
        command=command,
        input_path=args.input_path,
        dry_run=bool(args.dry_run),
        fallback_enabled=bool(args.fallback),
        success_threshold=float(args.success_threshold),
    )


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.subcommand != "repair":
        parser.print_help()
        return 2

    engine = RepairEngine()
    result = run_repair_from_args(args, engine=engine)
    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    else:
        markdown_path = ""
        if not args.no_markdown_log:
            log_dir = Path(args.log_dir).resolve() if args.log_dir else None
            markdown_path = str(engine.write_markdown_report(result, log_dir=log_dir))
        engine.print_repair_result(result, markdown_path=markdown_path)
        if result.get("error"):
            print(f"error: {result['error']}")
    return 0 if result.get("success") else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
