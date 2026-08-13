"""FAQ 生成器：把提示词 + 人设 + 活动内容 交给 LLM，解析出结构化问答

流程：
  build_prompts()     把模板拼成完整提示词
  generate_faq()      调用 LLM 拿回文本
  parse_qa_json()     把文本里的 JSON 数组解析成 [{question, answer}, ...]
  rewrite_qa()        按用户意见重写某一条问答
"""
import json
import re

from prompts.faq_generation import (
    REGENERATE_TEMPLATE,
    STYLE_DESCRIPTIONS,
    SYSTEM_TEMPLATE,
    USER_TEMPLATE,
)


def build_prompts(persona_text: str, activity_content: str,
                  style: str = "活泼", count: int = 15,
                  robot_name: str = "灵犀X2"):
    """拼装系统提示词和用户提示词，返回 (system, user) 元组"""
    style_desc = STYLE_DESCRIPTIONS.get(style, STYLE_DESCRIPTIONS["活泼"])
    system = SYSTEM_TEMPLATE.format(robot_name=robot_name, persona_text=persona_text)
    user = USER_TEMPLATE.format(
        activity_content=activity_content, style_desc=style_desc, count=count,
    )
    return system, user


def parse_qa_json(text: str) -> list[dict]:
    """从 LLM 返回的文本中提取 JSON 数组并解析成问答列表

    大模型的输出可能带 ```json 代码块、前后说明文字，
    所以这里要"先剥壳再解析"。解析失败抛 ValueError，交给上层报错。
    """
    match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL)
    if match:
        text = match.group(1)

    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end == -1:
        raise ValueError("无法在模型返回内容中找到 JSON 数组")
    raw = text[start : end + 1]

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON 解析失败: {e}") from e

    result = []
    for item in data:
        if isinstance(item, dict) and "question" in item and "answer" in item:
            result.append({
                "question": str(item["question"]).strip(),
                "answer": str(item["answer"]).strip(),
            })
    if not result:
        raise ValueError("解析出的问答列表为空")
    return result


def generate_faq(llm_client, persona_text: str, activity_content: str,
                 style: str = "活泼", count: int = 15,
                 robot_name: str = "灵犀X2") -> list[dict]:
    """完整生成流程：拼提示词 → 调 LLM → 解析成问答列表"""
    system, user = build_prompts(persona_text, activity_content,
                                 style=style, count=count, robot_name=robot_name)
    raw = llm_client.generate(system, user)
    return parse_qa_json(raw)


def rewrite_qa(llm_client, persona_text: str, question: str, answer: str,
               feedback: str, rewrite_question: bool = False,
               robot_name: str = "灵犀X2") -> dict:
    """按用户意见重写某一条问答，返回新的 {"question": ..., "answer": ...}

    rewrite_question=False（默认）时要求问题保持不变，只重写答案。
    """
    system = SYSTEM_TEMPLATE.format(robot_name=robot_name, persona_text=persona_text)
    question_rule = (
        "问题保持不变，只重写答案"
        if not rewrite_question
        else "问题可以按意见适当调整"
    )
    user = REGENERATE_TEMPLATE.format(
        question=question, answer=answer, feedback=feedback,
        question_rule=question_rule,
    )
    raw = llm_client.generate(system, user)
    return parse_qa_json(raw)[0]
