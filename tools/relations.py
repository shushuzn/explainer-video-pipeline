#!/usr/bin/env python3
"""Relationship semantics for layouts: distinguish parallel (并列) from progressive (递进).

Every non-hero scene must declare ``layout.relation``. Layouts whose visual language
uses arrows or ordered stages accept only their matching relation; this stops a
parallel list of causes/categories from being drawn as a sequential flow (and vice versa).
"""
from __future__ import annotations

VALID_RELATIONS = {
    "parallel": "并列",
    "progressive": "递进",
    "hierarchical": "层级",
    "sequence": "序列",
    "cycle": "循环",
    "contrast": "对照",
    "quantitative": "量化",
    "continuous": "连续",
}

# relation -> allowed layout.type values for non-hero scenes.
LAYOUT_RELATIONS = {
    "hero": None,  # opening scene; no relationship badge required
    "cards": {"parallel"},
    "split": {"parallel"},
    "list": {"parallel"},
    "bars": {"quantitative"},
    "formula": {"parallel"},
    "compare": {"contrast"},
    "table": {"contrast", "parallel"},
    "chain": {"sequence"},
    "layers": {"hierarchical"},
    "flow": {"progressive"},
    "cycle": {"cycle"},
    "grid": {"parallel", "contrast"},
    "axis": {"continuous", "progressive"},
    "closing": {"parallel"},
}

ADVICE = {
    "parallel": "并列概念/因素/分类/要点请用 cards、list、grid、table 或 closing（不要用带箭头的 flow）",
    "progressive": "有先后顺序的步骤/时间/因果递进请用 flow；层级递进用 layers；连续尺度用 axis",
    "hierarchical": "层级/逐级展开请用 layers（relation=hierarchical）",
    "sequence": "重复单元/固定序列请用 chain（relation=sequence）",
    "cycle": "闭环循环请用 cycle（relation=cycle）",
    "contrast": "两方对照请用 compare 或 table（relation=contrast）",
    "quantitative": "分量/数值对比请用 bars（relation=quantitative）",
    "continuous": "连续谱/数轴请用 axis（relation=continuous 或 progressive）",
}


RELATION_LABELS = VALID_RELATIONS


def relation_label(relation: str | None) -> str:
    return RELATION_LABELS.get((relation or "").strip(), "")


def validate_layout_relation(scene: dict) -> list[str]:
    """Return human-readable errors for a scene's layout.type / layout.relation pair."""
    layout = scene.get("layout") or {}
    typ = layout.get("type")
    relation = (layout.get("relation") or "").strip()
    if typ not in LAYOUT_RELATIONS:
        return [f"scene {scene.get('id')} has invalid layout.type: {typ}"]
    allowed = LAYOUT_RELATIONS[typ]
    if allowed is None:  # hero
        if relation and relation not in VALID_RELATIONS:
            return [f"scene {scene.get('id')} has unknown layout.relation: {relation}"]
        return []
    if not relation:
        expect = "/".join(sorted(allowed))
        return [f"scene {scene.get('id')} layout={typ} 缺少 layout.relation；该版式只接受 {expect}（{ADVICE.get(next(iter(allowed)), '')}）"]
    if relation not in VALID_RELATIONS:
        return [f"scene {scene.get('id')} layout.relation={relation!r} 不在 {sorted(VALID_RELATIONS)} 中"]
    if relation not in allowed:
        allowed_txt = "/".join(sorted(allowed))
        return [
            f"scene {scene.get('id')} 关系与版式不匹配：layout={typ} 表示「{relation_label(next(iter(allowed)))}」关系，"
            f"不能声明 relation={relation}（「{relation_label(relation)}」）。{ADVICE.get(relation, '')}；"
            f"若保持 {typ}，只能使用 relation={allowed_txt}。"
        ]
    return []


def assert_layout_relations(script: dict) -> None:
    """Raise ValueError listing all relation errors across the script."""
    errors = []
    for scene in (script.get("video") or {}).get("scenes", []):
        errors.extend(validate_layout_relation(scene))
    if errors:
        raise ValueError("版式关系校验失败：\n- " + "\n- ".join(errors))


if __name__ == "__main__":
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    data = json.loads((root / "script.json").read_text(encoding="utf-8"))
    errs = []
    for sc in data["video"]["scenes"]:
        errs.extend(validate_layout_relation(sc))
    print(json.dumps({"status": "ok" if not errs else "error", "errors": errs}, ensure_ascii=False, indent=2))
    raise SystemExit(1 if errs else 0)