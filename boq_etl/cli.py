"""Command line interface for the BOQ ETL pipeline.

Exit codes: 0 means the run finished and loaded at least one row,
2 means it ran but loaded nothing, 3 means an error (missing file,
unreadable header, bad mode, and the like).
"""

import argparse
import sys

from . import load as store
from .pipeline import run_pipeline
from .report import render_markdown, render_text


def build_parser():
    parser = argparse.ArgumentParser(
        prog="boq-etl",
        description="Clean messy BOQ spreadsheets and load them into SQLite.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="extract, clean, and load input files")
    run.add_argument("inputs", nargs="+", help="CSV or XLSX files, or directories")
    run.add_argument("--db", required=True, help="SQLite database path")
    run.add_argument(
        "--mode", choices=["append", "replace"], default="append",
        help="append a run to the database, or wipe it first (default: append)",
    )
    run.add_argument("--export", help="also write the clean items to this CSV")
    run.add_argument("--report", help="also write the Markdown report to this file")
    run.add_argument("--markdown", action="store_true", help="print Markdown, not text")

    summary = sub.add_parser("summary", help="summarise the latest run in a database")
    summary.add_argument("--db", required=True, help="SQLite database path")
    summary.add_argument("--run-id", type=int, help="run to summarise (default: latest)")

    export = sub.add_parser("export", help="export clean items from a run to CSV")
    export.add_argument("--db", required=True, help="SQLite database path")
    export.add_argument("--out", required=True, help="CSV file to write")
    export.add_argument("--run-id", type=int, help="run to export (default: latest)")

    return parser


def _fail(message):
    print(f"error: {message}", file=sys.stderr)
    return 3


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "run":
            report = run_pipeline(
                args.inputs, args.db, mode=args.mode, export_path=args.export,
            )
            text = render_markdown(report) if args.markdown else render_text(report)
            print(text)
            if args.report:
                with open(args.report, "w", encoding="utf-8") as handle:
                    handle.write(render_markdown(report))
            return 0 if report["rows_loaded"] > 0 else 2
        if args.command == "summary":
            connection = store.connect(args.db)
            try:
                summary = store.get_summary(connection, args.run_id)
            finally:
                connection.close()
            if summary is None:
                return _fail("no runs found in the database")
            report = {
                "run_id": summary["run_id"],
                "started_at": summary["started_at"],
                "mode": summary["mode"],
                "input_files": summary["input_files"],
                "rows_read": summary["rows_read"],
                "rows_loaded": summary["rows_loaded"],
                "rows_rejected": summary["rows_rejected"],
                "rows_duplicate": summary["rows_duplicate"],
                "total_value": summary["total_value"],
                "per_file": [],
                "trades": summary["trades"],
                "reasons": summary["reasons"],
                "warnings": summary["warnings"],
            }
            print(render_text(report))
            return 0
        if args.command == "export":
            connection = store.connect(args.db)
            try:
                count = store.export_clean(connection, args.out, args.run_id)
            finally:
                connection.close()
            print(f"exported {count} rows to {args.out}")
            return 0
    except (FileNotFoundError, ValueError, OSError) as error:
        return _fail(str(error))
    return _fail("unknown command")


if __name__ == "__main__":
    raise SystemExit(main())
