"""Load: store cleaned items and rejected rows in SQLite.

Three tables. `runs` logs one row per pipeline run, so the report can
say what happened and when. `boq_items` holds the clean items, each
with its source file and row number for traceability. `rejected_rows`
is the quarantine table: every rejected row is kept with its reason
and its raw cells as JSON, so nothing is silently thrown away.
"""

import json
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    input_files TEXT NOT NULL,
    rows_read INTEGER NOT NULL,
    rows_loaded INTEGER NOT NULL,
    rows_rejected INTEGER NOT NULL,
    rows_duplicate INTEGER NOT NULL,
    total_value REAL NOT NULL,
    mode TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS boq_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    item_no TEXT,
    description TEXT NOT NULL,
    trade TEXT NOT NULL,
    unit TEXT NOT NULL,
    quantity REAL NOT NULL,
    rate REAL NOT NULL,
    amount REAL NOT NULL,
    source_file TEXT NOT NULL,
    source_row INTEGER,
    warnings TEXT NOT NULL DEFAULT '[]',
    FOREIGN KEY (run_id) REFERENCES runs (id)
);
CREATE TABLE IF NOT EXISTS rejected_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    source_file TEXT NOT NULL,
    source_row INTEGER,
    reason TEXT NOT NULL,
    raw_json TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES runs (id)
);
"""


def connect(db_path):
    """Open the database and make sure the three tables exist."""
    connection = sqlite3.connect(db_path)
    connection.executescript(SCHEMA)
    connection.commit()
    return connection


def reset(connection):
    """Drop all three tables and recreate them. Used for replace mode."""
    connection.executescript(
        "DROP TABLE IF EXISTS rejected_rows;"
        "DROP TABLE IF EXISTS boq_items;"
        "DROP TABLE IF EXISTS runs;"
    )
    connection.executescript(SCHEMA)
    connection.commit()


def create_run(connection, summary):
    """Insert the run log row and return its id."""
    cursor = connection.execute(
        "INSERT INTO runs (started_at, input_files, rows_read, rows_loaded,"
        " rows_rejected, rows_duplicate, total_value, mode)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            summary["started_at"],
            json.dumps(summary["input_files"]),
            summary["rows_read"],
            summary["rows_loaded"],
            summary["rows_rejected"],
            summary["rows_duplicate"],
            summary["total_value"],
            summary["mode"],
        ),
    )
    return cursor.lastrowid


def insert_items(connection, run_id, items):
    """Insert cleaned items for one run."""
    connection.executemany(
        "INSERT INTO boq_items (run_id, item_no, description, trade, unit,"
        " quantity, rate, amount, source_file, source_row, warnings)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                run_id,
                item["item_no"],
                item["description"],
                item["trade"],
                item["unit"],
                item["quantity"],
                item["rate"],
                item["amount"],
                item["source_file"],
                item["source_row"],
                json.dumps(item.get("warnings", [])),
            )
            for item in items
        ],
    )


def insert_rejected(connection, run_id, rejected):
    """Insert quarantined rows for one run."""
    connection.executemany(
        "INSERT INTO rejected_rows (run_id, source_file, source_row,"
        " reason, raw_json) VALUES (?, ?, ?, ?, ?)",
        [
            (
                run_id,
                row["source_file"],
                row["source_row"],
                row["reason"],
                row["raw_json"],
            )
            for row in rejected
        ],
    )


def latest_run_id(connection):
    """Return the id of the most recent run, or None if the db is empty."""
    row = connection.execute("SELECT MAX(id) FROM runs").fetchone()
    return row[0] if row else None


def get_summary(connection, run_id=None):
    """Summarise a run: totals, per trade value, and per reason counts."""
    if run_id is None:
        run_id = latest_run_id(connection)
    if run_id is None:
        return None
    run = connection.execute(
        "SELECT started_at, input_files, rows_read, rows_loaded,"
        " rows_rejected, rows_duplicate, total_value, mode"
        " FROM runs WHERE id = ?",
        (run_id,),
    ).fetchone()
    if run is None:
        return None
    trades = connection.execute(
        "SELECT trade, COUNT(*), SUM(amount) FROM boq_items"
        " WHERE run_id = ? GROUP BY trade ORDER BY SUM(amount) DESC",
        (run_id,),
    ).fetchall()
    reasons = connection.execute(
        "SELECT reason, COUNT(*) FROM rejected_rows"
        " WHERE run_id = ? GROUP BY reason ORDER BY COUNT(*) DESC",
        (run_id,),
    ).fetchall()
    warning_rows = connection.execute(
        "SELECT warnings FROM boq_items WHERE run_id = ?", (run_id,)
    ).fetchall()
    warnings = sum(len(json.loads(row[0])) for row in warning_rows)
    return {
        "run_id": run_id,
        "started_at": run[0],
        "input_files": json.loads(run[1]),
        "rows_read": run[2],
        "rows_loaded": run[3],
        "rows_rejected": run[4],
        "rows_duplicate": run[5],
        "total_value": run[6],
        "mode": run[7],
        "warnings": warnings,
        "trades": [
            {"trade": name, "items": count, "value": value}
            for name, count, value in trades
        ],
        "reasons": [
            {"reason": reason, "count": count} for reason, count in reasons
        ],
    }


def export_clean(connection, out_path, run_id=None):
    """Write the clean items of a run to CSV. Returns the row count."""
    import csv

    if run_id is None:
        run_id = latest_run_id(connection)
    rows = connection.execute(
        "SELECT item_no, description, trade, unit, quantity, rate, amount,"
        " source_file, source_row FROM boq_items"
        " WHERE run_id = ? ORDER BY id",
        (run_id,),
    ).fetchall()
    with open(out_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "item_no", "description", "trade", "unit", "quantity",
            "rate", "amount", "source_file", "source_row",
        ])
        writer.writerows(rows)
    return len(rows)
