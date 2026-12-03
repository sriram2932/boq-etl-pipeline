"""Small parsers for the messy text that shows up in BOQ spreadsheets.

Numbers arrive with dollar signs, thousand separators, a currency code,
or brackets for negatives. Units arrive as sqm, nos, lm, and friends.
Trades arrive as free text. Each function here does one of those jobs
and says plainly when it cannot.
"""

import re

from .schema import TRADE_ALIASES, UNIT_ALIASES

_SUPERSCRIPTS = str.maketrans({"²": "2", "³": "3", "\u2010": "-", "\u2013": "-"})
_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_SPACES = re.compile(r"\s+")


def normalise_text(value):
    """Lower case, fold superscripts, turn punctuation into spaces."""
    if value is None:
        return ""
    text = str(value).translate(_SUPERSCRIPTS).lower()
    text = _NON_ALNUM.sub(" ", text)
    return _SPACES.sub(" ", text).strip()


def clean_text(value):
    """Strip a cell and collapse internal whitespace. Empty stays empty."""
    if value is None:
        return ""
    return _SPACES.sub(" ", str(value)).strip()


def parse_number(value):
    """Parse a messy number cell into a float, or None if it cannot.

    Accepts "$1,234.50", "SGD 1,234.50", "(1,234.50)" for a negative,
    "1 234.50", and plain numbers. An empty cell is None, not zero,
    so a missing rate is never silently read as free work.
    """
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    text = text.replace("$", "").replace("SGD", "").replace("sgd", "")
    text = text.replace(",", "").replace(" ", "").strip()
    if not text:
        return None
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1]
    if text.startswith("-"):
        negative = True
        text = text[1:]
    if text.startswith("+"):
        text = text[1:]
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    return -number if negative else number


def normalise_unit(value):
    """Map a raw unit cell to a canonical unit, or None if unknown."""
    key = normalise_text(value)
    if not key:
        return None
    return UNIT_ALIASES.get(key)


def normalise_trade(value):
    """Map a raw trade cell to a canonical trade name.

    Returns (trade, known). A trade that is not in the map is kept as
    written, title cased, and marked unknown so the report can count it.
    """
    text = clean_text(value)
    if not text:
        return "Unclassified", False
    known = TRADE_ALIASES.get(normalise_text(text))
    if known:
        return known, True
    return text.title(), False
