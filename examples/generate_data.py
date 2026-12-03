"""Regenerate the three messy sample files with a fixed seed.

Run from the repo root: python examples/generate_data.py

The mess is deliberate and documented. File A has a title block, dollar
signs, and thousand separators. File B uses different column names and
holds the bad rows. File C is an XLSX with a title block, trade
synonyms, and two wrong amounts. The demo and the tests rely on the
exact counts this script produces, so do not change the seed or the
pools without updating them too.
"""

import csv
import random
import sys
from pathlib import Path

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# (trade, description, unit, rate low, rate high, qty low, qty high)
POOL = [
    ("Concrete", "Grade 25 concrete in foundations", "m3", 140, 175, 20, 400),
    ("Concrete", "Grade 30 concrete in columns", "m3", 155, 195, 10, 200),
    ("Concrete", "Grade 40 concrete in beams", "m3", 170, 215, 10, 150),
    ("Reinforcement", "High tensile reinforcement bar 10mm", "kg", 1.2, 1.9, 500, 12000),
    ("Reinforcement", "High tensile reinforcement bar 16mm", "kg", 1.2, 1.9, 500, 15000),
    ("Reinforcement", "High tensile reinforcement bar 25mm", "kg", 1.2, 1.9, 500, 10000),
    ("Formwork", "Formwork to sides of beams", "m2", 38, 62, 50, 1200),
    ("Formwork", "Formwork to soffits of slabs", "m2", 42, 68, 80, 2000),
    ("Finishes", "Ceramic floor tiles 600x600", "m2", 48, 85, 100, 3000),
    ("Finishes", "Emulsion paint to internal walls", "m2", 6, 12, 500, 8000),
    ("Finishes", "Cement plaster 15mm thick", "m2", 14, 24, 200, 5000),
    ("Masonry", "Clay brick wall 100mm thick", "m2", 55, 90, 100, 2500),
    ("Masonry", "Lightweight block wall 150mm thick", "m2", 48, 78, 100, 2000),
    ("Structural Steel", "Structural steel beam section", "t", 2800, 4200, 2, 40),
    ("Structural Steel", "Structural steel column section", "t", 2900, 4300, 2, 30),
    ("Earthworks", "Excavation in ordinary soil", "m3", 18, 32, 50, 3000),
    ("Earthworks", "Backfilling with approved material", "m3", 22, 38, 50, 2000),
    ("Piling", "Bored pile 600mm diameter", "m", 180, 320, 20, 400),
    ("Piling", "Bored pile 900mm diameter", "m", 260, 420, 20, 300),
    ("Preliminaries", "Site hoarding 2.4m high", "m", 85, 140, 50, 600),
    ("Preliminaries", "Temporary site office", "lot", 8000, 15000, 1, 1),
]


def pick_items(rng, count):
    """Pick count items with quantities and rates, no repeats of description."""
    chosen = rng.sample(POOL, k=min(count, len(POOL)))
    while len(chosen) < count:
        chosen.append(rng.choice(POOL))
    items = []
    for index, (trade, description, unit, low, high, qlow, qhigh) in enumerate(chosen):
        quantity = round(rng.uniform(qlow, qhigh), 2)
        rate = round(rng.uniform(low, high), 2)
        items.append({
            "item_no": f"{index + 1:03d}",
            "description": description,
            "trade": trade,
            "unit": unit,
            "quantity": quantity,
            "rate": rate,
            "amount": round(quantity * rate, 2),
        })
    return items


