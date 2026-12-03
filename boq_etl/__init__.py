"""BOQ ETL pipeline: clean messy BOQ spreadsheets into SQLite."""

from .pipeline import run_pipeline

__all__ = ["run_pipeline"]
__version__ = "1.0.0"
