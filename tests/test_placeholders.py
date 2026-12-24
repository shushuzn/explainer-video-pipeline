import copy

import pytest

import placeholders


def test_template_is_blocked(template_script):
    hits = placeholders.find_placeholders(template_script)
    assert hits
    with pytest.raises(placeholders.PlaceholderError):
        placeholders.assert_no_placeholders("测试", template_script)


def test_production_missing_flag_is_blocked(prod_script):
    data = copy.deepcopy(prod_script)
    data.pop("placeholder", None)
    hits = placeholders.find_placeholders(data)
    assert any(h["rule"] == "缺少生产标记" for h in hits)
    with pytest.raises(placeholders.PlaceholderError):
        placeholders.assert_no_placeholders("测试", data)


def test_production_non_false_flag_is_blocked(prod_script):
    data = copy.deepcopy(prod_script)
    data["placeholder"] = "false"
    with pytest.raises(placeholders.PlaceholderError):
        placeholders.assert_no_placeholders("测试", data)


def test_production_clean_script_passes(prod_script):
    assert placeholders.find_placeholders(prod_script) == []
    placeholders.assert_no_placeholders("测试", prod_script)


@pytest.mark.parametrize("text", [
    "这里是 {{title}} 占位",
    "示例标题待补充",
    "请替换为你的内容",
    "TODO: finish this",
    "模板文案占位",
])
def test_visible_placeholder_keywords_detected(prod_script, text):
    data = copy.deepcopy(prod_script)
    data["activity"]["intro"] = text
    assert placeholders.find_placeholders(data)
