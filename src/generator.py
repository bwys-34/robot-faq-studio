"""FAQ 生成器：把提示词 + 人设 + 活动内容 交给 LLM，解析出结构化问答

流程：
  build_prompts()     把模板拼成完整提示词
  generate_faq()      调用 LLM 拿回文本
  parse_qa_json()     把文本里的 JSON 数组解析成 [{question, answer}, ...]
"""
import json
import re

from prompts.faq_generation import SYSTEM_TEMPLATE, USER_TEMPLATE


def build_prompts(persona_text: str, activity_content: str, robot_name: str = "灵犀X2"):
    """拼装系统提示词和用户提示词，返回 (system, user) 元组"""
    system = SYSTEM_TEMPLATE.format(robot_name=robot_name, persona_text=persona_text)
    user = USER_TEMPLATE.format(activity_content=activity_content)
    return system, user


def parse_qa_json(text: str) -> list[dict]:
    """从 LLM 返回的文本中提取 JSON 数组并解析成问答列表

    大模型的输出可能带 ```json 代码块、前后说明文字，
    所以这里要"先剥壳再解析"。解析失败抛 ValueError，交给上层报错。
    """
    # 1) 如果模型把 JSON 包在 ```json ``` 代码块里，先剥出来
    match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL)
    if match:
        text = match.group(1)

    # 2) 兜底：在剩余文本里找最外层 [ ] 夹住的内容
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end == -1:
        raise ValueError("无法在模型返回内容中找到 JSON 数组")
    raw = text[start : end + 1]

    # 3) 解析 JSON，并逐条校验字段
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON 解析失败: {e}") from e

    result = []
    for item in data:
        # 只保留同时含 question 和 answer 的记录，其余跳过
        if isinstance(item, dict) and "question" in item and "answer" in item:
            result.append({
                "question": str(item["question"]).strip(),
                "answer": str(item["answer"]).strip(),
            })
    if not result:
        raise ValueError("解析出的问答列表为空")
    return result


def generate_faq(llm_client, persona_text: str, activity_content: str, robot_name: str = "灵犀X2") -> list[dict]:
    """完整生成流程：拼提示词 → 调 LLM → 解析成问答列表

    llm_client 是任意实现了 generate(system, user) 的客户端。
    """
    system, user = build_prompts(persona_text, activity_content, robot_name)
    raw = llm_client.generate(system, user)
    return parse_qa_json(raw)
