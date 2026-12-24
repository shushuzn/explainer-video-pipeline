#!/usr/bin/env python3
"""Placeholder gate: block verify / render / mp4 / covers / meta while template placeholders remain."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "script.json"

# Structural keys / enum values that are not user-visible copy and must not be scanned.
SKIP_KEYS = {"slug", "id", "type", "theme", "motif", "repeat", "kind", "placeholder"}

# Human-visible placeholder markers. Keep this list generic and content-agnostic:
# no topic-specific strings belong here.
PLACEHOLDER_RULES = (
    ("模板变量未替换", re.compile(r"\{\{[^{}\n]{1,120}\}\}")),
    ("占位字样", re.compile(r"占位")),
    ("待补充标记", re.compile(r"(?:待填|待补(?:充)?|待定|待完善|未完待续)|\b(?:TODO|TBD|FIXME|placeholder)\b", re.I)),
    ("替换提示未删除", re.compile(r"替换(?:为|成)你的内容|填入你的内容")),
    ("示例文案", re.compile(r"示例(?:标题|文案|内容|描述|数据)")),
    ("模板提示语", re.compile(r"这里是.{0,16}(?:模板|占位|示例)")),
    ("模板占位词", re.compile(r"模板(?:场景|标题|文案|内容)")),
)


class PlaceholderError(RuntimeError):
    """Raised when template placeholders are present in a delivery-bound stage."""


def load_script() -> dict:
    return json.loads(SCRIPT.read_text(encoding="utf-8"))


def _walk(obj, path: str, hits: list[dict]):
    if isinstance(obj, str):
        for rule, pat in PLACEHOLDER_RULES:
            m = pat.search(obj)
            if m:
                start = max(0, m.start() - 10)
                snippet = obj[start:m.end() + 14].replace("\n", " ").strip()
                hits.append({"path": path, "rule": rule, "match": m.group(0), "snippet": snippet})
        return
    if isinstance(obj, list):
        for i, item in enumerate(obj):
            _walk(item, f"{path}[{i}]", hits)
        return
    if isinstance(obj, dict):
        for key, val in obj.items():
            if key in SKIP_KEYS:
                continue
            child = f"{path}.{key}" if path else key
            _walk(val, child, hits)


def find_placeholders(script: dict | None = None) -> list[dict]:
    """Return all placeholder findings: explicit flag plus user-visible placeholder text."""
    script = load_script() if script is None else script
    hits: list[dict] = []
    flag = script.get("placeholder")
    if flag is not False or (script.get("activity") or {}).get("placeholder") is True:
        if flag is True:
            hits.append({"path": "placeholder", "rule": "模板占位标记", "match": "placeholder=true", "snippet": "脚本标记为模板占位"})
        elif (script.get("activity") or {}).get("placeholder") is True:
            hits.append({"path": "activity.placeholder", "rule": "模板占位标记", "match": "activity.placeholder=true", "snippet": "活动标记为模板占位"})
        else:
            hits.append({"path": "placeholder", "rule": "缺少生产标记", "match": "placeholder!=false",
                         "snippet": "生产脚本必须显式写入 \"placeholder\": false（不能缺省或使用真值）"})
    _walk(script, "", hits)
    return hits


def format_hits(hits: list[dict], limit: int = 8) -> str:
    preview = "; ".join(f"{h['path']} [{h['rule']}] {h['snippet']!r}" for h in hits[:limit])
    more = f"; 另有 {len(hits) - limit} 处" if len(hits) > limit else ""
    return f"{len(hits)} 处占位符: {preview}{more}"


def assert_no_placeholders(action: str = "进入交付", script: dict | None = None) -> None:
    hits = find_placeholders(script)
    if hits:
        raise PlaceholderError(
            f"检测到{format_hits(hits)}。禁止{action}：请替换全部占位文案，并在生产 script.json 中"
            "显式写入 \"placeholder\": false（模板才使用 true）后再运行（status 会显示 BLOCKED）。"
        )


if __name__ == "__main__":
    found = find_placeholders()
    print(json.dumps({"status": "blocked" if found else "ok", "count": len(found), "hits": found}, ensure_ascii=False, indent=2))
    raise SystemExit(1 if found else 0)