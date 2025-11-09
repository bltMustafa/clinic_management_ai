import re

from odoo import _
from odoo.exceptions import ValidationError

_PHONE_REGEX = re.compile(r"^\+?\d{10,15}$")


def _normalize_leading_zeros(phone_number: str) -> str:
    """Convert numbers that start with 00 into international format with +."""
    if phone_number.startswith("00"):
        return "+" + phone_number[2:]
    return phone_number


def clean_phone_number(phone_number: str | None) -> str | None:
    """Remove irrelevant characters while preserving a leading '+' if present."""
    if not phone_number:
        return phone_number

    cleaned = re.sub(r"[^\d+]", "", phone_number)
    if cleaned.startswith("+"):
        preserved = "+" + re.sub(r"[^\d]", "", cleaned[1:])
        return _normalize_leading_zeros(preserved)

    digits_only = re.sub(r"[^\d]", "", cleaned)
    normalized = _normalize_leading_zeros(digits_only)
    if normalized.startswith("+"):
        return normalized
    return digits_only


def validate_phone_number(phone_number: str | None, field_label: str) -> str | None:
    """Validate and return the cleaned phone number, raising if invalid."""
    cleaned = clean_phone_number(phone_number)

    if not cleaned:
        return cleaned

    if not _PHONE_REGEX.fullmatch(cleaned):
        raise ValidationError(
            _(
                "Invalid %(field)s. Please enter a valid phone number such as +905551234567.",
                field=field_label,
            )
        )
    return cleaned
