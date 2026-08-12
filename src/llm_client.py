"""LLM 客户端：统一对话接口，支持三种模式

- mock：离线演示，返回内置示例问答（不需要网络和 Key）
- openai-compat：调用任何 OpenAI 兼容接口的云 API（DeepSeek/通义/智谱等）
- ollama：本地 Ollama，走 http://localhost:11434/v1 这个兼容接口

工厂函数 create_client() 根据配置返回对应客户端，
上层代码（generator）只认 generate() 这一个方法，不用关心用了哪种模式。
"""
import json

# ---- 统一接口 ----

class LLMClient:
    """所有客户端的父类：定义 generate() 接口"""

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """输入系统提示词和用户提示词，返回大模型回复的文本"""
        raise NotImplementedError  # 子类必须实现


# ---- OpenAI 兼容模式（云API / Ollama 共用）----

class OpenAICompatClient(LLMClient):
    """通过 OpenAI 兼容接口调用大模型"""

    def __init__(self, api_key: str, base_url: str, model: str):
        # openai 库支持自定义 base_url，因此 DeepSeek、Ollama 都能用
        from openai import OpenAI
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """调用 chat 补全接口，返回助手回复文本"""
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.7,  # 数值越高回复越随机
        )
        # resp.choices[0].message.content 就是模型的回复
        return resp.choices[0].message.content or ""


# ---- Mock 模式（离线演示 / 测试）----

class MockClient(LLMClient):
    """离线演示客户端：不联网，直接返回几组示例问答"""

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """返回一段 JSON 格式的示例问答（模拟大模型的输出）"""
        items = [
            {"question": "你叫什么名字？", "answer": "我是灵犀X2，你也可以叫我 lumi！"},
            {"question": "你会做什么？", "answer": "我会跳舞、跑酷，还能做讲解，今天特意来给大家表演！"},
            {"question": "你是什么机器人？", "answer": "我是智元的灵犀X2人形机器人，集智慧与可爱于一身。"},
            {"question": "你能和我互动吗？", "answer": "当然可以！来跟我打个招呼，或者一起跳个舞吧~"},
        ]
        # ensure_ascii=False 让中文原样输出，方便看
        return json.dumps(items, ensure_ascii=False)


# ---- 工厂函数 ----

def create_client(config: dict) -> LLMClient:
    """根据配置字典创建对应的客户端

    配置字典示例（来自界面或 .env）：
      {"provider": "mock"}                                      # 离线
      {"provider": "openai-compat", "api_key": "sk-...",
       "base_url": "https://api.deepseek.com/v1", "model": "deepseek-chat"}
      {"provider": "ollama", "api_key": "ollama",
       "base_url": "http://localhost:11434/v1", "model": "qwen2.5:7b"}
    """
    provider = config.get("provider", "mock")
    if provider == "mock":
        return MockClient()
    # 云API 和 Ollama 都走 OpenAI 兼容接口，只是地址和 Key 不同
    return OpenAICompatClient(
        api_key=config["api_key"],
        base_url=config["base_url"],
        model=config["model"],
    )
