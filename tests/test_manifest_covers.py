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


def test_fit_refuses_to_silently_truncate_long_copy():
    assert _fit("短文案", 8, 1, "demo") == ["短文案"]
    with pytest.raises(ValueError, match="超出版式上限"):
        _fit("一二三四五六七八九十一二三四五六七八九十", 6, 2, "demo")
