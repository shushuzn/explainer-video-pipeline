import json
import time

import pytest

import covers
from manifest import BuildManifest
from svgkit import esc, wrap_text
from visuals import _fit


def test_manifest_hash_freshness_ignores_mtime(tmp_path):
    root = tmp_path
    (root / "build").mkdir()
    inp = root / "a.txt"
    out = root / "out.txt"
    inp.write_text("one", encoding="utf-8")
    out.write_text("result", encoding="utf-8")
    mf = BuildManifest(root)
    mf.mark("stage", [inp], [out])
    assert mf.fresh("stage", [inp], [out]) == (True, "hash ok")

    # Same content, newer mtime: still fresh.
    time.sleep(0.01)
    inp.write_text("one", encoding="utf-8")
    assert BuildManifest(root).fresh("stage", [inp], [out])[0]

    # Content change with the same byte length: must invalidate.
    inp.write_text("two", encoding="utf-8")
    ok, why = BuildManifest(root).fresh("stage", [inp], [out])
    assert not ok and why == "inputs changed"


def test_manifest_detects_missing_or_resized_output(tmp_path):
    (tmp_path / "build").mkdir()
    inp, out = tmp_path / "a.txt", tmp_path / "o.txt"
    inp.write_text("x", encoding="utf-8")
    out.write_text("12345", encoding="utf-8")
    mf = BuildManifest(tmp_path)
    mf.mark("s", [inp], [out])
    out.write_text("1234", encoding="utf-8")
    assert not BuildManifest(tmp_path).fresh("s", [inp], [out])[0]
    out.unlink()
    assert not BuildManifest(tmp_path).fresh("s", [inp], [out])[0]


def test_manifest_tracks_new_optional_input(tmp_path):
    (tmp_path / "build").mkdir()
    inp, out = tmp_path / "a.txt", tmp_path / "o.txt"
    inp.write_text("x", encoding="utf-8")
    out.write_text("y", encoding="utf-8")
    mf = BuildManifest(tmp_path)
    opt = tmp_path / "optional.svg"
    mf.mark("s", [inp, opt], [out])
    assert mf.fresh("s", [inp, opt], [out])[0]
    opt.write_text("<svg/>", encoding="utf-8")
    assert not BuildManifest(tmp_path).fresh("s", [inp, opt], [out])[0]


def test_cover_renderer_is_instance_scoped_and_clean():
    r = covers.CoverRenderer("sunset")
    act = {"title": "原子：物质的基本单位", "subtitle": "从结构到性质",
           "cover_chips": ["结构", "性质", "应用"], "cover_formula": "E = hν", "cover_motif": "wave"}
    svg = r.svg_for("16x9", 1920, 1080, act)
    assert "#fffaf0" not in svg or r.ON_ACCENT == "#fffaf0"
    assert "占位" not in svg and "模板封面" not in svg
    assert r.th["accents"][0] in svg  # sunset accent from theme tokens
    assert r.th["bg"] in svg
    assert covers.leaf_chips({}) == ["讲解视频", "知识点拆解", "图示速览"]


def test_svgkit_helpers():
    assert esc('<a "b">') == "&lt;a &quot;b&quot;&gt;"
    assert wrap_text("短文本", 8) == ["短文本"]
    assert all(len(line) <= 6 for line in wrap_text("一二三四五六七八九十", 6))
    from svgkit import estimate_text_width
    assert estimate_text_width("流体", 20) == 40
    assert 0 < estimate_text_width("ABC", 20, mono=True) < 60


def test_topbar_layout_moves_subtitle_clear_of_title():
    from visuals import header_layout
    from svgkit import estimate_text_width
    title = "流体基本性质：从连续介质到压缩性"
    subtitle = "化工原理 · 第1章 流体流动"
    h = header_layout(title, subtitle, 1920)
    assert not h["two_line"]
    assert h["subtitle_x"] >= 100 + estimate_text_width(title, h["title_size"]) + 24
    long_h = header_layout("长" * 80, "副" * 120, 1920)
    assert long_h["two_line"] and long_h["subtitle_y"] > long_h["title_y"]
    assert long_h["title_size"] >= 14 and long_h["subtitle_size"] >= 12


def test_fit_refuses_to_silently_truncate_long_copy():
    assert _fit("短文案", 8, 1, "demo") == ["短文案"]
    with pytest.raises(ValueError, match="超出版式上限"):
        _fit("一二三四五六七八九十一二三四五六七八九十", 6, 2, "demo")


def test_cover_long_copy_is_wrapped_not_truncated():
    import xml.etree.ElementTree as ET
    act = {
        "title": "封面自动折行测试标题" * 4,
        "subtitle": "完整显示全部副标题文字" * 5,
        "cover_kicker": "长眉题测试" * 3,
        "cover_formula": "完整公式说明" * 4,
        "cover_chips": ["长标签一号测试", "长标签二号测试", "长标签三号测试"],
        "cover_motif": "nodes",
        "theme": "sunset",
    }
    svg = covers.CoverRenderer("sunset").cover_svg("16x9", 1920, 1080, act)
    root = ET.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg">{svg}</svg>')
    text = "".join(el.text or "" for el in root.iter("{http://www.w3.org/2000/svg}text"))
    assert act["title"] in text
    assert act["subtitle"] in text
    assert act["cover_formula"] in text
    for chip in act["cover_chips"]:
        assert chip in text


def test_stage_extra_projections_split_invalidation():
    import copy
    import pipeline

    base = json.loads((pipeline.ROOT / "script.json").read_text(encoding="utf-8"))
    base["placeholder"] = False
    intro = copy.deepcopy(base)
    intro["activity"]["intro"] += "追加内容"
    for stage in ("audio", "svg", "covers", "mp4"):
        assert pipeline.stage_extra(stage, base) == pipeline.stage_extra(stage, intro), stage

    title = copy.deepcopy(base)
    title["activity"]["title"] += "（改）"
    assert pipeline.stage_extra("audio", base) == pipeline.stage_extra("audio", title)
    for stage in ("svg", "covers", "mp4"):
        assert pipeline.stage_extra(stage, base) != pipeline.stage_extra(stage, title), stage

    voice = copy.deepcopy(base)
    voice["video"]["scenes"][0]["voice"] += "补充"
    for stage in ("audio", "svg"):
        assert pipeline.stage_extra(stage, base) != pipeline.stage_extra(stage, voice), stage
    assert pipeline.stage_extra("covers", base) == pipeline.stage_extra("covers", voice)

    layout = copy.deepcopy(base)
    layout["video"]["scenes"][0]["layout"]["title"] += "补充"
    assert pipeline.stage_extra("audio", base) == pipeline.stage_extra("audio", layout)
    assert pipeline.stage_extra("covers", base) == pipeline.stage_extra("covers", layout)
    assert pipeline.stage_extra("svg", base) != pipeline.stage_extra("svg", layout)


def test_clamp_jobs_respects_memory_and_cap(monkeypatch):
    import pipeline

    monkeypatch.setattr(pipeline.os, "cpu_count", lambda: 16)
    monkeypatch.setattr(pipeline, "available_memory_mb", lambda: 1000)
    assert pipeline.clamp_jobs(8) == 1
    monkeypatch.setattr(pipeline, "available_memory_mb", lambda: 3600)
    assert pipeline.clamp_jobs(8) == 3
    monkeypatch.setattr(pipeline, "available_memory_mb", lambda: 999999)
    assert pipeline.clamp_jobs(8) == 4
