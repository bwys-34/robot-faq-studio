# 一期 UI 升级 + 按意见重写 实现计划

> **针对 agent 工作者：** 必需的子 skill：使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 来逐个任务执行本计划。步骤使用复选框（`- [ ]`）语法进行追踪。

**目标：** 把 Streamlit 界面升级为深色工具型布局（顶部导航/左侧配置分层/中央分步卡片/右侧预览/底部状态栏），并加入「按意见重写某条问答」功能。

**架构：** 不改存储与导出模块；扩展 `llm_client`（Provider 预设 + 温度/最大token）、`generator`（生成设置 + `rewrite_qa`）、提示词模板；`app.py` 重写为深色新 UI。全程 TDD，仅 UI 任务手动验证。

**技术栈：** Streamlit、OpenAI 兼容接口、pandas、SQLite、pytest。

设计文档：`docs/superpowers/specs/2026-08-13-robot-faq-studio-v1-ui-design.md`

---

### 任务 1：深色主题 + gitignore 排除素材目录

**文件：**
- 创建：`.streamlit/config.toml`
- 修改：`.gitignore`（末尾追加一行）

- [ ] **步骤 1：创建 `.streamlit/config.toml`**

```toml
[theme]
base = "dark"
primaryColor = "#38bdf8"
backgroundColor = "#0f172a"
secondaryBackgroundColor = "#111c33"
textColor = "#e2e8f0"
```

- [ ] **步骤 2：修改 `.gitignore` 追加素材目录**

先读 `.gitignore`，在末尾追加：

```
# 可视化设计素材（brainstorm 临时文件）
.superpowers/
```

- [ ] **步骤 3：提交**

```bash
git add .streamlit/config.toml .gitignore
git commit -m "feat: 深色科技蓝主题 + gitignore排除素材目录"
```

---

### 任务 2：LLM 客户端 — Provider 预设 + 温度/最大token 参数（TDD）

**文件：**
- 修改：`src/llm_client.py`（全部重构 generate/create_client，新增 PROVIDER_PRESETS）
- 创建：`tests/test_llm_client.py`

- [ ] **步骤 1：写失败测试**

`tests/test_llm_client.py`：

```python
"""测试 LLM 客户端：Provider 预设映射与参数透传"""
from types import SimpleNamespace

from src.llm_client import (
    OpenAICompatClient, MockClient, PROVIDER_PRESETS, create_client,
)


def test_provider_presets_has_expected_keys():
    """预设表应包含全部 Provider，且每项有必需字段"""
    for name in ["deepseek", "mock", "豆包", "通义", "智谱"]:
        assert name in PROVIDER_PRESETS
        assert "base_url" in PROVIDER_PRESETS[name]
        assert "models" in PROVIDER_PRESETS[name]
        assert "default_model" in PROVIDER_PRESETS[name]


def test_create_client_returns_mock_for_mock():
    """mock 走 MockClient，不联网"""
    client = create_client({"provider": "mock"})
    assert isinstance(client, MockClient)


def test_create_client_uses_preset_defaults():
    """不传 base_url/model 时自动用预设默认值"""
    client = create_client({"provider": "deepseek", "api_key": "sk-test"})
    assert isinstance(client, OpenAICompatClient)
    assert client.model == PROVIDER_PRESETS["deepseek"]["default_model"]
    assert client.base_url == PROVIDER_PRESETS["deepseek"]["base_url"]


def test_openai_generate_passes_temperature_and_max_tokens(monkeypatch):
    """generate 应把温度/最大token 透传给 openai 接口（用假客户端，不联网）"""
    captured = {}

    class FakeOpenAI:
        def __init__(self, *a, **k):
            pass

        def chat(self):
            return self

        def completions(self):
            return self

        def create(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))]
            )

    monkeypatch.setattr("openai.OpenAI", FakeOpenAI)
    client = OpenAICompatClient("k", "http://example/v1", "m", temperature=0.9, max_tokens=100)
    client.generate("sys", "usr")
    assert captured["temperature"] == 0.9
    assert captured["max_tokens"] == 100
```

- [ ] **步骤 2：运行测试确保它失败**

运行：`python -m pytest tests/test_llm_client.py -v`
预期：FAIL，报 `cannot import name 'PROVIDER_PRESETS'`

- [ ] **步骤 3：写实现**

修改 `src/llm_client.py`：

```python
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
```

