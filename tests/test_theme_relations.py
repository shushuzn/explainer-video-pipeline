import copy
import json

import pytest

from relations import validate_layout_relation
from theme import LIGHT_THEMES, get_theme


@pytest.mark.parametrize("name", LIGHT_THEMES)
def test_light_theme_contrast_and_tokens(name):
    th = get_theme(name)
    for key in ("bg", "card", "ink", "ink2", "muted", "rule", "row_alt", "on_accent",
                "soft_red", "soft_gold", "soft_blue", "grid", "bg_top", "bg_bot", "glow"):
        assert key in th, (name, key)


@pytest.mark.parametrize("name", ["ink", "blueprint", "dark", "midnight", ""])
def test_dark_or_unknown_theme_rejected(name):
    with pytest.raises(ValueError):
        get_theme(name)


def test_schema_theme_enum_syncs_with_light_themes(root):
    schema = json.loads((root / "script.schema.json").read_text(encoding="utf-8"))
    assert schema["properties"]["activity"]["properties"]["theme"]["enum"] == list(LIGHT_THEMES)


@pytest.mark.parametrize("layout_type,relation", [
    ("cards", "parallel"), ("cards", "progressive"),
    ("flow", "progressive"), ("flow", "parallel"),
    ("layers", "hierarchical"), ("layers", "parallel"),
    ("chain", "sequence"), ("chain", "parallel"),
    ("cycle", "cycle"), ("cycle", "progressive"),
    ("compare", "contrast"), ("compare", "parallel"),
    ("table", "contrast"), ("table", "parallel"), ("table", "progressive"),
    ("grid", "parallel"), ("grid", "contrast"), ("grid", "progressive"),
    ("axis", "continuous"), ("axis", "progressive"), ("axis", "parallel"),
    ("bars", "quantitative"), ("bars", "parallel"),
    ("closing", "parallel"), ("closing", "progressive"),
    ("list", "parallel"), ("split", "parallel"), ("formula", "parallel"),
])
def test_relation_matrix(layout_type, relation):
    scene = {"id": "s", "layout": {"type": layout_type, "relation": relation}}
    errs = validate_layout_relation(scene)
    allowed = relation in {
        "cards": {"parallel"}, "split": {"parallel"}, "list": {"parallel"}, "formula": {"parallel"},
        "closing": {"parallel"}, "flow": {"progressive"}, "layers": {"hierarchical"},
        "chain": {"sequence"}, "cycle": {"cycle"}, "compare": {"contrast"},
        "table": {"contrast", "parallel"}, "grid": {"contrast", "parallel"},
        "axis": {"continuous", "progressive"}, "bars": {"quantitative"},
    }[layout_type]
    assert (not errs) == allowed, (layout_type, relation, errs)


def test_hero_skips_relation_and_non_hero_requires_it():
    assert validate_layout_relation({"layout": {"type": "hero"}}) == []
    errs = validate_layout_relation({"id": "x", "layout": {"type": "cards"}})
    assert errs and "relation" in errs[0]
