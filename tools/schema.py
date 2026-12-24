#!/usr/bin/env python3
"""Structural + semantic validation for script.json against script.schema.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from relations import validate_layout_relation  # noqa: E402
from theme import LIGHT_THEMES, get_theme  # noqa: E402

SCHEMA_PATH = ROOT / "script.schema.json"


class ScriptValidationError(ValueError):
    """Raised when script.json violates the schema or semantic constraints."""


def _spoken(text: str, pronunciations: dict) -> str:
    for k in sorted(pronunciations or {}, key=len, reverse=True):
        text = text.replace(k, pronunciations[k])
    return text


def _item_count(layout: dict) -> int | None:
    typ = layout.get("type")
    if typ in ("cards", "split", "list", "layers", "flow"):
        return len(layout.get("items") or [])
    if typ == "cycle":
        return len(layout.get("nodes") or [])
    if typ == "grid":
        return len(layout.get("quadrants") or [])
    if typ == "axis":
        return len(layout.get("markers") or [])
    return None


def validate_script(script: dict) -> None:
    errors: list[str] = []
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    for err in sorted(validator.iter_errors(script), key=lambda e: list(e.absolute_path)):
        path = ".".join(str(p) for p in err.absolute_path) or "(root)"
        errors.append(f"schema {path}: {err.message}")

    if not errors:
        act = script.get("activity") or {}
        theme = act.get("theme") or "paper"
        if theme not in LIGHT_THEMES:
            errors.append(f"activity.theme={theme!r} 不是亮色主题；可选 {list(LIGHT_THEMES)}")
        else:
            try:
                get_theme(theme)
            except ValueError as exc:
                errors.append(str(exc))

        pr = script.get("pronunciations") or {}
        seen_ids: set[str] = set()
        for sc in (script.get("video") or {}).get("scenes", []):
            sid = sc.get("id")
            if sid in seen_ids:
                errors.append(f"scene id 重复: {sid}")
            seen_ids.add(sid)
            spoken = _spoken(sc.get("voice", ""), pr)
            for key, marker in (sc.get("beats") or {}).items():
                if _spoken(str(marker), pr) not in spoken:
                    errors.append(f"scene {sid}: beats.{key}={marker!r} 不是旁白子串（发音替换后）")
            cap_mark = sc.get("caption_mark", "")
            if _spoken(str(cap_mark), pr) not in spoken:
                errors.append(f"scene {sid}: caption_mark={cap_mark!r} 不是旁白子串（发音替换后）")
            layout = sc.get("layout") or {}
            errors.extend(validate_layout_relation(sc))
            need = _item_count(layout)
            if need is not None and len(sc.get("beats") or {}) < need:
                errors.append(
                    f"scene {sid}: layout={layout.get('type')} 有 {need} 个条目，但只有 "
                    f"{len(sc.get('beats') or {})} 个 beat；请为每个条目提供独立 beat"
                )
            if layout.get("type") == "flow" and len(layout.get("items") or []) < 2:
                errors.append(f"scene {sid}: flow 至少需要 2 个递进步骤")

    if errors:
        raise ScriptValidationError("script.json 校验失败：\n- " + "\n- ".join(errors))


if __name__ == "__main__":
    data = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    validate_script(data)
    print(json.dumps({"status": "ok", "scenes": len(data["video"]["scenes"])}, ensure_ascii=False))