- [ ] **步骤 4：运行测试确保通过**

运行：`python -m pytest tests/test_llm_client.py -v`
预期：4 个测试全 PASS。同时跑旧测试确认没破坏：`python -m pytest tests/ -v`（应仍 11 个通过 + 新增 4 个）。

- [ ] **步骤 5：提交**

```bash
git add src/llm_client.py tests/test_llm_client.py
git commit -m "feat: LLM客户端支持Provider预设与温度/最大token参数"
```

---

### 任务 3：提示词与生成器 — 生成设置 + 按意见重写（TDD）

**文件：**
- 修改：`prompts/faq_generation.py`（USER_TEMPLATE 加风格/条数占位；新增 STYLE_DESCRIPTIONS、REGENERATE_TEMPLATE）
- 修改：`src/generator.py`（build_prompts/generate_faq 加参数；新增 rewrite_qa）
- 修改：`tests/test_generator.py`（追加 5 个测试）

- [ ] **步骤 1：写失败测试**

在 `tests/test_generator.py` 末尾追加：

```python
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


def test_rewrite_qa_allows_question_change():
    """勾了连问题一起改时，提示词允许修改问题"""
    fake = FakeClient('[{"question": "Q2", "answer": "A2"}]')
    rewrite_qa(fake, "人设", "Q1", "A1", "改改", rewrite_question=True)
    system, user = fake.calls[0]
    assert "问题可以" in user
```

- [ ] **步骤 2：运行测试确保它失败**

运行：`python -m pytest tests/test_generator.py -v`
预期：新增测试 FAIL，报 `rewrite_qa not defined`（`build_prompts` 断言 "正式"/"10 条" 不通过）。

- [ ] **步骤 3：写实现**

修改 `prompts/faq_generation.py`：

```python
"""提示词模板：FAQ 生成器使用的系统/用户提示词

用 .format() 把占位符替换成真实内容。
注意：JSON 示例里的花括号在 format 里要写双份 {{ }} 转义。
"""

# 系统提示词：告诉模型它扮演什么角色、什么人设
SYSTEM_TEMPLATE = """你是人形机器人 {robot_name}，以下是你的人设：
{persona_text}

你的回答必须严格符合人设的性格、语气和知识范围，
只回答与机器人身份和当前活动相关的问题。"""

# 问答风格 → 风格描述（生成时拼进用户提示词）
STYLE_DESCRIPTIONS = {
    "正式": "用词正式、礼貌、条理清晰",
    "活泼": "口语化、亲切、带一点俏皮",
    "科普": "用通俗易懂的方式解释原理和知识",
}

# 用户提示词：给模型客户活动内容，要求生成 FAQ 列表
USER_TEMPLATE = """这是本次活动的客户资料：
{activity_content}

请根据人设和活动资料，生成观众在活动现场最可能问的
FAQ 问答列表。要求：
1. 覆盖四类：活动信息 / 机器人自身 / 人设相关 / 现场互动
2. 答案口语化、简短（50字内），符合人设性格
3. 问答风格：{style_desc}
4. 一共生成 {count} 条
5. 严格输出 JSON 数组，格式：[{{"question": "...", "answer": "..."}}]"""

# 按意见重写：只重写某一条问答
REGENERATE_TEMPLATE = """以下是原有的一条问答：
问题：{question}
答案：{answer}

有人对这条提出了修改意见：
{feedback}

请按照意见重写这条问答。要求：{question_rule}
严格输出 JSON 数组，格式：[{{"question": "...", "answer": "..."}}]"""
```

修改 `src/generator.py`：

```python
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
```

- [ ] **步骤 4：运行测试确保通过**

运行：`python -m pytest tests/test_generator.py -v`
预期：原 5 个 + 新增 4 个全 PASS。

- [ ] **步骤 5：提交**

```bash
git add prompts/faq_generation.py src/generator.py tests/test_generator.py
git commit -m "feat: 生成设置(条数/风格) + 按意见重写rewrite_qa"
```

---

### 任务 4：app.py 重写为深色工具型布局

**文件：**
- 修改：`app.py`（整体重写，含导入 rewrite_qa）

- [ ] **步骤 1：写入完整的新 `app.py`**

