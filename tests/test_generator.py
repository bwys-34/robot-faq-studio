"""测试 FAQ 生成器：重点是 JSON 解析的健壮性"""
import pytest

from src.generator import build_prompts, parse_qa_json, generate_faq, rewrite_qa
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


"""--- 一期扩展：生成设置 + 按意见重写 ---"""


class FakeClient:
    """假的 LLM 客户端：记录收到的提示词，返回固定文本"""

    def __init__(self, reply: str):
        self.reply = reply
        self.calls: list[tuple[str, str]] = []

    def generate(self, system: str, user: str, **kwargs) -> str:
        self.calls.append((system, user))
        return self.reply


def test_build_prompts_includes_style_and_count():
    """用户提示词里应包含问答风格和生成条数"""
    system, user = build_prompts("人设", "活动内容", style="正式", count=10)
    assert "正式" in user
    assert "10 条" in user


def test_rewrite_qa_returns_parsed_item():
    """重写后应返回解析出的第一条问答"""
    fake = FakeClient('[{"question": "Q1", "answer": "新版答案"}]')
    new = rewrite_qa(fake, "人设", "Q1", "旧答案", "更口语化")
    assert new["question"] == "Q1"
    assert new["answer"] == "新版答案"


def test_rewrite_qa_keeps_question_by_default():
    """默认（不勾连问题一起改）时，提示词要求问题保持不变"""
    fake = FakeClient('[{"question": "Q1", "answer": "A2"}]')
    rewrite_qa(fake, "人设", "Q1", "A1", "改改")
    system, user = fake.calls[0]
    assert "问题保持不变" in user
    assert "改改" in user


def test_rewrite_qa_allows_question_change():
    """勾了连问题一起改时，提示词允许修改问题"""
    fake = FakeClient('[{"question": "Q2", "answer": "A2"}]')
    rewrite_qa(fake, "人设", "Q1", "A1", "改改", rewrite_question=True)
    system, user = fake.calls[0]
    assert "问题可以" in user
