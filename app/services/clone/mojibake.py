"""Repair UTF-8 text that was wrongly decoded as Windows-1252 / Latin-1.

Some sites ship text that has been through this mistake several times, e.g.
``한국어`` shown as ``ÃƒÆ’Ã†â€™...``. The source page is already broken, so a
faithful clone is broken too; this undoes it before the page is saved.

Only byte sequences that form valid UTF-8 are decoded, so ordinary accented
text (``café``, ``Straße``, ``São Paulo``) is left alone.
"""

import re

# Characters Windows-1252 places in 0x80–0x9F (everything else maps to Latin-1).
_CP1252_EXTRA = (
    "\u0152\u0153\u0160\u0161\u0178\u017d\u017e\u0192\u02c6\u02dc\u2013\u2014"
    "\u2018\u2019\u201a\u201c\u201d\u201e\u2020\u2021\u2022\u2026\u2030\u2039"
    "\u203a\u20ac\u2122"
)
_CLS = "\u0080-\u00ff" + _CP1252_EXTRA

# A run of 2+ mojibake-range characters. Sites often collapse the NBSP byte
# (0xA0) to a plain space, which splits runs, so a space is accepted where an
# NBSP is the likely original: after "Ã" when a continuation-like char follows
# ("à" = C3 A0), or after "€" ("†" = E2 80 A0).
_RUN = re.compile(
    "(?:(?<=\u00c3) (?=[\u0080-\u00c2" + _CP1252_EXTRA + "])"
    "|(?<=\u20ac) (?=[" + _CLS + "])"
    "|[" + _CLS + "]){2,}"
)

_MAX_PASSES = 12


def _byte(ch: str) -> int | None:
    try:
        return ch.encode("cp1252")[0]
    except UnicodeEncodeError:
        code = ord(ch)
        return code if code < 256 else None


def _utf8_len(lead: int | None) -> int:
    if lead is None:
        return 0
    if 0xC2 <= lead <= 0xDF:
        return 2
    if 0xE0 <= lead <= 0xEF:
        return 3
    if 0xF0 <= lead <= 0xF4:
        return 4
    return 0


def _fix_run(match: re.Match) -> str:
    chars = match.group(0)
    data = [0xA0 if ch == " " else _byte(ch) for ch in chars]
    out: list[str] = []
    i, n = 0, len(chars)
    while i < n:
        size = _utf8_len(data[i])
        if size and i + size <= n:
            tail = data[i + 1 : i + size]
            if all(b is not None and 0x80 <= b <= 0xBF for b in tail):
                try:
                    out.append(bytes(data[i : i + size]).decode("utf-8"))
                    i += size
                    continue
                except UnicodeDecodeError:
                    pass
        out.append(chars[i])
        i += 1
    return "".join(out)


def repair_mojibake(text: str) -> str:
    """Undo repeated UTF-8→cp1252 mis-decoding; returns text unchanged if clean."""
    if not text or not _RUN.search(text):
        return text
    for _ in range(_MAX_PASSES):
        fixed = _RUN.sub(_fix_run, text)
        if fixed == text:
            break
        text = fixed
    return text
