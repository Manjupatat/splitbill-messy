import re
from decimal import Decimal


_AMOUNT_PATTERN = re.compile(r"^[0-9]+\.[0-9]{2}$")


def to_float(value):
    if not isinstance(value, str) or not _AMOUNT_PATTERN.fullmatch(value.strip()):
        raise ValueError("amount")
    amount = Decimal(value.strip())
    if amount <= 0:
        raise ValueError("amount")
    return amount


def round_rupees(value):
    if isinstance(value, Decimal):
        return value
    return to_float(value)


def as_money(value):
    return f"{round_rupees(value):.2f}"
