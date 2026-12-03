"""Tests for the full pipeline over the three sample files.

The expected numbers below come from the demo run and are pinned on
purpose: if the generator or the cleaning rules change, these fail
first and say so.
"""

import csv
import json
import sqlite3

import pytest

from boq_etl import load as store
from boq_etl.pipeline import collect_inputs, run_pipeline

DATA = ["data/messy_a.csv", "data/messy_b.csv", "data/messy_c.xlsx"]


def test_full_run_counts(tmp_path):
    db = str(tmp_path / "boq.db")
    report = run_pipeline(DATA, db, mode="replace")
    assert report["rows_read"] == 114
    assert report["rows_loaded"] == 105
    assert report["rows_rejected"] == 6
    assert report["rows_duplicate"] == 3
    assert report["warnings"] == 2
    assert report["total_value"] == 4076513.38
    assert report["run_id"] == 1


def test_full_run_per_file_counts(tmp_path):
    db = str(tmp_path / "boq.db")
    report = run_pipeline(DATA, db, mode="replace")
    per_file = {entry["file"]: entry for entry in report["per_file"]}
    assert per_file["messy_a.csv"] == {
        "file": "messy_a.csv", "rows_read": 41,
        "loaded": 40, "rejected": 1, "duplicates": 0,
    }
    assert per_file["messy_b.csv"] == {
        "file": "messy_b.csv", "rows_read": 42,
        "loaded": 35, "rejected": 5, "duplicates": 2,
    }
    assert per_file["messy_c.xlsx"] == {
        "file": "messy_c.xlsx", "rows_read": 31,
        "loaded": 30, "rejected": 0, "duplicates": 1,
    }


def test_full_run_trade_totals(tmp_path):
    db = str(tmp_path / "boq.db")
    report = run_pipeline(DATA, db, mode="replace")
    trades = {entry["trade"]: entry for entry in report["trades"]}
    assert trades["Concrete"]["items"] == 15
    assert trades["Reinforcement"]["items"] == 20
    assert trades["Finishes"]["value"] == 821869.29
    assert trades["Piling"]["value"] == 721075.06
    assert sum(entry["items"] for entry in report["trades"]) == 105


def test_full_run_rejection_reasons(tmp_path):
    db = str(tmp_path / "boq.db")
    report = run_pipeline(DATA, db, mode="replace")
    reasons = {entry["reason"]: entry["count"] for entry in report["reasons"]}
    assert reasons == {
        "quantity must be above zero, got -25": 1,
        "unknown unit 'set'": 1,
        "missing rate": 1,
        "missing description": 1,
        "quantity must be above zero, got -500": 1,
        "unparseable rate 'TBC'": 1,
    }


def test_quarantine_keeps_raw_rows(tmp_path):
    db = str(tmp_path / "boq.db")
    report = run_pipeline(DATA, db, mode="replace")
    connection = sqlite3.connect(db)
    rows = connection.execute(
        "SELECT source_file, reason, raw_json FROM rejected_rows"
        " WHERE run_id = ?",
        (report["run_id"],),
    ).fetchall()
    connection.close()
    assert len(rows) == 6
    by_file = {}
    for source_file, reason, raw_json in rows:
        by_file.setdefault(source_file, []).append((reason, json.loads(raw_json)))
    assert len(by_file["messy_a.csv"]) == 1
    assert len(by_file["messy_b.csv"]) == 5
    bad = by_file["messy_b.csv"]
    assert any(reason == "unknown unit 'set'" for reason, _ in bad)
    raw = next(raw for reason, raw in bad if reason == "unknown unit 'set'")
    assert raw["description"] == "Supply and lay granite pavers"


def test_items_carry_lineage(tmp_path):
    db = str(tmp_path / "boq.db")
    run_pipeline(DATA, db, mode="replace")
    connection = sqlite3.connect(db)
    row = connection.execute(
        "SELECT description, trade, unit, source_file, source_row"
        " FROM boq_items WHERE source_file = 'messy_a.csv' ORDER BY id LIMIT 1"
    ).fetchone()
    connection.close()
    assert row[0] == "Cement plaster 15mm thick"
    assert row[1] == "Finishes"
    assert row[2] == "m2"
    assert row[3] == "messy_a.csv"
    assert row[4] == 5


def test_amount_mismatch_items_flagged(tmp_path):
    db = str(tmp_path / "boq.db")
    run_pipeline(DATA, db, mode="replace")
    connection = sqlite3.connect(db)
    rows = connection.execute(
        "SELECT warnings FROM boq_items WHERE warnings != '[]'"
    ).fetchall()
    connection.close()
    assert len(rows) == 2
    for (warnings_json,) in rows:
        warnings = json.loads(warnings_json)
        assert any("amount mismatch" in warning for warning in warnings)


def test_append_mode_adds_a_second_run(tmp_path):
    db = str(tmp_path / "boq.db")
    first = run_pipeline(DATA, db, mode="replace")
    second = run_pipeline(DATA, db, mode="append")
    assert second["run_id"] == first["run_id"] + 1
    assert second["rows_loaded"] == 105
    connection = sqlite3.connect(db)
    count = connection.execute("SELECT COUNT(*) FROM boq_items").fetchone()[0]
    connection.close()
    assert count == 210


def test_replace_mode_wipes_the_database(tmp_path):
    db = str(tmp_path / "boq.db")
    run_pipeline(DATA, db, mode="replace")
    run_pipeline(DATA, db, mode="replace")
    connection = sqlite3.connect(db)
    count = connection.execute("SELECT COUNT(*) FROM boq_items").fetchone()[0]
    runs = connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
    connection.close()
    assert count == 105
    assert runs == 1


def test_export_writes_clean_csv(tmp_path):
    db = str(tmp_path / "boq.db")
    out = str(tmp_path / "clean.csv")
    report = run_pipeline(DATA, db, mode="replace", export_path=out)
    assert report["exported_rows"] == 105
    with open(out, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 105
    assert rows[0]["description"] == "Cement plaster 15mm thick"
    assert rows[0]["amount"] == "13073.03"


def test_summary_round_trip(tmp_path):
    db = str(tmp_path / "boq.db")
    run_pipeline(DATA, db, mode="replace")
    connection = store.connect(db)
    try:
        summary = store.get_summary(connection)
    finally:
        connection.close()
    assert summary["rows_loaded"] == 105
    assert summary["total_value"] == 4076513.38
    assert summary["warnings"] == 2
    assert len(summary["reasons"]) == 6


def test_collect_inputs_expands_a_directory(tmp_path):
    files = collect_inputs(["data"])
    assert files == [
        "data/messy_a.csv",
        "data/messy_b.csv",
        "data/messy_c.xlsx",
    ]


def test_collect_inputs_missing_path_raises():
    with pytest.raises(FileNotFoundError):
        collect_inputs(["data/nope.csv"])


def test_run_pipeline_bad_mode_raises(tmp_path):
    with pytest.raises(ValueError, match="mode must be"):
        run_pipeline(DATA, str(tmp_path / "boq.db"), mode="overwrite")
