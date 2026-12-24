#!/usr/bin/env python3
"""Shared LIGHT-ONLY visual themes for the template SVG and PNG covers.

The template requirement is a bright background. Only palettes whose background
relative luminance is high and whose ink contrast is strong are accepted; dark
themes are not defined. Select via activity.theme.
"""

THEMES = {
    "paper": {
        "bg": "#f4efe3", "bg_top": "#f8f3e8", "bg_bot": "#ebe2d0", "glow": "#fff7df", "glow_op": "0.85",
        "card": "#fffdf8", "ink": "#1d2635", "ink2": "#344054", "muted": "#6d7684", "rule": "#cfc6b4",
        "row_alt": "#f6f0e4", "on_accent": "#fffaf0", "track": "#e9e2d4", "grid": "#1d2635", "accents": ["#d34a32", "#2f5fb3", "#b98525", "#2f8573"],
        "soft_blue": "#dbe6f6", "soft_gold": "#f5e7c2", "soft_red": "#f5d8cf",
        "blue_from": "#d7e4f8", "blue_to": "#bcd1f1", "red_from": "#e96a50", "red_to": "#cc432c",
        "shadow": "#2b2116", "shadow_op": "0.11",
    },
    "sage": {
        "bg": "#eef1e6", "bg_top": "#f6f8f0", "bg_bot": "#dfe6d3", "glow": "#fffbe8", "glow_op": "0.80",
        "card": "#fbfcf6", "ink": "#1f2d24", "ink2": "#35473b", "muted": "#68796d", "rule": "#c6d1c0",
        "row_alt": "#f0f4e8", "on_accent": "#fffaf0", "track": "#dfe6d5", "grid": "#1f2d24", "accents": ["#3f7d58", "#b5651d", "#2f6f9f", "#8a5a9e"],
        "soft_blue": "#d9e8ef", "soft_gold": "#efe6c8", "soft_red": "#f0d9cf",
        "blue_from": "#cfe2ec", "blue_to": "#b3d0de", "red_from": "#d3896b", "red_to": "#b26145",
        "shadow": "#1d2a20", "shadow_op": "0.12",
    },
    "sunset": {
        "bg": "#f7ece4", "bg_top": "#fbf3ed", "bg_bot": "#efd9cc", "glow": "#fff2d6", "glow_op": "0.85",
        "card": "#fffaf5", "ink": "#2e2330", "ink2": "#4a3a4d", "muted": "#80707f", "rule": "#d8c3b8",
        "row_alt": "#fbf2ea", "on_accent": "#fffaf0", "track": "#ead8cd", "grid": "#2e2330", "accents": ["#c94c3b", "#6a4c93", "#c9822b", "#2f7f73"],
        "soft_blue": "#e1d9ef", "soft_gold": "#f3e3c4", "soft_red": "#f3d6cd",
        "blue_from": "#d6cbe9", "blue_to": "#b9a9d8", "red_from": "#db7b63", "red_to": "#b9533b",
        "shadow": "#33201a", "shadow_op": "0.12",
    },
    "sky": {
        "bg": "#eaf3fb", "bg_top": "#f6fbff", "bg_bot": "#dbe9f6", "glow": "#ffffff", "glow_op": "0.90",
        "card": "#fbfdff", "ink": "#12263a", "ink2": "#2c445c", "muted": "#60778d", "rule": "#b9cfe2",
        "row_alt": "#eef6fd", "on_accent": "#fffaf0", "track": "#dce9f5", "grid": "#12263a", "accents": ["#c2412d", "#245ea8", "#a9751a", "#1f7f70"],
        "soft_blue": "#d6e8f8", "soft_gold": "#f5e8c4", "soft_red": "#f6d9d1",
        "blue_from": "#d5e6f7", "blue_to": "#b8d3ee", "red_from": "#e56b52", "red_to": "#c7462f",
        "shadow": "#0b2236", "shadow_op": "0.10",
    },
    "lilac": {
        "bg": "#f2effa", "bg_top": "#faf8ff", "bg_bot": "#e5dff3", "glow": "#ffffff", "glow_op": "0.88",
        "card": "#fdfcff", "ink": "#241d33", "ink2": "#3c334f", "muted": "#736987", "rule": "#cfc5df",
        "row_alt": "#f6f3fc", "on_accent": "#fffaf0", "track": "#e4dcf0", "grid": "#241d33", "accents": ["#b8443a", "#4357a6", "#9a711a", "#2f7d70"],
        "soft_blue": "#dfdcf5", "soft_gold": "#f4e7c5", "soft_red": "#f4d8d1",
        "blue_from": "#dfdaf5", "blue_to": "#c7bfe8", "red_from": "#df725e", "red_to": "#bd4a39",
        "shadow": "#1e1730", "shadow_op": "0.10",
    },
}

LIGHT_THEMES = tuple(THEMES.keys())


def _srgb_channel(v: float) -> float:
    v = max(0.0, min(1.0, v))
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def _relative_luminance(color: str) -> float:
    h = color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return 0.2126 * _srgb_channel(r) + 0.7152 * _srgb_channel(g) + 0.0722 * _srgb_channel(b)


def _contrast(a: str, b: str) -> float:
    la, lb = _relative_luminance(a), _relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def assert_light_palette(name: str) -> dict:
    """Reject dark/unreadable themes: bright background and strong ink contrast are mandatory."""
    if name not in THEMES:
        raise ValueError(f"theme {name!r} 不是亮色主题；模板只允许亮色主题：{list(LIGHT_THEMES)}")
    th = THEMES[name]
    bg_l = _relative_luminance(th["bg"])
    contrast = _contrast(th["bg"], th["ink"])
    if bg_l < 0.72 or contrast < 7.0:
        raise ValueError(
            f"theme {name!r} 不符合亮色模板要求：背景亮度 {bg_l:.3f}（需 ≥0.72），正文对比度 {contrast:.2f}（需 ≥7.0）"
        )
    muted_contrast = _contrast(th["muted"], th["card"])
    if muted_contrast < 4.4:
        raise ValueError(
            f"theme {name!r} 次要文字对比度不足：muted/card={muted_contrast:.2f}（需 ≥4.4）"
        )
    accent_min = min(_contrast(th["on_accent"], a) for a in th["accents"])
    if accent_min < 3.0:
        raise ValueError(
            f"theme {name!r} 强调色上的文字对比度不足：on_accent/accents 最低 {accent_min:.2f}（需 ≥3.0，粗体大字）"
        )
    return th


def get_theme(name):
    if name is None:
        name = "paper"
    return assert_light_palette(str(name).strip())
