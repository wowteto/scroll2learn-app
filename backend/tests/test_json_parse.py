from __future__ import annotations

import pytest

from app.services.ai import parse_json_object


def test_parse_json_object_plain():
    assert parse_json_object('{"a": 1}') == {"a": 1}


def test_parse_json_object_code_fence():
    assert parse_json_object('```json\n{"replies": []}\n```') == {"replies": []}


def test_parse_json_object_with_chatter():
    assert parse_json_object('好的，结果如下：{"score": 80} 希望有帮助') == {"score": 80}


def test_parse_json_object_rejects_non_object():
    with pytest.raises(ValueError):
        parse_json_object("[1, 2, 3]")


def test_parse_json_object_rejects_no_json():
    with pytest.raises(ValueError):
        parse_json_object("完全不是 JSON")
