"""Pipeline: tie extract, transform, and load together for one run."""

import os
from datetime import datetime, timezone

from . import load as store
from .extract import SUPPORTED_EXTENSIONS, extract_file, record_to_json
from .transform import clean_row, dedupe_key


def collect_inputs(paths):
    """Expand files and directories into a sorted list of input files."""
    files = []
    for path in paths:
        if os.path.isdir(path):
            for name in sorted(os.listdir(path)):
                full = os.path.join(path, name)
                _, ext = os.path.splitext(name)
                if os.path.isfile(full) and ext.lower() in SUPPORTED_EXTENSIONS:
                    files.append(full)
        elif os.path.isfile(path):
            files.append(path)
        else:
            raise FileNotFoundError(f"no such file or directory: {path}")
    if not files:
        raise ValueError("no CSV or XLSX input files found")
    return files


def run_pipeline(input_paths, db_path, mode="append", export_path=None):
    """Run the full ETL over the given files and return the report dict.

    mode "append" adds a run to the existing database; mode "replace"
    wipes it first. Returns a dict with per file counts, per reason
    counts, per trade totals, the run id, and the overall totals.
    """
    if mode not in {"append", "replace"}:
        raise ValueError(f"mode must be append or replace, got: {mode}")
    files = collect_inputs(input_paths)
    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    connection = store.connect(db_path)
    try:
        if mode == "replace":
            store.reset(connection)
        seen = set()
        items = []
        rejected = []
        per_file = []
        reason_counts = {}
        warning_count = 0
        for path in files:
            records, _ = extract_file(path)
            loaded = 0
            rejected_here = 0
            duplicates = 0
            for record in records:
                item, reason, warnings = clean_row(record)
                if reason is not None:
                    rejected.append({
                        "source_file": record["source_file"],
                        "source_row": record["source_row"],
                        "reason": reason,
                        "raw_json": record_to_json(record),
                    })
                    reason_counts[reason] = reason_counts.get(reason, 0) + 1
                    rejected_here += 1
                    continue
                key = dedupe_key(item)
                if key in seen:
                    duplicates += 1
                    continue
                seen.add(key)
                warning_count += len(warnings)
                items.append(item)
                loaded += 1
            per_file.append({
                "file": os.path.basename(path),
                "rows_read": len(records),
                "loaded": loaded,
                "rejected": rejected_here,
                "duplicates": duplicates,
            })
        total_value = round(sum(item["amount"] for item in items), 2)
        trade_totals = {}
        for item in items:
            trade = trade_totals.setdefault(item["trade"], {"items": 0, "value": 0.0})
            trade["items"] += 1
            trade["value"] = round(trade["value"] + item["amount"], 2)
        summary = {
            "started_at": started_at,
            "input_files": [os.path.basename(path) for path in files],
            "rows_read": sum(entry["rows_read"] for entry in per_file),
            "rows_loaded": len(items),
            "rows_rejected": len(rejected),
            "rows_duplicate": sum(entry["duplicates"] for entry in per_file),
            "total_value": total_value,
            "mode": mode,
        }
        run_id = store.create_run(connection, summary)
        store.insert_items(connection, run_id, items)
        store.insert_rejected(connection, run_id, rejected)
        connection.commit()
        report = dict(summary)
        report.update({
            "run_id": run_id,
            "db_path": db_path,
            "per_file": per_file,
            "reasons": [
                {"reason": reason, "count": count}
                for reason, count in sorted(
                    reason_counts.items(), key=lambda pair: -pair[1]
                )
            ],
            "trades": [
                {"trade": trade, "items": data["items"], "value": data["value"]}
                for trade, data in sorted(
                    trade_totals.items(), key=lambda pair: -pair[1]["value"]
                )
            ],
            "warnings": warning_count,
        })
    finally:
        connection.close()
    if export_path:
        connection = store.connect(db_path)
        try:
            exported = store.export_clean(connection, export_path, run_id)
        finally:
            connection.close()
        report["export_path"] = export_path
        report["exported_rows"] = exported
    return report
