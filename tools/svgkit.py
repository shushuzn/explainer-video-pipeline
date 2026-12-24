#!/usr/bin/env python3
"""Shared pure helpers for SVG rendering (used by both main visuals and covers)."""
from __future__ import annotations

import html


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def estimate_text_width(text, size, letter_spacing=0.0, mono=False) -> float:
    """Estimate rendered SVG text width across CJK/Latin fonts (deliberately conservative)."""
    total = 0.0
    for ch in str(text):
        if ch == " ":
            total += (0.60 if mono else 0.32) * size
        elif ord(ch) > 0x2E7F:
            total += size
        elif mono:
            total += 0.62 * size
        elif ch.isupper() or ch.isdigit():
            total += 0.64 * size
        elif ch.isalpha():
            total += 0.56 * size
        else:
            total += 0.44 * size
        total += letter_spacing
    return total


def wrap_text(text, limit: int) -> list[str]:
    """Split a CJK/Latin string into lines of roughly ``limit`` characters (word-aware)."""
    text = str(text)
    if len(text) <= limit:
        return [text]
    words = []
    for tok in text.split(" "):
        while len(tok) > limit:
            words.append(tok[:limit])
            tok = tok[limit:]
        words.append(tok)
    lines, cur = [], ""
    for w in words:
        cand = (cur + " " + w).strip() if cur else w
        if len(cand) <= limit or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines
