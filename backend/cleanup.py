import re

# Maps garbled PDF encoding chars to their correct strings.
# Common cause: PDF fonts using ligature glyphs mapped to wrong Unicode code points.
# Add entries here as you encounter more encoding issues in your PDFs.
CHAR_REPLACEMENTS: dict[str, str] = {
    # ── User-reported academic PDF ligature issues ───────────────────────────
    "Ɵ": "ti",   # U+019F  organizaƟon, effecƟve, communicaƟon
    "Ʃ": "tt",   # U+01A9  beƩer, boƩom  (ESH — was wrongly Ƣ U+01A2 in v1)
    "ʃ": "tt",   # U+0283  lowercase esh — mid-sentence variant of above
    "ƞ": "tf",   # U+019E  plaƞorm → platform, straighƞorward → straightforward
    "Ō": "ft",   # U+014C  oŌen → often, shiŌ → shift, soŌ → soft
    "ō": "ft",   # U+014D  lowercase variant
    "ŏ": "o",    # U+014F  isolated stray character
    # ── Standard Unicode ligature block (U+FB00–U+FB06) ─────────────────────
    "ﬀ": "ff",
    "ﬁ": "fi",
    "ﬂ": "fl",
    "ﬃ": "ffi",
    "ﬄ": "ffl",
    "ﬅ": "ft",
    "ﬆ": "st",
    # ── Smart / curly quotes → ASCII ─────────────────────────────────────────
    "‘": "'",   # left single quote
    "’": "'",   # right single quote
    "“": '"',   # left double quote
    "”": '"',   # right double quote
    # ── Dashes ───────────────────────────────────────────────────────────────
    "–": "-",   # en dash
    "—": "--",  # em dash
    # ── Whitespace variants ───────────────────────────────────────────────────
    " ": " ",   # non-breaking space
    "­": "",    # soft hyphen (invisible — remove)
    "​": "",    # zero-width space
}


def normalize_unicode(text: str) -> tuple[str, int]:
    """Apply CHAR_REPLACEMENTS. Returns (cleaned_text, number_of_chars_replaced)."""
    total = 0
    for char, replacement in CHAR_REPLACEMENTS.items():
        total += text.count(char)            # count BEFORE replace (after = always 0)
        text = text.replace(char, replacement)
    return text, total


def fix_common_pdf_encoding(text: str) -> str:
    """Regex-level fixes that character substitution cannot handle."""
    text = re.sub(r"-\n\s*", " ", text)      # rejoin words broken by hyphenation across lines
    text = re.sub(r" {2,}", " ", text)        # collapse multiple spaces to one
    return text


def normalize_spacing(text: str) -> str:
    """Collapse runs of 3+ blank lines down to 2, keeping intentional paragraph gaps."""
    return re.sub(r"\n{3,}", "\n\n", text)


def repair_bullet_linebreaks(text: str) -> str:
    """Insert a newline before any bullet char that appears mid-sentence (not at line start).

    Fixes: "responsibilities. • Prevents overlapping" →
           "responsibilities.\n• Prevents overlapping"
    """
    return re.sub(r"(?<=[^\n])([•·○◦▪▸►→▶◆■□✓✗✔✘])", r"\n\1", text)


def clean_page_text(text: str) -> tuple[str, int]:
    """Full cleanup pipeline for a raw page string. Returns (cleaned_text, chars_fixed_count)."""
    text, count = normalize_unicode(text)
    text = fix_common_pdf_encoding(text)
    text = repair_bullet_linebreaks(text)
    text = normalize_spacing(text)
    return text, count
