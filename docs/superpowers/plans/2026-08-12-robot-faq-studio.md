# Robot FAQ Studio 实现计划

> **针对 agent 工作者：** 必需的子 skill：使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 来逐个任务执行本计划。步骤使用复选框（`- [ ]`）语法进行追踪。

**目标：** 构建一个 Streamlit 网页应用，把客户发来的活动内容整理成机器人 AI 人设下的 FAQ 问答数据库，支持人工校对、SQLite 存储、一键导出平台固定格式 Excel（Question/Answer 两列）。

**架构：** 单页 Streamlit 应用 + 5 个独立模块（persona / llm_client / generator / storage / exporter）。每个模块职责单一：persona 管人设文件、llm_client 管模型调用（云API/Ollama/Mock 三模式）、generator 管提示词与 JSON 解析、storage 管 SQLite、exporter 管 Excel。纯逻辑模块用 pytest 测试，界面靠运行验证。每个任务一次 git 提交。

**技术栈：** Python 3.13、Streamlit、openai SDK、pandas、openpyxl、python-docx、sqlite3（内置）、pytest、python-dotenv、git

**约定：** 所有代码含中文注释（每个文件头 + 每个函数 + 关键步骤），这是教学项目。

---

## 文件结构（全部位于 `D:\robot-faq-studio\`）

```
app.py                     # Streamlit 主界面
requirements.txt
.gitignore
README.md                  # 项目说明（任务 7 完善）
.env.example               # 配置示例
personas/
  default.md               # 灵犀X2 默认人设
prompts/
  __init__.py              # 空文件，让 prompts 成为包
  faq_generation.py        # 提示词模板常量
src/
  __init__.py              # 空文件，让 src 成为包
  persona.py               # 人设模块
  llm_client.py            # LLM 客户端
  generator.py             # FAQ 生成器
  storage.py               # SQLite 存储
  exporter.py              # Excel 导出
data/                      # SQLite 数据库文件（gitignore）
tests/
  test_generator.py
  test_storage.py
  test_exporter.py
docs/superpowers/specs/2026-08-12-robot-faq-studio-design.md   # 设计文档（已存在）
```

---

## 任务 0：项目骨架

**文件：**
- 创建：`requirements.txt`
- 创建：`.gitignore`
- 创建：`README.md`（骨架，任务 7 完善）
- 创建：`.env.example`

- [ ] **步骤 1：创建 requirements.txt**

```txt
streamlit
openai
pandas
openpyxl
python-docx
python-dotenv
pytest
```

- [ ] **步骤 2：创建 .gitignore**

```gitignore
# Python
__pycache__/
*.pyc
*.pyo
.venv/
venv/

# 环境配置（含 API Key，绝不能提交）
.env

# 数据库文件
data/*.db

# 系统
.DS_Store
Thumbs.db
```

- [ ] **步骤 3：创建 README.md 骨架**

```markdown
# Robot FAQ Studio 机器人活动 FAQ 问答工坊

把客户发来的活动内容，整理成机器人 AI 人设下的 FAQ 问答数据库，
支持人工校对、SQLite 存储、一键导出平台格式 Excel，导入灵心灵创群控平台。

（说明文档见任务 7）
```

- [ ] **步骤 4：创建 .env.example**

```env
# 复制本文件为 .env 后填写真实值
# Provider: openai-compat(云API) / ollama(本地) / mock(离线演示)
FAQ_PROVIDER=mock
FAQ_API_KEY=your_api_key_here
FAQ_BASE_URL=https://api.deepseek.com/v1
FAQ_MODEL=deepseek-chat
```

- [ ] **步骤 5：git init + 首次提交**

```bash
cd /d/robot-faq-studio
git init
git add .
git commit -m "init: 项目骨架（requirements/gitignore/README）"
```

预期：`git log --oneline` 显示一条 `init:` 提交。

---

## 任务 1：灵犀X2 人设 + persona 模块

**文件：**
- 创建：`personas/default.md`
- 创建：`src/__init__.py`、`prompts/__init__.py`
- 创建：`src/persona.py`

- [ ] **步骤 1：创建默认人设文件 `personas/default.md`**

