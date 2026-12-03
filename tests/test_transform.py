"""Tests for the transform step: cleaning rules and rejection reasons."""

from boq_etl.transform import clean_row, dedupe_key


def _record(**overrides):
    record = {
        "item_no": "001",
        "description": "Grade 25 concrete in foundations",
        "trade": "Concrete",
        "unit": "m3",
        "quantity": "120",
        "rate": "150.00",
        "amount": "18000.00",
        "source_file": "test.csv",
        "source_row": 5,
    }
    record.update(overrides)
    return record


def test_clean_row_happy_path():
    item, rejection, warnings = clean_row(_record())
    assert rejection is None
    assert item["description"] == "Grade 25 concrete in foundations"
    assert item["trade"] == "Concrete"
    assert item["unit"] == "m3"
    assert item["quantity"] == 120.0
    assert item["rate"] == 150.0
    assert item["amount"] == 18000.0
    assert warnings == []


def test_clean_row_parses_messy_numbers():
    item, rejection, _ = clean_row(_record(quantity="1,200", rate="$1,234.50"))
    assert rejection is None
    assert item["quantity"] == 1200.0
    assert item["rate"] == 1234.5
    assert item["amount"] == 1481400.0


def test_clean_row_computes_amount_when_missing():
    item, rejection, _ = clean_row(_record(amount=""))
    assert rejection is None
    assert item["amount"] == 18000.0


def test_clean_row_amount_mismatch_warns_and_recomputes():
    item, rejection, warnings = clean_row(_record(amount="20000.00"))
    assert rejection is None
    assert item["amount"] == 18000.0
    assert len(warnings) == 1
    assert "amount mismatch" in warnings[0]


def test_clean_row_small_amount_difference_is_fine():
    item, rejection, warnings = clean_row(_record(amount="18000.20"))
    assert rejection is None
    assert warnings == []


def test_clean_row_unit_synonyms():
    item, rejection, _ = clean_row(_record(unit="sqm"))
    assert rejection is None
    assert item["unit"] == "m2"
    item, rejection, _ = clean_row(_record(unit="nos"))
    assert rejection is None
    assert item["unit"] == "nr"


def test_clean_row_trade_synonyms():
    item, rejection, warnings = clean_row(_record(trade="Concrete Works"))
    assert rejection is None
    assert item["trade"] == "Concrete"
    assert warnings == []


def test_clean_row_unmapped_trade_warned_not_rejected():
    item, rejection, warnings = clean_row(_record(trade="landscaping"))
    assert rejection is None
    assert item["trade"] == "Landscaping"
    assert len(warnings) == 1
    assert "unmapped trade" in warnings[0]


def test_clean_row_missing_trade_becomes_unclassified():
    item, rejection, _ = clean_row(_record(trade=""))
    assert rejection is None
    assert item["trade"] == "Unclassified"


def test_clean_row_missing_description_rejected():
    item, rejection, _ = clean_row(_record(description="   "))
    assert item is None
    assert rejection == "missing description"


def test_clean_row_unknown_unit_rejected():
    item, rejection, _ = clean_row(_record(unit="set"))
    assert item is None
    assert rejection == "unknown unit 'set'"


def test_clean_row_missing_unit_rejected():
    item, rejection, _ = clean_row(_record(unit=""))
    assert item is None
    assert rejection == "missing unit"


def test_clean_row_unparseable_quantity_rejected():
    item, rejection, _ = clean_row(_record(quantity="TBC"))
    assert item is None
    assert rejection == "unparseable quantity 'TBC'"


def test_clean_row_missing_quantity_rejected():
    item, rejection, _ = clean_row(_record(quantity=""))
    assert item is None
    assert rejection == "missing quantity"


def test_clean_row_negative_quantity_rejected():
    item, rejection, _ = clean_row(_record(quantity="-25"))
    assert item is None
    assert rejection == "quantity must be above zero, got -25"


def test_clean_row_zero_quantity_rejected():
    item, rejection, _ = clean_row(_record(quantity="0"))
    assert item is None
    assert "above zero" in rejection


def test_clean_row_missing_rate_rejected():
    item, rejection, _ = clean_row(_record(rate=""))
    assert item is None
    assert rejection == "missing rate"


def test_clean_row_negative_rate_rejected():
    item, rejection, _ = clean_row(_record(rate="-5"))
    assert item is None
    assert rejection == "rate must not be negative, got -5"


def test_clean_row_zero_rate_allowed():
    item, rejection, _ = clean_row(_record(rate="0"))
    assert rejection is None
    assert item["rate"] == 0.0
    assert item["amount"] == 0.0


def test_dedupe_key_ignores_item_no_and_amount():
    first, _, _ = clean_row(_record())
    second, _, _ = clean_row(_record(item_no="999", amount="99999.00"))
    assert dedupe_key(first) == dedupe_key(second)


def test_dedupe_key_differs_on_quantity():
    first, _, _ = clean_row(_record())
    second, _, _ = clean_row(_record(quantity="121"))
    assert dedupe_key(first) != dedupe_key(second)
