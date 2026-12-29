"""Local command-line interface; no network, telemetry or message bodies."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from .engine import Report, audit
from .models import Dataset, InputError, parse_timestamp, format_timestamp


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise InputError("JSON object contains duplicate keys")
        result[key] = value
    return result


def _table(report: Report) -> str:
    lines = [f"Audit as of {format_timestamp(report.as_of)}",
             f"Open: {len(report.findings)} | Overdue: {report.overdue_count}"]
    for item in report.findings:
        lines.append(
            f"{item.status.upper():8} {item.kind:17} "
            f"due={format_timestamp(item.due_at)} "
            f"thread={json.dumps(item.thread_id, ensure_ascii=True)} "
            f"ref={json.dumps(item.reference_id, ensure_ascii=True)} "
            f"count={item.pending_count}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="followup-audit",
        description="Find unresolved replies and explicit commitments in local metadata.",
    )
    parser.add_argument("input", help="Path to a v1 dataset JSON file; use - for stdin")
    parser.add_argument("--as-of", help="ISO 8601 timestamp with UTC offset (default: now)")
    parser.add_argument("--reply-hours", type=float, default=24,
                        help="Elapsed hours before a reply is overdue (default: 24)")
    parser.add_argument("--format", choices=("json", "table"), default="table")
    parser.add_argument("--only-overdue", action="store_true")
    parser.add_argument("--fail-on-overdue", action="store_true",
                        help="Exit with code 3 if any overdue item exists")
    args = parser.parse_args(argv)
    try:
        raw = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
        dataset = Dataset.from_dict(json.loads(raw, object_pairs_hook=_unique_pairs))
        as_of = (parse_timestamp(args.as_of, "as_of") if args.as_of
                 else datetime.now(timezone.utc))
        report = audit(dataset, as_of=as_of, reply_hours=args.reply_hours,
                       only_overdue=args.only_overdue)
    except (OSError, UnicodeError, json.JSONDecodeError, InputError) as exc:
        # Never echo input data or filenames from parsing failures.
        reason = str(exc) if isinstance(exc, InputError) else "could not read or parse dataset JSON"
        print(f"followup-audit: {reason}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=True))
    else:
        print(_table(report))
    return 3 if args.fail_on_overdue and report.overdue_count else 0
