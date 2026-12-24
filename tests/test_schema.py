import copy

import pytest

from schema import ScriptValidationError, validate_script


def test_template_script_is_structurally_valid(template_script):
    validate_script(template_script)


def test_production_script_valid(prod_script):
    validate_script(prod_script)


def test_duplicate_scene_id_rejected(prod_script):
    data = copy.deepcopy(prod_script)
    data["video"]["scenes"][1]["id"] = data["video"]["scenes"][0]["id"]
    with pytest.raises(ScriptValidationError, match="重复"):
        validate_script(data)


def test_beat_not_in_voice_rejected(prod_script):
    data = copy.deepcopy(prod_script)
    data["video"]["scenes"][0]["beats"]["b1"] = "完全不存在的旁白"
    with pytest.raises(ScriptValidationError, match="beats"):
        validate_script(data)


def test_caption_mark_not_in_voice_rejected(prod_script):
    data = copy.deepcopy(prod_script)
    data["video"]["scenes"][0]["caption_mark"] = "不存在字幕锚点"
    with pytest.raises(ScriptValidationError, match="caption_mark"):
        validate_script(data)


def test_beats_must_cover_every_item(prod_script):
    data = copy.deepcopy(prod_script)
    sc = next(s for s in data["video"]["scenes"] if s["layout"]["type"] == "list")
    sc["beats"] = {"b1": sc["voice"]}
    with pytest.raises(ScriptValidationError, match="beat"):
        validate_script(data)


def test_axis_pos_out_of_range_rejected(prod_script):
    data = copy.deepcopy(prod_script)
    sc = next(s for s in data["video"]["scenes"] if s["layout"]["type"] == "axis")
    sc["layout"]["markers"][0]["pos"] = 1.5
    with pytest.raises(ScriptValidationError, match="pos"):
        validate_script(data)


def test_flow_requires_two_steps(prod_script):
    data = copy.deepcopy(prod_script)
    sc = next(s for s in data["video"]["scenes"] if s["layout"]["type"] == "flow")
    sc["layout"]["items"] = sc["layout"]["items"][:1]
    sc["beats"] = {"b1": sc["voice"]}
    with pytest.raises(ScriptValidationError, match="too short|flow"):
        validate_script(data)


def test_bad_theme_rejected(prod_script):
    data = copy.deepcopy(prod_script)
    data["activity"]["theme"] = "blueprint"
    with pytest.raises(ScriptValidationError, match="theme"):
        validate_script(data)