```python
"""机器人活动 FAQ 问答工坊 — Streamlit 主界面（v1.1 深色工具型布局）

布局：顶部导航条 → 左侧 LLM 配置(基础/高级折叠) → 中央分步卡片
      (①内容→②人设→③生成→④优化) → 右侧效果预览 → 底部状态栏

运行方式：streamlit run app.py
"""
import os
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from src.exporter import export_to_excel
from src.generator import generate_faq, rewrite_qa
from src.llm_client import PROVIDER_PRESETS, create_client
from src.persona import get_default_persona
from src.storage import delete_faq, get_connection, insert_faqs, list_faqs

st.set_page_config(page_title="机器人活动 FAQ 问答工坊", layout="wide")

# ---- 全局深色样式（sticky 导航 / 卡片 / 预览气泡 / 状态栏）----
st.markdown("""
<style>
/* 顶部导航条：滚动时粘在顶部 */
.faq-topnav {
  position: sticky; top: 0; z-index: 1000;
  background: #111c33; border-bottom: 1px solid #1e293b;
  padding: 10px 18px; margin-bottom: 14px; border-radius: 12px;
  display: flex; align-items: center; gap: 14px; flex-wrap: wrap;
}
.faq-topnav .brand { font-weight: 700; font-size: 17px; color: #f8fafc; }
.faq-topnav .ver { font-size: 11px; color: #64748b; border: 1px solid #334155; border-radius: 4px; padding: 0 6px; }
.faq-topnav .nav-item { color: #94a3b8; font-size: 13px; }
.faq-topnav .nav-item.active { color: #38bdf8; border-bottom: 2px solid #38bdf8; padding-bottom: 2px; }
.faq-topnav .avatar { width: 22px; height: 22px; border-radius: 50%; background: #6366f1; color: #fff;
  display: inline-flex; align-items: center; justify-content: center; font-size: 12px; }
/* 步骤卡片：深色圆角 */
div[data-testid="stVerticalBlockBorderWrapper"] {
  background: #16233d; border-radius: 12px;
  border: 1px solid #1e293b !important;
  padding: 6px 8px; margin-bottom: 10px;
}
/* 底部状态栏 */
.faq-statusbar {
  border-top: 1px solid #1e293b; margin-top: 18px; padding: 10px 2px;
  display: flex; justify-content: space-between; flex-wrap: wrap;
  color: #64748b; font-size: 12px;
}
/* 预览气泡 */
.bubble-user { background:#1e293b; border-radius:12px 12px 12px 4px; padding:8px 10px; margin:6px 0; color:#cbd5e1; font-size:13px; }
.bubble-bot  { background:linear-gradient(90deg,#0ea5e9,#6366f1); border-radius:12px 12px 4px 12px; padding:8px 10px; margin:6px 0; color:#fff; font-size:13px; }
</style>
""", unsafe_allow_html=True)

# 连接数据库（项目内 data/faq.db）
DB_PATH = Path(__file__).resolve().parent / "data" / "faq.db"
conn = get_connection(str(DB_PATH))


def read_uploaded_text(uploaded) -> str:
    """读取上传的 txt/md/docx 文件，返回其中的纯文本"""
    suffix = uploaded.name.split(".")[-1].lower()
    if suffix == "docx":
        from docx import Document
        doc = Document(uploaded)
        return "\n".join(p.text for p in doc.paragraphs)
    return uploaded.read().decode("utf-8", errors="ignore")


# ==================== 顶部导航条 ====================
st.markdown("""
<div class="faq-topnav">
  <span class="brand">🤖 机器人活动 FAQ 问答工坊</span>
  <span class="ver">v1.1</span>
  <span class="nav-item active">FAQ 生成</span>
  <span class="nav-item">人设库</span>
  <span class="nav-item">模板中心</span>
  <span class="nav-item">历史作品</span>
  <span style="margin-left:auto"></span>
  <span class="nav-item">🌓</span>
  <span class="avatar">郑</span>
</div>
""", unsafe_allow_html=True)

# ==================== 侧边栏：LLM 配置 ====================
with st.sidebar:
    st.markdown("### ⚙️ LLM 配置")

    st.markdown("**基础配置**")
    provider_list = list(PROVIDER_PRESETS.keys())
    env_provider = os.getenv("FAQ_PROVIDER", "mock")
    default_provider = "deepseek" if env_provider == "openai-compat" else env_provider
    provider = st.selectbox(
        "Provider",
        provider_list,
        index=provider_list.index(default_provider) if default_provider in provider_list else 0,
        help="选择模型服务商；mock 为离线演示",
    )
    preset = PROVIDER_PRESETS.get(provider, PROVIDER_PRESETS["deepseek"])
    model = st.selectbox("模型选择", preset["models"], index=0)

    show_key = st.checkbox("显示密钥")
    api_key = st.text_input(
        "API Key",
        value=os.getenv("FAQ_API_KEY", ""),
        type="text" if show_key else "password",
    )
    base_url = st.text_input("Base URL", value=os.getenv("FAQ_BASE_URL", preset["base_url"]))

    st.markdown("**连接检测**")
    conn_status = st.session_state.get("conn_status", "gray")
    dot_map = {"green": "🟢 已连接", "red": "🔴 连接失败", "gray": "⚪ 未检测"}
    st.markdown(f"状态：{dot_map[conn_status]}")

    with st.expander("高级参数"):
        temperature = st.slider("温度（越高越随机）", 0.0, 2.0,
                                float(preset["default_temperature"]), 0.1)
        max_tokens = st.number_input("最大输出 Token", 128, 8192, 2048, 64)
        extra_system = st.text_area("自定义系统提示词（追加）", height=80)
        if st.button("💾 保存配置"):
            st.session_state["saved_config"] = {
                "provider": provider, "api_key": api_key, "model": model,
                "base_url": base_url, "temperature": temperature, "max_tokens": max_tokens,
            }
            st.toast("配置已保存（本次会话内）")
        if st.button("↩️ 重置默认"):
            for k in ["saved_config", "conn_status"]:
                st.session_state.pop(k, None)
            st.rerun()

    config = {
        "provider": provider,
        "api_key": api_key,
        "base_url": base_url,
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    llm = create_client(config)

    if st.button("🔌 测试连接"):
        try:
            reply = llm.generate("你是连接测试助手", "请只回复两个字：成功")
            st.session_state["conn_status"] = "green"
            st.success(f"连接成功！模型回复：{reply[:60]}")
        except Exception as e:
            st.session_state["conn_status"] = "red"
            st.error(f"连接失败：{type(e).__name__}: {e}")

# ==================== 主区 + 右侧预览 ====================
col_main, col_preview = st.columns([3, 1], gap="large")

with col_main:
    # 分步进度条
    st.markdown("""
    <div style="display:flex;gap:8px;align-items:center;margin:4px 0 14px;
                color:#94a3b8;font-size:13px;">
      <span style="color:#22c55e;">✓ ①客户内容</span><span style="color:#334155;">→</span>
      <span style="color:#22c55e;">✓ ②机器人人设</span><span style="color:#334155;">→</span>
      <span style="color:#38bdf8;font-weight:700;">③ 生成FAQ初稿</span><span style="color:#334155;">→</span>
      <span>④ 优化导出</span>
    </div>
    """, unsafe_allow_html=True)

    # ① 客户内容卡片
    with st.container(border=True):
        st.markdown("#### ① 客户内容")
        activity_content = st.text_area("粘贴客户发来的活动内容", height=120)
        uploaded = st.file_uploader("或上传文件（txt / md / docx）", type=["txt", "md", "docx"])
        if uploaded is not None:
            try:
                activity_content = read_uploaded_text(uploaded)
                st.success(f"已读取文件：{uploaded.name}（{len(activity_content)} 字）")
            except Exception as e:
                st.error(f"读取文件失败：{e}")
        st.caption(f"当前内容字数：{len(activity_content)}")

    # ② 人设卡片
    with st.container(border=True):
        st.markdown("#### ② 机器人人设")
        persona_text = st.text_area("人设内容（可编辑，默认灵犀X2）", get_default_persona(), height=160)
        if st.button("恢复默认人设"):
            persona_text = get_default_persona()
            st.rerun()

    # ③ 生成卡片
    with st.container(border=True):
        st.markdown("#### ③ 生成 FAQ 初稿")
        gen_c1, gen_c2, gen_c3 = st.columns(3)
        gen_count = gen_c1.selectbox("生成条数", [5, 10, 15, 20], index=2)
        gen_style = gen_c2.selectbox("问答风格", ["正式", "活泼", "科普"], index=1)
        if gen_c3.button("🚀 生成 FAQ 初稿"):
            if not activity_content.strip():
                st.warning("请先在第①步粘贴或上传客户内容")
            else:
                with st.spinner("大模型正在生成，请稍候..."):
                    try:
                        # 人设 + 高级参数里的自定义系统提示词，拼在一起给模型
                        gen_persona = persona_text + (
                            "\n" + extra_system if extra_system.strip() else ""
                        )
                        qa_list = generate_faq(llm, gen_persona, activity_content,
                                               style=gen_style, count=gen_count)
                        st.session_state["qa_list"] = qa_list
                        st.success(f"生成成功，共 {len(qa_list)} 条问答")
                    except Exception as e:
                        st.error(f"生成失败：{type(e).__name__}: {e}")

        if "qa_list" in st.session_state:
            st.markdown("**校对问答（可直接改 / 增 / 删行）**")
            df = pd.DataFrame(st.session_state["qa_list"])
            edited = st.data_editor(df, num_rows="dynamic", use_container_width=True)
            st.session_state["qa_list"] = edited.to_dict("records")

    # ④ 优化导出卡片
    with st.container(border=True):
        st.markdown("#### ④ 保存与导出")
        activity_name = st.text_input("活动名称（如：永定区庆八一拥军活动）")
        exp_c1, exp_c2 = st.columns(2)
        with exp_c1:
            if st.button("💾 保存到数据库"):
                if "qa_list" not in st.session_state or not st.session_state["qa_list"]:
                    st.warning("还没有可保存的问答，请先生成")
                elif not activity_name.strip():
                    st.warning("请填写活动名称")
                else:
                    try:
                        n = insert_faqs(conn, st.session_state["qa_list"], activity_name.strip())
                        st.session_state["last_save_time"] = "刚刚"
                        st.success(f"已保存 {n} 条问答到数据库")
                    except Exception as e:
                        st.error(f"保存失败：{type(e).__name__}: {e}")
        with exp_c2:
            if "qa_list" in st.session_state and st.session_state["qa_list"]:
                try:
                    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
                        out = f.name
                    export_to_excel(st.session_state["qa_list"], out)
                    with open(out, "rb") as f:
                        st.download_button(
                            "📥 导出 Excel",
                            f.read(),
                            file_name="FAQ导入模板.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        )
                    Path(out).unlink(missing_ok=True)
                except Exception as e:
                    st.error(f"导出失败：{type(e).__name__}: {e}")

# 右侧：效果预览栏
with col_preview:
    st.markdown("#### 👁 效果预览")
    preview_list = st.session_state.get("qa_list", [])
    if preview_list:
        p_idx = st.selectbox(
            "选择查看的问答",
            range(len(preview_list)),
            format_func=lambda i: f"{i+1}. {preview_list[i]['question'][:12]}",
            key="preview_idx",
        )
        q = preview_list[p_idx]
        st.markdown(f'<div class="bubble-user">👤 {q["question"]}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="bubble-bot">🤖 {q["answer"]}</div>', unsafe_allow_html=True)
    else:
        st.info("先生成 FAQ，这里会以对话气泡预览效果")

# ==================== 底部状态栏 ====================
qa_list_all = st.session_state.get("qa_list", [])
qa_total = len(qa_list_all)
qa_chars = sum(len(q["question"]) + len(q["answer"]) for q in qa_list_all)
status_dot = {"green": "🟢", "red": "🔴", "gray": "⚪"}[conn_status]
last_save = st.session_state.get("last_save_time", "尚未保存")
st.markdown(f"""
<div class="faq-statusbar">
  <span>{status_dot} 模型：{provider} / {model}</span>
  <span>当前 FAQ：{qa_total} 条 · {qa_chars} 字</span>
  <span>保存状态：{last_save}</span>
</div>
""", unsafe_allow_html=True)

# ==================== 数据库查询区 ====================
st.markdown("---")
st.header("📚 数据库已有问答")
view_activity = st.text_input("按活动名筛选（留空显示全部）")
if st.button("查询"):
    rows = list_faqs(conn, view_activity.strip() if view_activity.strip() else None)
    if rows:
        st.dataframe(pd.DataFrame(rows))
        for r in rows:
            if st.button(f"删除 #{r['id']} · {r['question'][:20]}", key=f"del_{r['id']}"):
                delete_faq(conn, r["id"])
                st.rerun()
    else:
        st.info("暂无匹配的问答记录")
```

