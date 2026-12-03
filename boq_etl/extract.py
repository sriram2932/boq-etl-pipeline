"""Extract: read a messy CSV or XLSX file into raw row dicts.

Both readers load everything as text with no header row, because the
header is often not on row one. A title block, a blank row, or a merged
header can sit above it. The header row is found by matching cell text
against the known header aliases, then each row below it is mapped onto
the canonical columns.
"""

import csv
import json
import os

import pandas as pd

from .parse import clean_text, normalise_text
from .schema import CANONICAL_COLUMNS, HEADER_ALIASES

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls"}

# Alias text back to its canonical column, for fast lookup.
_ALIAS_TO_COLUMN = {
    alias: column for column, aliases in HEADER_ALIASES.items() for alias in aliases
}


def read_table(path):
    """Read a CSV or XLSX file as a frame of raw text, no header row."""
    _, ext = os.path.splitext(path)
    ext = ext.lower()
    if ext == ".csv":
        # The csv module copes with ragged rows: a one cell title line
        # above a seven column header. Short rows are padded with "".
        with open(path, newline="", encoding="utf-8", errors="replace") as handle:
            rows = [list(row) for row in csv.reader(handle)]
        width = max((len(row) for row in rows), default=0)
        rows = [row + [""] * (width - len(row)) for row in rows]
        return pd.DataFrame(rows, dtype=str)
    if ext in {".xlsx", ".xls"}:
        return pd.read_excel(
            path, header=None, dtype=str, keep_default_na=False,
        )
    raise ValueError(f"unsupported file type: {ext} ({path})")


def find_header_row(frame, max_scan=10):
    """Return the index of the header row, or None if none is found.

    A row counts as the header when at least three of its cells match
    known header aliases and one of them is the description column.
    The description check matters: a BOQ without a description column
    is not a BOQ this pipeline can use.
    """
    limit = min(max_scan, len(frame))
    for index in range(limit):
        columns = {}
        for cell in frame.iloc[index]:
            column = _ALIAS_TO_COLUMN.get(normalise_text(cell))
            if column and column not in columns:
                columns[column] = True
        if len(columns) >= 3 and "description" in columns:
            return index
    return None


def frame_to_records(frame, header_row, source_file):
    """Map the rows below the header onto canonical columns.

    Returns a list of dicts. Each dict holds the raw cell text per
    canonical column plus the 1-based source row number, so a rejected
    row can always be traced back to the exact line it came from.
    Missing columns come back as empty strings.
    """
    column_for_position = {}
    for position, cell in enumerate(frame.iloc[header_row]):
        column = _ALIAS_TO_COLUMN.get(normalise_text(cell))
        if column and column not in column_for_position.values():
            column_for_position[position] = column
    records = []
    for index in range(header_row + 1, len(frame)):
        row = frame.iloc[index]
        record = {column: "" for column in CANONICAL_COLUMNS}
        for position, column in column_for_position.items():
            if position < len(row):
                record[column] = clean_text(row.iloc[position])
        if all(not record[column] for column in CANONICAL_COLUMNS):
            continue
        record["source_row"] = index + 1
        record["source_file"] = source_file
        records.append(record)
    return records


def extract_file(path):
    """Read one file and return (records, header_row).

    Blank lines below the header are skipped: they carry no data, so
    they are not counted as rows read.
    """
    frame = read_table(path)
    if len(frame) == 0:
        raise ValueError(f"empty file: {path}")
    header_row = find_header_row(frame)
    if header_row is None:
        raise ValueError(f"no recognisable header row in: {path}")
    records = frame_to_records(frame, header_row, os.path.basename(path))
    return records, header_row


def record_to_json(record):
    """Serialise a raw record for the quarantine table."""
    raw = {column: record.get(column, "") for column in CANONICAL_COLUMNS}
    return json.dumps(raw, ensure_ascii=False)
