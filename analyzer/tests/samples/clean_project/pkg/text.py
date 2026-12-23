"""Small text helpers."""

import re

_WORDS = re.compile(r"\w+")


def count_words(text: str) -> int:
    """Count word-like tokens."""
    return len(_WORDS.findall(text))