- [ ] **步骤 2：语法检查**

运行：`python -m py_compile app.py`
预期：无输出（exit 0），说明语法正确。

- [ ] **步骤 3：手动验证（mock 模式走通全流程）**

运行：`python -m streamlit run app.py`
预期：浏览器出现深色新界面；侧边栏 Provider 选 **mock**，第①步粘贴一段活动文字，第③步点"🚀 生成 FAQ 初稿"，出现 4 条 mock 问答表格，右侧预览出现气泡，底部状态栏显示"当前 FAQ：4 条"。

- [ ] **步骤 4：提交**

```bash
git add app.py
git commit -m "feat: app界面重构为深色工具型布局(导航/分步卡片/预览/状态栏)"
```

---

### 任务 5：按意见重写面板

**文件：**
- 修改：`app.py`（卡片④内、活动名称之前插入重写面板）

- [ ] **步骤 1：在卡片④插入重写面板**

在 `app.py` 的 `st.markdown("#### ④ 保存与导出")` 之后、`activity_name = ...` 之前插入：

```python
        st.markdown("**🛠 按意见重写某一条**")
        qa_list_now = st.session_state.get("qa_list", [])
        if qa_list_now:
            r_idx = st.selectbox(
                "选择要改的问答",
                range(len(qa_list_now)),
                format_func=lambda i: f"{i+1}. {qa_list_now[i]['question'][:15]}",
                key="rewrite_idx",
            )
            # 预设意见标签：点击自动填入意见框
            presets = [
                ("更口语化", "更口语化一点，像和朋友聊天"),
                ("更正式", "更正式专业一点"),
                ("缩短字数", "更精简，控制在30字内"),
                ("增加互动感", "增加互动感，带语气词"),
            ]
            p_cols = st.columns(4)
            for j, (label, text) in enumerate(presets):
                with p_cols[j]:
                    if st.button(label, key=f"preset_{label}"):
                        st.session_state["rewrite_feedback"] = text
                        st.rerun()
            feedback = st.text_input("你的修改意见", key="rewrite_feedback")
            rewrite_question = st.checkbox("连问题一起改（默认只重写答案）")
            if st.button("🔁 按意见重新生成"):
                if not feedback.strip():
                    st.warning("请先输入修改意见")
                else:
                    try:
                        gen_persona = persona_text + (
                            "\n" + extra_system if extra_system.strip() else ""
                        )
                        new_qa = rewrite_qa(
                            llm, gen_persona,
                            qa_list_now[r_idx]["question"],
                            qa_list_now[r_idx]["answer"],
                            feedback,
                            rewrite_question=rewrite_question,
                        )
                        st.session_state["qa_list"][r_idx] = new_qa
                        st.session_state.pop("rewrite_feedback", None)
                        st.success(f"已重写第 {r_idx + 1} 条")
                        st.rerun()
                    except Exception as e:
                        st.error(f"重写失败：{type(e).__name__}: {e}")
        else:
            st.caption("先生成问答后，可在这里对某一条提出修改意见")
```

