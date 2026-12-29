"""Hide 14-digit Egyptian National ID numbers before any text leaves this app."""

import re

MASK = "[NATIONAL_ID]"

# In Python, \d matches Arabic-Indic digits (٠-٩) as well as 0-9.
# A single space or hyphen between digits is allowed, so "2990101 1234567" is caught too.
_NATIONAL_ID = re.compile(r"(?<!\d)\d(?:[ -]?\d){13}(?!\d)")


def mask_national_ids(text: str) -> tuple[str, int]:
    """Return the masked text and how many IDs were hidden."""
    return _NATIONAL_ID.subn(MASK, text)
