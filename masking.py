"""Hide 14-digit Egyptian National ID numbers before any text leaves this app."""

import re

MASK = "[NATIONAL_ID]"

# What may sit between two digits: spaces, dots, slashes, underscores, any dash,
# and the invisible direction marks that often come along when Arabic text is copied.
_SEPARATORS = r"[\s._/\-\u2010-\u2015\u2212\u00ad\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]*"

# A whole run of 14 or more digits, with or without separators.
# In Python, \d matches Arabic-Indic digits (٠-٩) as well as 0-9.
_LONG_NUMBER = re.compile(rf"\d(?:{_SEPARATORS}\d){{13,}}")


def mask_national_ids(text: str) -> tuple[str, int]:
    """Return the masked text and how many numbers were hidden.

    A longer run with separators, such as a phone number followed by an ID, is hidden completely:
    we cannot tell where the ID starts, and hiding too much is safer than hiding too little.
    """
    hidden = 0

    def hide(match: re.Match[str]) -> str:
        nonlocal hidden
        number = match.group()
        if number.isdecimal() and len(number) != 14:
            return number  # one unbroken number of another length, such as an order number
        hidden += 1
        return MASK

    return _LONG_NUMBER.sub(hide, text), hidden