- [ ] **步骤 2：语法检查**

运行：`python -m py_compile app.py`
预期：无输出（exit 0）。

- [ ] **步骤 3：手动验证（mock 模式重写一条）**

运行：`python -m streamlit run app.py`
预期：mock 生成 4 条后，卡片④出现重写面板；选第 1 条 → 点预设"更口语化"（意见框自动填入）→ 点"🔁 按意见重新生成" → 提示"已重写第 1 条"，表格对应行更新，右侧预览同步变化。

- [ ] **步骤 4：提交**

```bash
git add app.py
git commit -m "feat: 按意见重写某条问答面板(预设标签/连问题一起改)"
```

---

### 任务 6：README 更新 + 全量测试收尾

**文件：**
- 修改：`README.md`

- [ ] **步骤 1：更新 README 界面与功能说明**

在 README 的功能流程与模块表处补充：
- 界面升级为深色工具型布局（顶部导航 / 左侧配置 / 分步卡片 / 右侧预览 / 底部状态栏）
- LLM 配置支持多 Provider（DeepSeek/豆包/通义/智谱/Mock）与高级参数（温度、最大 Token）
- 新增"按意见重写某一条"功能说明

- [ ] **步骤 2：全量测试**

运行：`python -m pytest tests/ -v`
预期：全部 PASS（原 11 + 新增 9 = 20 个）。

- [ ] **步骤 3：提交**

```bash
git add README.md
git commit -m "docs: 更新README(新布局/多Provider/按意见重写)"
```
