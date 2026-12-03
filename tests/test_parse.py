"""Tests for the messy text parsers."""

from boq_etl.parse import (
    clean_text,
    normalise_text,
    normalise_trade,
    normalise_unit,
    parse_number,
)


def test_parse_plain_numbers():
    assert parse_number("1234.5") == 1234.5
    assert parse_number("100") == 100.0
    assert parse_number(42) == 42.0
    assert parse_number("  17.25  ") == 17.25


def test_parse_currency_and_separators():
    assert parse_number("$1,234.50") == 1234.5
    assert parse_number("SGD 1,234.50") == 1234.5
    assert parse_number("1 234.50") == 1234.5
    assert parse_number("1,234,567.89") == 1234567.89


def test_parse_bracket_negatives():
    assert parse_number("(1,234.50)") == -1234.5
    assert parse_number("-250") == -250.0


def test_parse_missing_and_unparseable():
    assert parse_number("") is None
    assert parse_number(None) is None
    assert parse_number("   ") is None
    assert parse_number("TBC") is None
    assert parse_number("12.34.56") is None


def test_normalise_text():
    assert normalise_text("Rate (SGD)") == "rate sgd"
    assert normalise_text("  Unit   Price ") == "unit price"
    assert normalise_text("m²") == "m2"
    assert normalise_text(None) == ""


def test_clean_text():
    assert clean_text("  Grade 25   concrete  ") == "Grade 25 concrete"
    assert clean_text(None) == ""


def test_normalise_unit_synonyms():
    assert normalise_unit("sqm") == "m2"
    assert normalise_unit("m²") == "m2"
    assert normalise_unit("SQ M") == "m2"
    assert normalise_unit("cum") == "m3"
    assert normalise_unit("lm") == "m"
    assert normalise_unit("nos") == "nr"
    assert normalise_unit("No.") == "nr"
    assert normalise_unit("each") == "nr"
    assert normalise_unit("tonne") == "t"
    assert normalise_unit("lump sum") == "sum"
    assert normalise_unit("lot") == "lot"


def test_normalise_unit_unknown():
    assert normalise_unit("set") is None
    assert normalise_unit("") is None
    assert normalise_unit(None) is None


def test_normalise_trade_synonyms():
    assert normalise_trade("Concrete Works") == ("Concrete", True)
    assert normalise_trade("rebar") == ("Reinforcement", True)
    assert normalise_trade("M&E") == ("M&E", True)
    assert normalise_trade("prelims") == ("Preliminaries", True)


def test_normalise_trade_unknown_kept_as_written():
    trade, known = normalise_trade("landscaping")
    assert trade == "Landscaping"
    assert known is False


def test_normalise_trade_empty():
    assert normalise_trade("") == ("Unclassified", False)
