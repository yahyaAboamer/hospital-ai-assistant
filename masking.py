"""Hide 14-digit Egyptian National ID numbers before any text leaves this app."""

import re

MASK = "[NATIONAL_ID]"

# Up to three separators may sit between two digits: spaces, dots, slashes, underscores, any dash,
# and the invisible direction marks that often come along when Arabic text is copied.
_SEPARATORS = r"[\s._/\-\u2010-\u2015\u2212\u00ad\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]{0,3}"

# In Python, \d matches Arabic-Indic digits (٠-٩) as well as 0-9.
_NATIONAL_ID = re.compile(rf"(?<!\d)\d(?:{_SEPARATORS}\d){{13}}(?!\d)")


def mask_national_ids(text: str) -> tuple[str, int]:
    """Return the masked text and how many IDs were hidden."""
    return _NATIONAL_ID.subn(MASK, text)
