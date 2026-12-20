"""Quote verification: does a quoted clause appear verbatim in the source document?

"Verbatim" here means the same characters in the same order, ignoring only whitespace differences
(line breaks from PDF extraction, double spaces) and our own [[page N]] markers. Nothing else is
forgiven: a changed word, dropped word or re-ordered phrase fails.
"""
import re

_PAGE = re.compile(r"\[\[page \d+\]\]")


def squash(text: str) -> str:
    """Collapse whitespace, drop page markers, and drop whitespace before closing punctuation."""
    text = _PAGE.sub(" ", text)
    text = re.sub(r"\s+", " ", text)
    return re.sub(r" (?=[,.;:)\]])", "", text).strip()


def is_verbatim(quote: str, source: str) -> bool:
    q = squash(quote)
    return bool(q) and q in squash(source)


def locate(quote: str, source: str) -> int:
    """Character offset of the quote in the squashed source, or -1."""
    q = squash(quote)
    return squash(source).find(q) if q else -1
