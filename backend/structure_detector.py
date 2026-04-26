import re
from typing import Literal

BULLET_CHARS: frozenset[str] = frozenset("•·○◦▪▸►→▶◆■□✓✗✔✘")

# Matches numbered items: "1. text", "2) text", "10. text"
NUMBERED_RE = re.compile(r"^\d{1,3}[.)]\s+(.+)")


def is_bullet(text: str) -> bool:
    """True for bullet-char lines and -/* /+ style bullets. Does NOT match numbered patterns."""
    s = text.strip()
    if not s:
        return False
    if s[0] in BULLET_CHARS:
        return True
    if s[0] in "-*+" and len(s) > 1 and s[1] == " ":
        return True
    return False


def is_numbered_heading(
    text: str,
    is_bold: bool,
    font_size: float,
    body_size: float,
) -> bool:
    """True when a numbered line is a section heading, not a list item.

    Criteria: matches "1. Short Title", is visually prominent (bold or large font),
    is short (< 80 chars), and does not end with a sentence-terminating period.
    """
    s = text.strip()
    if not NUMBERED_RE.match(s):
        return False
    return (
        len(s) < 80
        and (is_bold or font_size >= body_size * 1.15)
        and not s.rstrip().endswith(".")
    )


def is_numbered_list(text: str) -> bool:
    """True if the text looks like a numbered list item (structural check only).

    Caller must check is_numbered_heading first — this is the fallback.
    """
    return bool(NUMBERED_RE.match(text.strip()))


def is_heading(
    text: str,
    font_size: float,
    body_size: float,
    is_bold: bool,
) -> bool:
    """True for non-numbered headings detected by font size or bold styling."""
    s = text.strip()
    if not s or is_bullet(s) or NUMBERED_RE.match(s):
        return False
    size_criterion = font_size >= body_size * 1.15
    bold_criterion = is_bold and len(s) < 120 and not s.rstrip().endswith(".")
    return size_criterion or bold_criterion


LineKind = Literal["heading", "numbered_heading", "numbered_list", "bullet", "body"]


def classify_line(
    text: str,
    font_size: float,
    body_size: float,
    is_bold: bool,
) -> LineKind:
    """Classify a single extracted PDF line.

    Priority order matters: bullet check before numbered-heading, heading last.
    """
    if not text.strip():
        return "body"
    if is_bullet(text):
        return "bullet"
    if is_numbered_heading(text, is_bold, font_size, body_size):
        return "numbered_heading"
    if is_numbered_list(text):
        return "numbered_list"
    if is_heading(text, font_size, body_size, is_bold):
        return "heading"
    return "body"


def clean_bullet_text(text: str) -> str:
    """Strip leading bullet character (not numbers — those are handled separately)."""
    s = text.strip()
    s = re.sub(r"^[•·○◦▪▸►→▶◆■□✓✗✔✘]\s*", "", s)
    s = re.sub(r"^[-*+]\s+", "", s)
    return s.strip()


def strip_numbered_prefix(text: str) -> str:
    """Remove the '1. ' or '2) ' prefix from a numbered list item.

    Used for numbered_list lines only. numbered_heading lines keep their prefix.
    """
    return re.sub(r"^\d{1,3}[.)]\s+", "", text.strip()).strip()
