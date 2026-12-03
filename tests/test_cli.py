"""Tests for the CLI: commands, output, and exit codes."""

import subprocess
import sys

import pytest

DATA = ["data/messy_a.csv", "data/messy_b.csv", "data/messy_c.xlsx"]


def _run(args, cwd):
    return subprocess.run(
        [sys.executable, "-m", "boq_etl"] + args,
        cwd=cwd, capture_output=True, text=True,
    )


def test_cli_run_reports_counts(tmp_path):
    db = tmp_path / "boq.db"
    result = _run(["run"] + DATA + ["--db", str(db)], cwd=".")
    assert result.returncode == 0
    assert "Rows loaded:    105" in result.stdout
    assert "Rows rejected:  6" in result.stdout
    assert "Total value:    SGD 4,076,513.38" in result.stdout


def test_cli_run_markdown_report_file(tmp_path):
    db = tmp_path / "boq.db"
    report = tmp_path / "report.md"
    result = _run(
        ["run"] + DATA + ["--db", str(db), "--report", str(report)],
        cwd=".",
    )
    assert result.returncode == 0
    text = report.read_text(encoding="utf-8")
    assert "# BOQ ETL run report" in text
    assert "SGD 4,076,513.38" in text


def test_cli_run_nothing_loaded_exit_two(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("Item,Desc,Section,UOM,Quantity,Unit Price,Total\n", encoding="utf-8")
    result = _run(["run", str(bad), "--db", str(tmp_path / "boq.db")], cwd=".")
    assert result.returncode == 2


def test_cli_run_missing_file_exit_three(tmp_path):
    result = _run(["run", "data/nope.csv", "--db", str(tmp_path / "boq.db")], cwd=".")
    assert result.returncode == 3
    assert "error:" in result.stderr


def test_cli_summary_and_export(tmp_path):
    db = tmp_path / "boq.db"
    _run(["run"] + DATA + ["--db", str(db)], cwd=".")
    summary = _run(["summary", "--db", str(db)], cwd=".")
    assert summary.returncode == 0
    assert "Rows loaded:    105" in summary.stdout
    assert "Warnings:       2" in summary.stdout
    out = tmp_path / "clean.csv"
    export = _run(["export", "--db", str(db), "--out", str(out)], cwd=".")
    assert export.returncode == 0
    assert "exported 105 rows" in export.stdout


def test_cli_summary_empty_db_exit_three(tmp_path):
    db = tmp_path / "empty.db"
    db.write_bytes(b"")
    result = _run(["summary", "--db", str(db)], cwd=".")
    assert result.returncode == 3