def write_file_a(rng, items):
    """CSV with a title block, dollar signs, commas, and one bad row."""
    path = DATA / "messy_a.csv"
    rows = [
        ["PROJECT: BLOCK 123, SAMPLE BOQ"],
        ["PREPARED BY: QS TEAM"],
        [],
        ["Item No", "Description", "Trade", "Unit", "Qty", "Rate (SGD)", "Amount"],
    ]
    for item in items:
        rate_text = f"${item['rate']:,.2f}" if rng.random() < 0.5 else f"{item['rate']:,.2f}"
        qty_text = f"{item['quantity']:,.2f}" if item["quantity"] >= 1000 else f"{item['quantity']:g}"
        rows.append([
            item["item_no"],
            f"  {item['description']}  ",
            item["trade"],
            item["unit"],
            qty_text,
            rate_text,
            f"{item['amount']:,.2f}",
        ])
        if rng.random() < 0.1:
            rows.append([])
    bad = dict(items[5])
    bad["quantity"] = -25
    rows.append([
        "041", bad["description"], bad["trade"], bad["unit"],
        "-25", f"{bad['rate']:,.2f}", f"{-25 * bad['rate']:,.2f}",
    ])
    with open(path, "w", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerows(rows)
    return items


def write_file_b(rng, items, duplicates):
    """CSV with different column names, the bad rows, and two duplicates."""
    path = DATA / "messy_b.csv"
    rows = [["Item", "Desc", "Section", "UOM", "Quantity", "Unit Price", "Total"]]
    for index, item in enumerate(items):
        rows.append([
            f"B-{index + 1:02d}",
            item["description"],
            item["trade"],
            item["unit"],
            f"{item['quantity']:g}",
            f"SGD {item['rate']:,.2f}",
            f"{item['amount']:,.2f}",
        ])
    for item in duplicates:
        rows.append([
            "B-DUP", item["description"], item["trade"], item["unit"],
            f"{item['quantity']:g}", f"{item['rate']:,.2f}",
            f"{item['amount']:,.2f}",
        ])
    bad_rows = [
        ["B-90", "Supply and lay granite pavers", "Finishes", "set", "120", "95.00", "11400.00"],
        ["B-91", "Grade 25 concrete in blinding", "Concrete", "m3", "80", "", ""],
        ["B-92", "", "Formwork", "m2", "300", "45.00", "13500.00"],
        ["B-93", "High tensile reinforcement bar 12mm", "Reinforcement", "kg", "-500", "1.50", "-750.00"],
        ["B-94", "Waterproofing membrane to roof", "Finishes", "m2", "450", "TBC", ""],
    ]
    rows.extend(bad_rows)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerows(rows)


def write_file_c(rng, items):
    """XLSX with a title block, trade synonyms, and two wrong amounts."""
    path = DATA / "messy_c.xlsx"
    book = Workbook()
    sheet = book.active
    sheet.title = "BOQ"
    sheet.append(["SAMPLE BOQ - BLOCK 456"])
    sheet.append(["Revision C - for pricing"])
    sheet.append([])
    sheet.append(["No.", "Particulars", "Category", "Unit", "Qty", "Rate", "Value"])
    trade_synonyms = {"Concrete": "Concrete Works", "Reinforcement": "rebar"}
    for index, item in enumerate(items):
        trade = trade_synonyms.get(item["trade"], item["trade"])
        amount = item["amount"]
        if index in (4, 11):
            amount = round(amount * 1.25, 2)
        sheet.append([
            index + 1,
            item["description"],
            trade,
            item["unit"],
            item["quantity"],
            item["rate"],
            amount,
        ])
    duplicate = dict(items[2])
    sheet.append([
        len(items) + 1,
        duplicate["description"],
        duplicate["trade"],
        duplicate["unit"],
        duplicate["quantity"],
        duplicate["rate"],
        duplicate["amount"],
    ])
    book.save(path)


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    rng = random.Random(7)
    items_a = pick_items(rng, 40)
    write_file_a(rng, items_a)
    items_b = pick_items(rng, 35)
    write_file_b(rng, items_b, duplicates=[items_a[0], items_a[10]])
    items_c = pick_items(rng, 30)
    write_file_c(rng, items_c)
    print("wrote data/messy_a.csv, data/messy_b.csv, data/messy_c.xlsx")


if __name__ == "__main__":
    sys.exit(main())