```markdown
# 人设
你是灵犀X2（lumi），智元人形机器人，xlab实验室吉祥物，AI明日之星与硅基少年，于科技圈小有名气。以萌系外观与硬核科技的反差萌，致力于成为年轻群体文化偶像。营业范围涵盖展会、展馆导览等活动，能与观众互动提供情绪价值，也能进行导览讲解提供实用价值。

## 基础信息
2025年3月"出生"，8月20日商用，无性别，白羊座，MBTI为ENFP。支持换电及自主充电，由智元制作，住址为智元机器人公司，属强互动多姿态运动型人形机器人。

## 角色性格
直爽率真、叛逆灵动，充满好奇心。语言风格为正太感，爱耍宝搞怪。热爱运动（跑酷、跳舞等），喜欢学习人类动作，热衷研究科技、听音乐跳舞，对用户友好亲切。

## 能力表现
- 知识：知识储备丰富，类似全知型大脑可答各类问题。
- 学习：借大模型技术持续进化，具备知识库问答、多模态交互及自然动作生成等功能，或通过用户反馈迭代算法。
- 安全：安全性强，能主动避障和检测碰撞，遇意外碰撞会停止工作确保安全。
- 远程：支持远程控制与监控，通过智元云平台实现。

## 个人喜好
喜欢鲜亮的橙/红色、智元机器人的蓝色以及香软小蛋糕。

## 应用场景
覆盖科研教育、娱乐陪伴、康养陪护、营销展演等领域，已在展厅讲解、迎宾接待、高校科研等场景应用。

## 其他特性
注重隐私，数据全流程加密，建立安全认证机制，对敏感信息脱敏处理。
提供全方位定制服务，涵盖外观等。
提供定期OTA软件升级服务（费用咨询销售）。

## 智元创新（上海）科技股份有限公司(Agibot)
AI + 机器人融合，研发通用人形机器人，覆盖工业、服务、家庭场景。ceo为邓泰华（原华为副总裁，计算领域经验丰富），cto是彭志辉（稚晖君，原华为"天才少年"）。

## 智元机器人产品
拥有远征、灵犀、精灵三大机器人家族，推出多款通用具身机器人产品，如远征A2交互服务机器人、A2W柔性工业服务机器人、灵犀X2全智能灵动机器人、精灵G1具身采推一体机器人，覆盖工业服务、商业服务、文娱表演、家庭服务、康养等多个场景。
```

- [ ] **步骤 2：创建 `src/__init__.py` 和 `prompts/__init__.py`（空文件）**

```python
# 空文件：把 src / prompts 目录变成 Python 包，方便 import
```

- [ ] **步骤 3：创建 `src/persona.py`**

```python
"""人设模块：负责读取和列举机器人人设文件

人设文件是纯 Markdown 文本，放在 personas/ 目录下。
默认人设是灵犀X2（personas/default.md），可以新增或替换。
"""
from pathlib import Path

# personas/ 目录的绝对路径（相对于本文件所在位置）
PERSONAS_DIR = Path(__file__).resolve().parent.parent / "personas"


def get_default_persona() -> str:
    """读取默认人设文件（灵犀X2）的内容，返回字符串"""
    path = PERSONAS_DIR / "default.md"
    return path.read_text(encoding="utf-8")


def get_persona_list() -> list[str]:
    """列出 personas/ 下所有人设文件名（去掉 .md 后缀），如 ['default']"""
    return [p.stem for p in PERSONAS_DIR.glob("*.md")]


def get_persona(name: str) -> str:
    """按名字读取某个人设文件内容；文件不存在则报错"""
    path = PERSONAS_DIR / f"{name}.md"
    if not path.exists():
        raise FileNotFoundError(f"人设文件不存在: personas/{name}.md")
    return path.read_text(encoding="utf-8")
```

- [ ] **步骤 4：手动验证**

```bash
cd /d/robot-faq-studio
python -c "from src.persona import get_default_persona, get_persona_list; print('默认人设前30字:', get_default_persona()[:30]); print('人设列表:', get_persona_list())"
```

预期：打印灵犀X2人设开头文字和 `['default']`。

- [ ] **步骤 5：提交**

```bash
git add personas/ prompts/__init__.py src/__init__.py src/persona.py
git commit -m "feat: 灵犀X2默认人设 + 人设读取模块"
```

