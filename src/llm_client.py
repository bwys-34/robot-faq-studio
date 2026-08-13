"""LLM 客户端：统一对话接口，支持多 Provider + mock

- mock：离线演示（不需要网络和 Key）
- deepseek / 豆包 / 通义 / 智谱：OpenAI 兼容接口的云 API
每个 Provider 的默认 base_url / 模型清单放在 PROVIDER_PRESETS 里，
create_client() 工厂按 provider 取预设，配置里的值优先。
"""
import json

# 各 Provider 的默认配置（模型清单随官方更新可改）
PROVIDER_PRESETS = {
    "deepseek": {
        "base_url": "https://api.deepseek.com/v1",
        "models": ["deepseek-chat", "deepseek-reasoner"],
        "default_model": "deepseek-chat",
        "default_temperature": 1.3,
    },
    "mock": {
        "base_url": "",
        "models": ["mock"],
        "default_model": "mock",
        "default_temperature": 0.7,
    },
    "豆包": {
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "models": ["doubao-seed-1-6-250615"],
        "default_model": "doubao-seed-1-6-250615",
        "default_temperature": 0.7,
    },
    "通义": {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "models": ["qwen-plus"],
        "default_model": "qwen-plus",
        "default_temperature": 0.7,
    },
    "智谱": {
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "models": ["glm-4-plus"],
        "default_model": "glm-4-plus",
        "default_temperature": 0.7,
    },
}


# ---- 统一接口 ----

class LLMClient:
    """所有客户端的父类：定义 generate() 接口"""

    def generate(self, system_prompt: str, user_prompt: str, **kwargs) -> str:
        """输入系统/用户提示词，可选 temperature/max_tokens，返回模型回复文本"""
        raise NotImplementedError


# ---- OpenAI 兼容模式（云 API 共用）----

class OpenAICompatClient(LLMClient):
    """通过 OpenAI 兼容接口调用大模型"""

    def __init__(self, api_key: str, base_url: str, model: str,
                 temperature: float = 0.7, max_tokens: int = 2048):
        from openai import OpenAI
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.base_url = base_url
        self.temperature = temperature
        self.max_tokens = max_tokens

    def generate(self, system_prompt: str, user_prompt: str, **kwargs) -> str:
        """调用 chat 补全接口；kwargs 可覆盖 temperature / max_tokens"""
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=kwargs.get("temperature", self.temperature),
            max_tokens=kwargs.get("max_tokens", self.max_tokens),
        )
        return resp.choices[0].message.content or ""


# ---- Mock 模式（离线演示 / 测试）----

class MockClient(LLMClient):
    """离线演示客户端：不联网，直接返回几组示例问答"""

    def generate(self, system_prompt: str, user_prompt: str, **kwargs) -> str:
        items = [
            {"question": "你叫什么名字？", "answer": "我是灵犀X2，你也可以叫我 lumi！"},
            {"question": "你会做什么？", "answer": "我会跳舞、跑酷，还能做讲解，今天特意来给大家表演！"},
            {"question": "你是什么机器人？", "answer": "我是智元的灵犀X2人形机器人，集智慧与可爱于一身。"},
            {"question": "你能和我互动吗？", "answer": "当然可以！来跟我打个招呼，或者一起跳个舞吧~"},
        ]
        return json.dumps(items, ensure_ascii=False)


# ---- 工厂函数 ----

def create_client(config: dict) -> LLMClient:
    """根据配置字典创建对应客户端

    配置示例：{"provider": "deepseek", "api_key": "sk-...", ...}
    base_url / model 缺省时用 PROVIDER_PRESETS 里的默认值。
    """
    provider = config.get("provider", "mock")
    if provider == "mock":
        return MockClient()
    preset = PROVIDER_PRESETS.get(provider, PROVIDER_PRESETS["deepseek"])
    return OpenAICompatClient(
        api_key=config["api_key"],
        base_url=config.get("base_url") or preset["base_url"],
        model=config.get("model") or preset["default_model"],
        temperature=config.get("temperature", preset["default_temperature"]),
        max_tokens=config.get("max_tokens", 2048),
    )
