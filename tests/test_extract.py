"""Tests for extraction: header detection and ragged messy files."""

import pandas as pd
import pytest

from boq_etl.extract import extract_file, find_header_row, frame_to_records

DATA = "data"


def _frame(rows):
    width = max(len(row) for row in rows)
    padded = [list(row) + [""] * (width - len(row)) for row in rows]
    return pd.DataFrame(padded, dtype=str)


def test_find_header_row_after_title_block():
    frame = _frame([
        ["PROJECT: BLOCK 123"],
        [""],
        ["Item No", "Description", "Trade", "Unit", "Qty", "Rate (SGD)", "Amount"],
        ["001", "Concrete", "Concrete", "m3", "10", "150.00", "1500.00"],
    ])
    assert find_header_row(frame) == 2


def test_find_header_row_with_alias_names():
    frame = _frame([
        ["Item", "Desc", "Section", "UOM", "Quantity", "Unit Price", "Total"],
        ["B-01", "Concrete", "Concrete", "m3", "10", "150.00", "1500.00"],
    ])
    assert find_header_row(frame) == 0


def test_find_header_row_none_without_description():
    frame = _frame([
        ["Item No", "Trade", "Unit", "Qty", "Rate"],
        ["001", "Concrete", "m3", "10", "150.00"],
    ])
    assert find_header_row(frame) is None


def test_frame_to_records_skips_blank_rows_and_maps_columns():
    frame = _frame([
        ["Item No", "Description", "Trade", "Unit", "Qty", "Rate (SGD)", "Amount"],
        ["001", "Grade 25 concrete", "Concrete", "m3", "10", "150.00", "1500.00"],
        ["", "", "", "", "", "", ""],
        ["002", "Paint", "Finishes", "m2", "20", "8.00", "160.00"],
    ])
    records = frame_to_records(frame, 0, "test.csv")
    assert len(records) == 2
    assert records[0]["description"] == "Grade 25 concrete"
    assert records[0]["quantity"] == "10"
    assert records[0]["source_row"] == 2
    assert records[1]["source_row"] == 4


def test_extract_csv_sample_file_a():
    records, header_row = extract_file(f"{DATA}/messy_a.csv")
    assert header_row == 3
    assert len(records) == 41
    assert records[0]["description"] == "Cement plaster 15mm thick"


def test_extract_csv_sample_file_b():
    records, header_row = extract_file(f"{DATA}/messy_b.csv")
    assert header_row == 0
    assert len(records) == 42
    assert records[0]["description"] == "Structural steel column section"
    assert records[0]["rate"] == "SGD 3,551.50"
    assert records[0]["trade"] == "Structural Steel"


def test_extract_xlsx_sample_file_c():
    records, header_row = extract_file(f"{DATA}/messy_c.xlsx")
    assert header_row == 3
    assert len(records) == 31
    assert records[0]["description"]


def test_extract_missing_header_raises(tmp_path):
    path = tmp_path / "no_header.csv"
    path.write_text("foo,bar,baz\n1,2,3\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no recognisable header"):
        extract_file(str(path))


def test_extract_unsupported_type_raises(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("hello\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unsupported file type"):
        extract_file(str(path))
