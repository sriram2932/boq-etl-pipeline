"""Canonical schema for BOQ items, plus the lookup tables the cleaner uses.

Every messy spreadsheet maps onto the same seven columns. The header
aliases cover the spellings I have actually seen in priced BOQs, and the
unit and trade maps cover the synonyms that keep showing up.
"""

CANONICAL_COLUMNS = [
    "item_no",
    "description",
    "trade",
    "unit",
    "quantity",
    "rate",
    "amount",
]

# Header text (normalised: lower case, punctuation turned into spaces)
# maps to a canonical column.
HEADER_ALIASES = {
    "item_no": {
        "item no", "item no.", "item", "no", "no.", "ref", "item ref",
        "s n", "sn", "item number",
    },
    "description": {
        "description", "desc", "item description", "work description",
        "particulars", "item particulars", "scope",
    },
    "trade": {
        "trade", "section", "work section", "category", "discipline",
        "element",
    },
    "unit": {
        "unit", "uom", "unit of measure",
    },
    "quantity": {
        "quantity", "qty", "quantities", "qty nos",
    },
    "rate": {
        "rate", "unit rate", "unit price", "price", "rate sgd",
        "rate in sgd", "unit rate sgd", "unit price sgd", "rate $",
    },
    "amount": {
        "amount", "total", "value", "amount sgd", "total sgd",
        "extended amount", "line total",
    },
}

# Units the pipeline accepts. Anything else is a rejected row, not a guess.
ALLOWED_UNITS = {"m2", "m3", "m", "kg", "t", "nr", "hr", "day", "lot", "sum"}

# Raw unit text (normalised) maps to the canonical unit.
UNIT_ALIASES = {
    "m2": "m2", "sqm": "m2", "sq m": "m2",
    "square metre": "m2", "square metres": "m2",
    "m3": "m3", "cum": "m3", "cu m": "m3", "cubic metre": "m3",
    "cubic metres": "m3",
    "m": "m", "lm": "m", "lin m": "m", "linear metre": "m",
    "linear metres": "m", "metre": "m", "metres": "m",
    "kg": "kg", "kilogram": "kg", "kilograms": "kg",
    "t": "t", "tonne": "t", "tonnes": "t", "mt": "t",
    "nr": "nr", "nos": "nr", "no": "nr", "each": "nr", "ea": "nr",
    "number": "nr",
    "hr": "hr", "hrs": "hr", "hour": "hr", "hours": "hr",
    "day": "day", "days": "day",
    "lot": "lot",
    "sum": "sum", "ls": "sum", "lump sum": "sum",
}

# Raw trade text (normalised) maps to the canonical trade name.
# A trade that is not in this map is kept as written (title cased) and
# counted as a warning, never rejected.
TRADE_ALIASES = {
    "concrete works": "Concrete",
    "concrete": "Concrete",
    "reinforcement": "Reinforcement",
    "rebar": "Reinforcement",
    "steel reinforcement": "Reinforcement",
    "formwork": "Formwork",
    "finishes": "Finishes",
    "finishing": "Finishes",
    "m e": "M&E",
    "mechanical electrical": "M&E",
    "mechanical and electrical": "M&E",
    "structural steel": "Structural Steel",
    "steelwork": "Structural Steel",
    "preliminaries": "Preliminaries",
    "prelims": "Preliminaries",
    "earthworks": "Earthworks",
    "piling": "Piling",
    "masonry": "Masonry",
    "plumbing": "Plumbing",
    "painting": "Painting",
    "tiling": "Tiling",
    "plastering": "Plastering",
}
