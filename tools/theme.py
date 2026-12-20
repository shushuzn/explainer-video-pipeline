"""Shared visual themes for the template SVG and PNG covers (select via activity.theme)."""

THEMES = {
    "paper": {
        "bg": "#f4efe3", "bg_top": "#f8f3e8", "bg_bot": "#ebe2d0", "glow": "#fff7df", "glow_op": "0.85",
        "card": "#fffdf8", "ink": "#1d2635", "ink2": "#344054", "muted": "#6d7684", "rule": "#cfc6b4",
        "track": "#e9e2d4", "grid": "#1d2635", "accents": ["#d34a32", "#2f5fb3", "#b98525", "#2f8573"],
        "soft_blue": "#dbe6f6", "soft_gold": "#f5e7c2", "soft_red": "#f5d8cf",
        "blue_from": "#d7e4f8", "blue_to": "#bcd1f1", "red_from": "#e96a50", "red_to": "#cc432c",
        "shadow": "#2b2116", "shadow_op": "0.11",
    },
    "ink": {
        "bg": "#0f141c", "bg_top": "#161d29", "bg_bot": "#0b1017", "glow": "#5b8def", "glow_op": "0.22",
        "card": "#182130", "ink": "#f2eee3", "ink2": "#cfd5de", "muted": "#8f9aab", "rule": "#334052",
        "track": "#263142", "grid": "#9fb4d0", "accents": ["#ff6b57", "#6aa9ff", "#f2c14e", "#5fd0b0"],
        "soft_blue": "#1f3a5c", "soft_gold": "#4a3d1f", "soft_red": "#4a2624",
        "blue_from": "#2a4d7a", "blue_to": "#1e3a5f", "red_from": "#b84536", "red_to": "#8e2e24",
        "shadow": "#000000", "shadow_op": "0.35",
    },
    "blueprint": {
        "bg": "#0e2a44", "bg_top": "#123656", "bg_bot": "#0a2238", "glow": "#8ecae6", "glow_op": "0.20",
        "card": "#12395c", "ink": "#eef7ff", "ink2": "#b9d6ef", "muted": "#82aed0", "rule": "#3c6d92",
        "track": "#1c4a70", "grid": "#a8d4f0", "accents": ["#ffb703", "#fb8500", "#8ecae6", "#90e0a0"],
        "soft_blue": "#164a72", "soft_gold": "#4b3d1b", "soft_red": "#4d2c1d",
        "blue_from": "#1e5b87", "blue_to": "#164a72", "red_from": "#c2571a", "red_to": "#8f3d10",
        "shadow": "#04121f", "shadow_op": "0.35",
    },
    "sage": {
        "bg": "#eef1e6", "bg_top": "#f6f8f0", "bg_bot": "#dfe6d3", "glow": "#fffbe8", "glow_op": "0.80",
        "card": "#fbfcf6", "ink": "#1f2d24", "ink2": "#35473b", "muted": "#68796d", "rule": "#c6d1c0",
        "track": "#dfe6d5", "grid": "#1f2d24", "accents": ["#3f7d58", "#b5651d", "#2f6f9f", "#8a5a9e"],
        "soft_blue": "#d9e8ef", "soft_gold": "#efe6c8", "soft_red": "#f0d9cf",
        "blue_from": "#cfe2ec", "blue_to": "#b3d0de", "red_from": "#d3896b", "red_to": "#b26145",
        "shadow": "#1d2a20", "shadow_op": "0.12",
    },
    "sunset": {
        "bg": "#f7ece4", "bg_top": "#fbf3ed", "bg_bot": "#efd9cc", "glow": "#fff2d6", "glow_op": "0.85",
        "card": "#fffaf5", "ink": "#2e2330", "ink2": "#4a3a4d", "muted": "#80707f", "rule": "#d8c3b8",
        "track": "#ead8cd", "grid": "#2e2330", "accents": ["#c94c3b", "#6a4c93", "#c9822b", "#2f7f73"],
        "soft_blue": "#e1d9ef", "soft_gold": "#f3e3c4", "soft_red": "#f3d6cd",
        "blue_from": "#d6cbe9", "blue_to": "#b9a9d8", "red_from": "#db7b63", "red_to": "#b9533b",
        "shadow": "#33201a", "shadow_op": "0.12",
    },
}


def get_theme(name):
    return THEMES.get(name or "paper", THEMES["paper"])