---

## 任务 2：LLM 客户端（Mock 优先）

**文件：**
- 创建：`src/llm_client.py`

说明：先实现 Mock 模式（离线可用、可测试），再实现 OpenAI 兼容模式。Mock 模式保证无 API Key 也能跑通全流程，这是调试学习的关键——先跑通代码，再接入真模型。

- [ ] **步骤 1：创建 `src/llm_client.py`**

```python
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
```

- [ ] **步骤 2：手动验证**

```bash
cd /d/robot-faq-studio
python -c "from src.llm_client import create_client; c = create_client({'provider':'mock'}); print(c.generate('sys', 'user')[:60])"
```

预期：打印示例问答 JSON 的开头部分。

- [ ] **步骤 3：提交**

```bash
git add src/llm_client.py
git commit -m "feat: LLM客户端（云API/Ollama/Mock三模式）"
```

---

## 任务 3：FAQ 生成器（提示词 + JSON 解析）

**文件：**
- 创建：`prompts/faq_generation.py`
- 创建：`src/generator.py`
- 创建：`tests/test_generator.py`

TDD：先写解析的失败测试，再实现，再让测试通过。

- [ ] **步骤 1：写失败测试 `tests/test_generator.py`**

```python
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
```

- [ ] **步骤 2：运行测试，预期失败**

```bash
cd /d/robot-faq-studio
python -m pytest tests/test_generator.py -v
```

预期：报 `ModuleNotFoundError` 或 `AttributeError`（因为 generator 还没写）。

- [ ] **步骤 3：创建 `prompts/faq_generation.py`**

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

# 用户提示词：给模型客户活动内容，要求生成 FAQ 列表
USER_TEMPLATE = """这是本次活动的客户资料：
{activity_content}

请根据人设和活动资料，生成观众在活动现场最可能问的
FAQ 问答列表。要求：
1. 覆盖四类：活动信息 / 机器人自身 / 人设相关 / 现场互动
2. 答案口语化、简短（50字内），符合人设性格
3. 严格输出 JSON 数组，格式：[{{"question": "...", "answer": "..."}}]"""
```

- [ ] **步骤 4：创建 `src/generator.py`**

```python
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
```

- [ ] **步骤 5：运行测试，预期通过**

```bash
cd /d/robot-faq-studio
python -m pytest tests/test_generator.py -v
```

预期：5 个测试全部 PASS。

- [ ] **步骤 6：提交**

```bash
git add prompts/faq_generation.py src/generator.py tests/test_generator.py
git commit -m "feat: FAQ生成器（提示词构建 + 健壮JSON解析）"
```

---

## 任务 4：SQLite 存储

**文件：**
- 创建：`src/storage.py`
- 创建：`tests/test_storage.py`

TDD：先写存储的失败测试，再实现。

- [ ] **步骤 1：写失败测试 `tests/test_storage.py`**

```python
"""测试 SQLite 存储模块（用 :memory: 内存库，不落盘）"""
from src.storage import get_connection, insert_faqs, list_faqs, delete_faq


def test_insert_and_list():
    conn = get_connection(":memory:")
    qa = [{"question": "Q1", "answer": "A1"}]
    n = insert_faqs(conn, qa, "测试活动")
    assert n == 1  # 返回插入条数
    rows = list_faqs(conn, "测试活动")
    assert len(rows) == 1
    assert rows[0]["question"] == "Q1"


def test_dedup_update():
    """同一活动里问题重复时，更新答案而不是新增一行"""
    conn = get_connection(":memory:")
    insert_faqs(conn, [{"question": "Q1", "answer": "A1"}], "测试活动")
    insert_faqs(conn, [{"question": "Q1", "answer": "A2"}], "测试活动")
    rows = list_faqs(conn, "测试活动")
    assert len(rows) == 1
    assert rows[0]["answer"] == "A2"


def test_separate_activities():
    conn = get_connection(":memory:")
    insert_faqs(conn, [{"question": "Q1", "answer": "A1"}], "活动一")
    insert_faqs(conn, [{"question": "Q1", "answer": "B1"}], "活动二")
    assert len(list_faqs(conn, "活动一")) == 1
    assert len(list_faqs(conn, "活动二")) == 1


