"""Transform: clean one raw row into a BOQ item, or reject it with a reason.

The rules are deliberately strict about the numbers and lenient about
the labels. A row is rejected when its description, unit, quantity, or
rate cannot be trusted, because a wrong number in a BOQ is worse than
a missing row. A bad trade name or a wrong amount column only earns a
warning: the trade is kept as written, and the amount is recomputed.
"""

from .parse import clean_text, normalise_trade, normalise_unit, parse_number

AMOUNT_TOLERANCE = 0.50
AMOUNT_RELATIVE_TOLERANCE = 0.01


def clean_row(record):
    """Clean one raw record.

    Returns (item, rejection, warnings). Exactly one of item and
    rejection is set. An item is a dict of cleaned values ready to
    load. A rejection is a short human readable reason. Warnings are
    a list of non fatal notes attached to the item.
    """
    warnings = []
    description = clean_text(record.get("description", ""))
    if not description:
        return None, "missing description", warnings

    unit = normalise_unit(record.get("unit", ""))
    if unit is None:
        raw_unit = clean_text(record.get("unit", ""))
        reason = f"unknown unit '{raw_unit}'" if raw_unit else "missing unit"
        return None, reason, warnings

    quantity_raw = clean_text(record.get("quantity", ""))
    quantity = parse_number(quantity_raw)
    if quantity is None:
        if not quantity_raw:
            return None, "missing quantity", warnings
        return None, f"unparseable quantity '{quantity_raw}'", warnings
    if quantity <= 0:
        return None, f"quantity must be above zero, got {quantity:g}", warnings

    rate_raw = clean_text(record.get("rate", ""))
    rate = parse_number(rate_raw)
    if rate is None:
        if not rate_raw:
            return None, "missing rate", warnings
        return None, f"unparseable rate '{rate_raw}'", warnings
    if rate < 0:
        return None, f"rate must not be negative, got {rate:g}", warnings

    trade, trade_known = normalise_trade(record.get("trade", ""))
    if not trade_known and trade != "Unclassified":
        warnings.append(f"unmapped trade '{trade}'")

    amount = quantity * rate
    raw_amount = clean_text(record.get("amount", ""))
    if raw_amount:
        stated = parse_number(raw_amount)
        if stated is None:
            warnings.append(f"unparseable amount '{raw_amount}', recomputed")
        elif abs(stated - amount) > max(AMOUNT_TOLERANCE, AMOUNT_RELATIVE_TOLERANCE * amount):
            warnings.append(
                f"amount mismatch: stated {stated:,.2f}, recomputed {amount:,.2f}"
            )

    item = {
        "item_no": clean_text(record.get("item_no", "")) or None,
        "description": description,
        "trade": trade,
        "unit": unit,
        "quantity": quantity,
        "rate": rate,
        "amount": round(amount, 2),
        "source_file": record.get("source_file", ""),
        "source_row": record.get("source_row"),
        "warnings": warnings,
    }
    return item, None, warnings


def dedupe_key(item):
    """Two rows are the same item when these five fields all match."""
    return (
        item["description"].lower(),
        item["trade"],
        item["unit"],
        item["quantity"],
        item["rate"],
    )
