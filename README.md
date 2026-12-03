# BOQ ETL Pipeline

Every ML project I built so far starts with clean data, and none of them said where that clean data comes from. In real QS work it comes from priced BOQs, and priced BOQs are messy. One file has a title block above the header. The next calls the same column "Unit Price" instead of "Rate". Rates turn up with dollar signs and thousand separators. Some rows are just wrong: a negative quantity, a rate that says "TBC", a unit nobody recognises.

So I built a small pipeline. Give it a folder of CSV and XLSX BOQs and it extracts the rows, cleans them against a fixed set of rules, loads the good rows into SQLite, and quarantines the bad ones with a reason instead of dropping them quietly. It also writes a clean CSV, so the output can feed the rate predictor in my boq-rate-predictor-v2 repo directly.

## The demo, with real numbers

The repo ships three messy sample files in `data/`. They are made up BOQ items, not real project data. `messy_a.csv` has a title block, dollar signs, and thousand separators. `messy_b.csv` uses different column names and holds the bad rows. `messy_c.xlsx` is a spreadsheet with a title block, trade synonyms, and two wrong amounts.

```bash
pip install -r requirements.txt
python examples/demo.py
```

The run loads 105 of the 114 rows it reads:

| File | Read | Loaded | Rejected | Duplicates |
| --- | ---: | ---: | ---: | ---: |
| messy_a.csv | 41 | 40 | 1 | 0 |
| messy_b.csv | 42 | 35 | 5 | 2 |
| messy_c.xlsx | 31 | 30 | 0 | 1 |
| Total | 114 | 105 | 6 | 3 |

Total value loaded: SGD 4,076,513.38. Two warnings, both amount mismatches in the spreadsheet that were recomputed.

The six rejected rows, one of each kind:

| Reason | Count |
| --- | ---: |
| quantity must be above zero, got -25 | 1 |
| unknown unit 'set' | 1 |
| missing rate | 1 |
| missing description | 1 |
| quantity must be above zero, got -500 | 1 |
| unparseable rate 'TBC' | 1 |

Value by trade in the loaded data:

| Trade | Items | Value |
| --- | ---: | ---: |
| Finishes | 12 | SGD 821,869.29 |
| Masonry | 10 | SGD 786,055.60 |
| Piling | 12 | SGD 721,075.06 |
| Structural Steel | 10 | SGD 510,448.94 |
| Formwork | 10 | SGD 410,932.23 |
| Concrete | 15 | SGD 308,195.18 |
| Preliminaries | 9 | SGD 203,518.05 |
| Reinforcement | 20 | SGD 192,607.06 |
| Earthworks | 7 | SGD 121,811.97 |

## Commands

Run the pipeline over files or whole folders:

```bash
python -m boq_etl run data/messy_a.csv data/messy_b.csv --db out/boq.db
python -m boq_etl run data --db out/boq.db --mode replace --export out/clean.csv --report out/report.md
```

`--mode replace` wipes the database first. The default is `append`, which adds a new run alongside the old ones. Exit codes: 0 means the run finished and loaded at least one row, 2 means it ran but loaded nothing, 3 means an error (missing file, no recognisable header, and the like).

Look at what is already in the database, or pull the clean items back out:

```bash
python -m boq_etl summary --db out/boq.db
python -m boq_etl export --db out/boq.db --out out/clean.csv
```

You can also use it from Python:

```python
from boq_etl import run_pipeline

report = run_pipeline(
    ["data/messy_a.csv", "data/messy_b.csv", "data/messy_c.xlsx"],
    "out/boq.db",
    mode="replace",
    export_path="out/clean.csv",
)
print(report["rows_loaded"])   # 105
print(report["total_value"])   # 4076513.38
```

## How the cleaning works

Extract first. CSV files are read with the standard csv module, because pandas chokes on ragged rows and a title block is exactly that: one cell on the first line, seven columns on the header line. XLSX files are read with openpyxl through pandas. The header row is found by matching cell text against known aliases, so "Qty", "Unit Price", "Desc", "Particulars", and "Rate (SGD)" all land on the right column. A file with no recognisable header is an error, not a silent skip.

Then each row is cleaned against these rules:

- **Description is required.** An empty description is rejected. A row with no description is not a BOQ item.
- **Numbers are parsed properly.** "$1,234.50", "SGD 1,234.50", and "(1,234.50)" for a negative all parse. An empty quantity or rate is a missing value, not zero: a missing rate is never read as free work.
- **Quantity must be above zero. Rate must not be negative.** A zero rate is allowed. Some items genuinely are free.
- **Unit must be known.** sqm, m², nos, lm, tonne, and the rest map to a canonical unit (m2, m3, m, kg, t, nr, hr, day, lot, sum). Anything else, like "set" in the sample data, is rejected.
- **Trade names are normalised but never rejected.** "Concrete Works" and "rebar" map to Concrete and Reinforcement. A trade that is not in the map is kept as written and counted as a warning.
- **Amount is checked, not trusted.** If the stated amount differs from quantity times rate by more than SGD 0.50 or 1 percent, the pipeline warns and uses the recomputed figure. A missing amount is computed. An unparseable amount is warned about and recomputed.
- **Exact duplicates are skipped.** Two rows with the same description, trade, unit, quantity, and rate count once. The item number and the stated amount are ignored for this check, because the same item often gets renumbered between files.

Rejected rows are not thrown away. They go into a `rejected_rows` table with the source file, the source row number, the reason, and the raw cells as JSON. Every loaded row keeps its source file and row number too, so any figure in the database can be traced back to the line it came from.

## The database

Three tables:

- `runs`: one row per pipeline run, with the counts, the total value, and the mode.
- `boq_items`: the clean items, with source file and row number.
- `rejected_rows`: the quarantine table, with the reason and the raw row.

## Project layout

```text
boq-etl-pipeline/
  boq_etl/
    schema.py     Canonical columns, header aliases, unit and trade maps
    parse.py      Number, unit, and trade parsers for messy text
    extract.py    CSV and XLSX readers, header detection, row mapping
    transform.py  Row cleaning rules and rejection reasons
    load.py       SQLite tables, run log, quarantine, export
    pipeline.py   Ties extract, transform, and load together
    report.py     Plain text and Markdown report rendering
    cli.py        The command line interface and exit codes
  examples/
    generate_data.py  Regenerates the three sample files (fixed seed)
    demo.py           Runs the pipeline over the samples and prints the report
  data/
    messy_a.csv   41 rows, title block, dollar signs, one bad row
    messy_b.csv   42 rows, different column names, five bad rows, two duplicates
    messy_c.xlsx  31 rows, title block, trade synonyms, two wrong amounts
  tests/          62 tests
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest tests/ -q
```

62 tests, all passing. They cover the parsers (including "$1,234.50" and bracket negatives), header detection on ragged files, every cleaning rule and rejection reason, the full run over the sample data with the exact counts pinned, append and replace modes, the quarantine table, every CLI command and exit code, and the demo end to end.

## Honest scope

This is a small local pipeline, not a data platform. It reads a folder of spreadsheets and loads them into one SQLite file. There is no scheduling, no incremental loading, no handling of merged cells or multi-sheet workbooks beyond the first sheet, and no fuzzy matching of descriptions. If you need that, use dbt, Airflow, or a proper ETL tool. This is for one person turning the BOQs they actually receive into a clean table their models can read, which is the problem I actually had.

The sample data is made up. The items, rates, and quantities come from a generator script with a fixed seed, not from a real project. The mess in the files is deliberate. Nothing here claims production use, a real client, or results from a real dataset.

Related repos: [boq-rate-predictor-v2](https://github.com/sriram2932/boq-rate-predictor-v2) trains a rate model on clean BOQ data like the CSV this pipeline exports, and [data-drift-monitor](https://github.com/sriram2932/data-drift-monitor) checks whether new BOQ data still looks like the data the model trained on.