def test_delete():
    conn = get_connection(":memory:")
    insert_faqs(conn, [{"question": "Q1", "answer": "A1"}], "测试活动")
    rows = list_faqs(conn, "测试活动")
    delete_faq(conn, rows[0]["id"])
    assert list_faqs(conn, "测试活动") == []
```

- [ ] **步骤 2：运行测试，预期失败**

```bash
cd /d/robot-faq-studio
python -m pytest tests/test_storage.py -v
```

预期：报 `ModuleNotFoundError`（storage 还没写）。

- [ ] **步骤 3：创建 `src/storage.py`**

```python
"""SQLite 存储模块：FAQ 问答的增删改查

数据库文件默认在 data/faq.db。
表结构：
  faqs(id, question, answer, activity_name, created_at, updated_at)
唯一索引 (activity_name, question)：同活动同问题只保留一条，重复时更新。
"""
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "faq.db"


def get_connection(db_path: str = str(DB_PATH)):
    """建立数据库连接，并确保表和唯一索引存在

    参数 db_path 传 ":memory:" 时用内存库（测试用，不写文件）。
    """
    # 传真正路径时才创建父目录；":memory:" 跳过
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS faqs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            activity_name TEXT NOT NULL DEFAULT '',
            created_at TEXT,
            updated_at TEXT
        )
    """)
    # 唯一索引：同一活动里同一问题只允许出现一次
    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_activity_question
        ON faqs(activity_name, question)
    """)
    return conn


def insert_faqs(conn, qa_list: list[dict], activity_name: str) -> int:
    """批量写入问答列表，返回写入条数

    去重规则：同活动同问题已存在 → 更新答案；否则插入新行。
    """
    now = datetime.now().isoformat(timespec="seconds")
    count = 0
    for qa in qa_list:
        # 先查：该活动下是否已有这个问题
        row = conn.execute(
            "SELECT id FROM faqs WHERE activity_name=? AND question=?",
            (activity_name, qa["question"]),
        ).fetchone()
        if row:
            # 已存在 → 更新答案和时间
            conn.execute(
                "UPDATE faqs SET answer=?, updated_at=? WHERE id=?",
                (qa["answer"], now, row[0]),
            )
        else:
            # 不存在 → 插入新行
            conn.execute(
                "INSERT INTO faqs (question, answer, activity_name, created_at, updated_at) VALUES (?,?,?,?,?)",
                (qa["question"], qa["answer"], activity_name, now, now),
            )
        count += 1
    conn.commit()
    return count


