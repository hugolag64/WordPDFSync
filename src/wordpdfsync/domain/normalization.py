"""Conservative Unicode and whitespace normalization for medical text."""

from __future__ import annotations

import re
import unicodedata


_WHITESPACE = re.compile(r"\s+")
_PUNCTUATION = str.maketrans(
    {
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2015": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2026": "...",
    }
)


def normalize_text(value: str) -> str:
    """Normalize text without stripping medical symbols or unit notation."""

    normalized = unicodedata.normalize("NFC", value).casefold()
    normalized = normalized.translate(_PUNCTUATION)
    return _WHITESPACE.sub(" ", normalized).strip()
