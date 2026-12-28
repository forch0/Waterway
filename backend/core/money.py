"""Money conventions — integer minor units + ISO currency, always (PRD §13)."""

from django.core.validators import RegexValidator
from django.db import models

validate_currency = RegexValidator(r"^[A-Z]{3}$", "Currency must be a 3-letter ISO 4217 code.")


def money_fields(prefix: str = "amount") -> tuple[models.Field, models.Field]:
    """Return the canonical (amount_minor, currency) field pair.

    Usage in a model::
        amount_minor, currency = money_fields()
    """
    return (
        models.BigIntegerField(f"{prefix}_minor"),
        models.CharField("currency", max_length=3, validators=[validate_currency]),
    )


def to_minor_units(amount: float | int, exponent: int = 2) -> int:
    """Convert a major-unit amount to integer minor units."""
    return round(amount * (10**exponent))