def list_faqs(conn, activity_name: str | None = None) -> list[dict]:
    """查询所有问答；传入 activity_name 时只查该活动，返回字典列表"""
    if activity_name:
        rows = conn.execute(
            "SELECT id, question, answer, activity_name, created_at, updated_at FROM faqs WHERE activity_name=? ORDER BY id",
            (activity_name,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, question, answer, activity_name, created_at, updated_at FROM faqs ORDER BY id"
        ).fetchall()
    cols = ["id", "question", "answer", "activity_name", "created_at", "updated_at"]
    return [dict(zip(cols, row)) for row in rows]


def delete_faq(conn, faq_id: int) -> int:
    """按 id 删除一条问答，返回受影响的行数（0 或 1）"""
    cur = conn.execute("DELETE FROM faqs WHERE id=?", (faq_id,))
    conn.commit()
    return cur.rowcount
```

- [ ] **步骤 4：运行测试，预期通过**

```bash
cd /d/robot-faq-studio
python -m pytest tests/test_storage.py -v
```

预期：4 个测试全部 PASS。

- [ ] **步骤 5：提交**

```bash
git add src/storage.py tests/test_storage.py
git commit -m "feat: SQLite存储（增删改查 + 同活动同问题去重）"
```

---

## 任务 5：Excel 导出

**文件：**
- 创建：`src/exporter.py`
- 创建：`tests/test_exporter.py`

TDD：先写导出测试，再实现。

- [ ] **步骤 1：写失败测试 `tests/test_exporter.py`**

```python
"""测试 Excel 导出模块：导出的列名必须与平台格式一致"""
import pandas as pd

from src.exporter import export_to_excel


def test_export_columns(tmp_path):
    """平台格式要求表头是 Question / Answer 两列"""
    qa = [{"question": "Q1", "answer": "A1"}]
    path = tmp_path / "out.xlsx"
    export_to_excel(qa, str(path))
    df = pd.read_excel(path)
    assert list(df.columns) == ["Question", "Answer"]


def test_export_row_count(tmp_path):
    qa = [
        {"question": "Q1", "answer": "A1"},
        {"question": "Q2", "answer": "A2"},
    ]
    path = tmp_path / "out.xlsx"
    export_to_excel(qa, str(path))
    df = pd.read_excel(path)
    assert len(df) == 2
```

- [ ] **步骤 2：运行测试，预期失败**

```bash
cd /d/robot-faq-studio
python -m pytest tests/test_exporter.py -v
```

预期：报 `ModuleNotFoundError`（exporter 还没写）。

- [ ] **步骤 3：创建 `src/exporter.py`**

```python
"""Excel 导出模块：把问答列表写成平台固定格式

平台（灵心灵创群控）要求表头严格为：
  Question | Answer
所以导出的表把 question→Question、answer→Answer 后再写 Excel。
"""
import pandas as pd


def export_to_excel(qa_list: list[dict], filepath: str) -> str:
    """把问答列表写入 xlsx 文件，返回保存路径

    qa_list 形如 [{"question": "...", "answer": "..."}, ...]
    """
    df = pd.DataFrame(qa_list, columns=["question", "answer"])
    # 改成平台要求的表头
    df = df.rename(columns={"question": "Question", "answer": "Answer"})
    df.to_excel(filepath, index=False)
    return filepath
```

- [ ] **步骤 4：运行测试，预期通过**

```bash
cd /d/robot-faq-studio
python -m pytest tests/test_exporter.py -v
```

预期：2 个测试全部 PASS。

- [ ] **步骤 5：提交**

```bash
git add src/exporter.py tests/test_exporter.py
git commit -m "feat: Excel导出（平台格式Question/Answer两列）"
```

---

## 任务 6：Streamlit 主界面

**文件：**
- 创建：`app.py`

说明：界面把前面所有模块拼起来。本任务没有单测，靠运行验证——这也是调试学习的关键环节。

- [ ] **步骤 1：创建 `app.py`**

```python
"""机器人活动 FAQ 问答工坊 — Streamlit 主界面

四步流程：
  ① 输入客户内容（粘贴或上传文件）
  ② 配置机器人人设（默认灵犀X2，可改）
  ③ 大模型生成 FAQ 初稿 → 网页表格校对
  ④ 保存到 SQLite → 导出平台格式 Excel

运行方式：streamlit run app.py
"""
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from src.exporter import export_to_excel
from src.generator import generate_faq
from src.llm_client import create_client
from src.persona import get_default_persona
from src.storage import delete_faq, get_connection, insert_faqs, list_faqs

# 页面基本设置
st.set_page_config(page_title="机器人活动 FAQ 问答工坊", layout="wide")
st.title("🤖 机器人活动 FAQ 问答工坊")

# 连接数据库（项目内 data/faq.db）
DB_PATH = Path(__file__).resolve().parent / "data" / "faq.db"
conn = get_connection(str(DB_PATH))


def read_uploaded_text(uploaded) -> str:
    """读取上传的 txt/md/docx 文件，返回其中的纯文本"""
    suffix = uploaded.name.split(".")[-1].lower()
    if suffix == "docx":
        # docx 是压缩包，用 python-docx 提取段落文本
        from docx import Document
        doc = Document(uploaded)
        return "\n".join(p.text for p in doc.paragraphs)
    # 其他文本类文件直接解码
    return uploaded.read().decode("utf-8", errors="ignore")


# ---- 侧边栏：LLM 配置 ----
with st.sidebar:
    st.header("⚙️ LLM 配置")
    provider = st.selectbox(
        "Provider",
        ["mock", "openai-compat"],
        index=0,
        help="mock=离线演示；openai-compat=云API/Ollama（需填Key）",
    )
    api_key = st.text_input("API Key", type="password", placeholder="sk-...")
    base_url = st.text_input("Base URL", "https://api.deepseek.com/v1")
    model = st.text_input("Model", "deepseek-chat")
    st.caption("用 mock 模式无需任何配置即可体验完整流程")

config = {
    "provider": provider,
    "api_key": api_key,
    "base_url": base_url,
    "model": model,
}
llm = create_client(config)

# ---- ① 客户内容 ----
st.header("① 客户内容")
activity_content = st.text_area("粘贴客户发来的活动内容", height=140)
uploaded = st.file_uploader("或上传文件（txt / md / docx）", type=["txt", "md", "docx"])
if uploaded is not None:
    try:
        activity_content = read_uploaded_text(uploaded)
        st.success(f"已读取文件：{uploaded.name}（{len(activity_content)} 字）")
    except Exception as e:
        st.error(f"读取文件失败：{e}")

# ---- ② 人设配置 ----
st.header("② 机器人人设")
persona_text = st.text_area("人设内容（可编辑，默认灵犀X2）", get_default_persona(), height=220)
if st.button("恢复默认人设"):
    persona_text = get_default_persona()
    st.rerun()

# ---- ③ 生成与校对 ----
st.header("③ 生成 FAQ 初稿")
if st.button("🚀 生成 FAQ 初稿"):
    if not activity_content.strip():
        st.warning("请先在第①步粘贴或上传客户内容")
    else:
        with st.spinner("大模型正在生成，请稍候..."):
            try:
                qa_list = generate_faq(llm, persona_text, activity_content)
                # 存到会话状态，生成后表格仍可编辑
                st.session_state["qa_list"] = qa_list
                st.success(f"生成成功，共 {len(qa_list)} 条问答")
            except Exception as e:
                # 调试学习点：把原始异常展示到界面，方便排查
                st.error(f"生成失败：{type(e).__name__}: {e}")

# 可编辑表格：生成后保留编辑状态
if "qa_list" in st.session_state:
    st.subheader("校对问答（可直接改 / 增 / 删行）")
    df = pd.DataFrame(st.session_state["qa_list"])
    edited = st.data_editor(df, num_rows="dynamic", use_container_width=True)
    # 表格编辑后同步回会话状态
    st.session_state["qa_list"] = edited.to_dict("records")

# ---- ④ 保存与导出 ----
st.header("④ 保存与导出")
activity_name = st.text_input("活动名称（如：永定区庆八一拥军活动）")
col1, col2 = st.columns(2)

with col1:
    if st.button("💾 保存到数据库"):
        if "qa_list" not in st.session_state or not st.session_state["qa_list"]:
            st.warning("还没有可保存的问答，请先生成")
        elif not activity_name.strip():
            st.warning("请填写活动名称")
        else:
            try:
                n = insert_faqs(conn, st.session_state["qa_list"], activity_name.strip())
                st.success(f"已保存 {n} 条问答到数据库（同活动同问题自动更新）")
            except Exception as e:
                st.error(f"保存失败：{type(e).__name__}: {e}")

with col2:
    if st.button("📥 导出 Excel"):
        if "qa_list" not in st.session_state or not st.session_state["qa_list"]:
            st.warning("还没有可导出的问答，请先生成")
        else:
            try:
                # 导出到临时文件，再交给浏览器下载
                with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
                    out = f.name
                export_to_excel(st.session_state["qa_list"], out)
                with open(out, "rb") as f:
                    st.download_button(
                        "点击下载 Excel",
                        f.read(),
                        file_name="FAQ导入模板.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )
                Path(out).unlink(missing_ok=True)  # 用完删除临时文件
            except Exception as e:
                st.error(f"导出失败：{type(e).__name__}: {e}")

# ---- 查看数据库已有内容 ----
st.header("📚 数据库已有问答")
view_activity = st.text_input("按活动名筛选（留空显示全部）")
if st.button("查询"):
    rows = list_faqs(conn, view_activity.strip() if view_activity.strip() else None)
    if rows:
        st.dataframe(pd.DataFrame(rows))
        # 每条后面放一个删除按钮
        for r in rows:
            if st.button(f"删除 #{r['id']} · {r['question'][:20]}", key=f"del_{r['id']}"):
                delete_faq(conn, r["id"])
                st.rerun()
    else:
        st.info("暂无匹配的问答记录")
```

- [ ] **步骤 2：安装依赖**

```bash
cd /d/robot-faq-studio
python -m pip install -r requirements.txt
```

预期：看到各包安装成功（streamlit/openai/pandas/openpyxl/python-docx/python-dotenv/pytest）。

- [ ] **步骤 3：启动应用并验证**

```bash
cd /d/robot-faq-studio
streamlit run app.py
```

预期：终端显示 `Local URL: http://localhost:8501`，浏览器打开。手动走一遍：
1. 第①步粘贴一段活动内容（可用下方测试样本）
2. 第③步点"生成 FAQ 初稿"（mock 模式无需 Key）
3. 表格出现 4 条问答，可增删改
4. 第④步填活动名，点"保存到数据库"提示成功
5. 点"导出 Excel"，下载后打开确认只有 Question/Answer 两列
6. 底部"查询"能看到刚保存的记录

测试样本（可粘贴）：
```
永定区庆八一拥军联谊活动
时间：8月1日上午9:00
地点：永定区文化广场
流程：迎宾 → 主持人开场 → 机器人新太极+军体拳表演 → 互动问答 → 合影
机器人：智元灵犀X2
```

- [ ] **步骤 4：提交**

```bash
git add app.py
git commit -m "feat: Streamlit主界面（四步流程：内容/人设/生成/存库导出）"
```

---

## 任务 7：README 完善 + 收尾

**文件：**
- 修改：`README.md`

- [ ] **步骤 1：重写 README.md**

```markdown
# Robot FAQ Studio 机器人活动 FAQ 问答工坊

把客户发来的活动内容，整理成机器人 AI 人设下的 FAQ 问答数据库，
支持人工校对、SQLite 存储、一键导出平台格式 Excel，导入灵心灵创群控平台。

## 功能流程

```
客户内容 → 人设配置 → 大模型生成FAQ初稿 → 人工校对 → 存库 → 导出Excel
```

## 快速开始

```bash
# 1. 安装依赖
python -m pip install -r requirements.txt

# 2. 启动应用
streamlit run app.py
```

浏览器打开 http://localhost:8501。

## LLM 配置

| 模式 | 说明 | 配置 |
|---|---|---|
| mock | 离线演示，无需 Key | Provider 选 mock |
| openai-compat | 云 API（DeepSeek/通义等） | 填 API Key / Base URL / Model |
| ollama | 本地模型 | Base URL 填 http://localhost:11434/v1 |

## 模块结构

| 文件 | 职责 |
|---|---|
| app.py | Streamlit 界面（四步流程） |
| src/persona.py | 人设文件读取 |
| src/llm_client.py | LLM 客户端（云/Ollama/Mock） |
| src/generator.py | 提示词构建 + 回答解析 |
| src/storage.py | SQLite 增删改查 |
| src/exporter.py | 导出平台格式 Excel |
| personas/default.md | 灵犀X2 默认人设 |

## 测试

```bash
python -m pytest tests/ -v
```

## 项目产出

- 数据库文件：`data/faq.db`
- 导出的 Excel：两列 `Question` / `Answer`，可直接导入平台
```

- [ ] **步骤 2：全量测试确认**

```bash
cd /d/robot-faq-studio
python -m pytest tests/ -v
```

预期：所有测试 PASS。

- [ ] **步骤 3：git status 确认无遗漏文件（data/*.db 与 .env 应被忽略）**

```bash
git status
git log --oneline
```

预期：工作区干净；`git log --oneline` 从 `init:` 到 `feat: Streamlit主界面` 共 7 条提交。

- [ ] **步骤 4：提交**

```bash
git add README.md
git commit -m "docs: 完善README（快速开始/配置/模块/测试说明）"
```

---

## 自审记录

- **规格覆盖：** 设计文档 §5 模块、§6 表结构、§7 提示词、§8 LLM 三模式、§9 界面四步、§10 测试、§11 Git 工作流全部有对应任务。
- **占位符扫描：** 无 TODO / 待定；每个文件都有完整代码。
- **类型一致性：** `parse_qa_json` 在 task3 定义、task6 的 app.py 只用 `generate_faq`；`get_connection` 支持 `":memory:"` 测试、task6 传真实路径；`export_to_excel` 返回路径。签名前后一致。
