import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))


@pytest.fixture(scope="session")
def root():
    return ROOT


@pytest.fixture
def template_script():
    return json.loads((ROOT / "script.json").read_text(encoding="utf-8"))


@pytest.fixture
def prod_script(template_script):
    """Template copy turned into a minimal clean production script for gate tests."""
    data = json.loads(json.dumps(template_script))
    data["placeholder"] = False
    data["activity"]["slug"] = "ci-sample"
    data["activity"]["title"] = "测试主题"
    data["activity"]["subtitle"] = "用于自动化测试的干净脚本"
    data["activity"]["intro"] = "这是一段可直接交付的测试简介。"
    data["activity"]["cover_formula"] = "核心结论"
    data["activity"]["cover_chips"] = ["要点一", "要点二", "要点三"]
    data["activity"]["cover_kicker"] = "讲解视频"
    if "format" in data["activity"]:
        data["activity"]["format"] = "讲解视频"
    for sc in data["video"]["scenes"]:
        sc["label"] = sc["label"].replace("模板", "").strip() or "章节"
        sc["voice"] = "测试旁白" + sc["id"].replace("-", "")
        sc["captions"] = ["测试字幕一", "测试字幕二"]
        sc["caption_mark"] = "测试旁白"
        sc["beats"] = {k: "测试旁白" for k in sc["beats"]}
        for key in ("title", "formula", "formula_note", "note", "headline", "center", "bracket_label",
                    "repeat", "kicker", "footer", "left_label", "right_label"):
            if key in sc["layout"]:
                sc["layout"][key] = "测试要点"
        for key in ("items", "points", "columns"):
            if key in sc["layout"]:
                rows = sc["layout"][key]
                for i in range(len(rows)):
                    if isinstance(rows[i], str):
                        rows[i] = "测试要点"
                    elif isinstance(rows[i], dict):
                        rows[i] = {**rows[i], "title": "测试要点", "text": "测试说明", "label": "测试要点"}
        if "rows" in sc["layout"]:
            sc["layout"]["rows"] = [["测试", "测试", "测试"] for _ in sc["layout"]["rows"]]
        for key in ("quadrants", "nodes"):
            if key in sc["layout"]:
                sc["layout"][key] = [{"title": "测试要点", "text": "测试说明"} for _ in sc["layout"][key]]
        if "markers" in sc["layout"]:
            sc["layout"]["markers"] = [{**m, "label": "测试节点", "note": "测试说明"} for m in sc["layout"]["markers"]]
        if "units" in sc["layout"]:
            sc["layout"]["units"] = ["测试单元" for _ in sc["layout"]["units"]]
        if sc["layout"].get("type") == "compare":
            sc["layout"]["left"] = {"title": "测试A", "text": "测试说明"}
            sc["layout"]["right"] = {"title": "测试B", "text": "测试说明"}
            sc["layout"]["conclusion"] = "测试结论"
    return data
