"""Stable public quotation identifiers derived from the existing primary key."""

from uuid import UUID


def quote_number(identifier):
    return "Q-" + UUID(str(identifier)).hex.upper()


def parse_quote_number(value):
    if not value.upper().startswith("Q-"):
        return None
    try:
        return UUID(value[2:])
    except (ValueError, AttributeError):
        return None
