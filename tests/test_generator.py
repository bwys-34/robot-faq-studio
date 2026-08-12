"""测试 FAQ 生成器：重点是 JSON 解析的健壮性"""
import pytest

from src.generator import parse_qa_json, generate_faq
from src.llm_client import MockClient


def test_parse_plain_json_array():
    """最简单的场景：返回内容就是 JSON 数组"""
    text = '[{"question": "你好", "answer": "你好呀"}]'
    result = parse_qa_json(text)
    assert result[0]["question"] == "你好"
    assert result[0]["answer"] == "你好呀"


def test_parse_json_code_block():
    """大模型常把 JSON 包在 ```json ``` 代码块里"""
    text = '```json\n[{"question": "Q1", "answer": "A1"}]\n```'
    result = parse_qa_json(text)
    assert len(result) == 1
    assert result[0]["question"] == "Q1"


def test_parse_with_prefix_text():
    """有时模型会在 JSON 前面写几句说明"""
    text = '好的，以下是生成的问答：\n[{"question": "Q1", "answer": "A1"}]'
    result = parse_qa_json(text)
    assert result[0]["answer"] == "A1"


def test_parse_missing_json_raises():
    """内容里没有 JSON 数组时，必须抛异常而不是静默出错"""
    with pytest.raises(ValueError):
        parse_qa_json("我没有返回 JSON")


def test_generate_with_mock():
    """用 Mock 客户端跑完整生成流程，应得到非空问答列表"""
    qa = generate_faq(MockClient(), "人设", "活动内容")
    assert isinstance(qa, list)
    assert len(qa) > 0
    assert "question" in qa[0]
    assert "answer" in qa[0]
