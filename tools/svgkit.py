#!/usr/bin/env python3
"""Shared pure helpers for SVG rendering (used by both main visuals and covers)."""
from __future__ import annotations

import html


def esc(s) -> str:
    return html.escape(str(s), quote=True)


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
