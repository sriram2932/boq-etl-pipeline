"""Demo: run the pipeline over the three messy sample files.

Run from the repo root: python examples/demo.py

Loads all three files into out/boq.db in replace mode, prints the
report, and exports the clean items to out/clean.csv. The numbers it
prints are the ones quoted in the README.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from boq_etl import run_pipeline  # noqa: E402
from boq_etl.report import render_text  # noqa: E402

OUT = ROOT / "out"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = run_pipeline(
        [str(ROOT / "data" / "messy_a.csv"),
         str(ROOT / "data" / "messy_b.csv"),
         str(ROOT / "data" / "messy_c.xlsx")],
        str(OUT / "boq.db"),
        mode="replace",
        export_path=str(OUT / "clean.csv"),
    )
    print(render_text(report))
    print()
    print("Database: out/boq.db")
    print("Clean CSV: out/clean.csv")


if __name__ == "__main__":
    sys.exit(main())
