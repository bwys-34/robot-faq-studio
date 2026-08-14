# robot-faq-studio 二期实现计划：历史作品 + 人设库 + 配置持久化

> **针对 agent 工作者：** 必需的子 skill：使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 来逐个任务执行本计划。步骤使用复选框（`- [ ]`）语法进行追踪。

**目标：** 把 robot-faq-studio 升级为可落地产品：历史作品完整还原（activities 表）、人设库（personas 表 + 界面）、LLM 配置持久化（settings.json），界面改为顶部分页签三页面。

**架构：** 存储层新增 `activities`/`personas` 表并给 `faqs` 加 `activity_id` 列（幂等迁移）；新增 `src/settings.py` 读写配置；`persona.py` 增加首次启动 seed；`app.py` 改为 `st.radio` 分页签结构（FAQ生成 / 人设库 / 历史作品），三页面共用侧边栏与底部状态栏。逻辑模块全程 TDD，UI 任务用 py_compile + AppTest 冒烟。

**技术栈：** Streamlit、SQLite、pandas、pytest。

设计文档：`docs/superpowers/specs/2026-08-14-robot-faq-studio-v2-design.md`

执行方式：在 main 分支直接提交（用户已确认不走分支/worktree）。

---

### 任务 1：配置持久化模块 settings（TDD）

**文件：**
- 创建：`src/settings.py`
- 创建：`tests/test_settings.py`
- 修改：`.gitignore`（末尾追加一行）

- [ ] **步骤 1：写失败测试**

`tests/test_settings.py`：

```python
"""测试配置持久化：读写一致 + 文件损坏回退默认"""
from src.settings import DEFAULT_SETTINGS, load_settings, save_settings


def test_load_returns_defaults_when_missing(tmp_path):
    """配置文件不存在时返回默认配置"""
    settings = load_settings(str(tmp_path / "no.json"))
    assert settings == DEFAULT_SETTINGS


def test_save_then_load_roundtrip(tmp_path):
    """保存后读回，覆盖的字段一致、未覆盖的字段仍是默认值"""
    p = tmp_path / "settings.json"
    save_settings({"provider": "mock", "temperature": 0.5}, str(p))
    settings = load_settings(str(p))
    assert settings["provider"] == "mock"
    assert settings["temperature"] == 0.5
    assert settings["max_tokens"] == DEFAULT_SETTINGS["max_tokens"]


def test_load_falls_back_on_corrupt_file(tmp_path):
    """文件损坏（非法 JSON）时回退默认值，不抛异常"""
    p = tmp_path / "settings.json"
    p.write_text("{ 这不是合法 JSON", encoding="utf-8")
    assert load_settings(str(p)) == DEFAULT_SETTINGS
```

- [ ] **步骤 2：运行测试确保它失败**

运行：`python -m pytest tests/test_settings.py -v`
预期：FAIL，报 `cannot import name 'DEFAULT_SETTINGS'`

- [ ] **步骤 3：写实现**

`src/settings.py`：

```python
"""配置持久化：把 LLM 配置存到 data/settings.json

设计决策：settings.json 只存非敏感配置（Provider/模型/温度等），
API Key 永不写入，继续从 .env 或侧边栏手填，避免密钥进仓库。
文件不存在或内容损坏时回退默认值，不让应用崩溃。
"""
import json
from pathlib import Path

# 默认配置：与 .env 缺省一致
DEFAULT_SETTINGS = {
    "provider": "deepseek",
    "model": "deepseek-chat",
    "base_url": "https://api.deepseek.com/v1",
    "temperature": 1.3,
    "max_tokens": 2048,
    "extra_system": "",
}

SETTINGS_PATH = Path(__file__).resolve().parent.parent / "data" / "settings.json"


def load_settings(path: str = str(SETTINGS_PATH)) -> dict:
    """读取配置文件，返回 dict；缺失/损坏时回退默认值

    合并策略：默认值打底，文件里出现的字段覆盖默认值。
    """
    settings = dict(DEFAULT_SETTINGS)
    p = Path(path)
    if not p.exists():
        return settings
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return settings
        for key in settings:
            if key in data:
                settings[key] = data[key]
    except (json.JSONDecodeError, OSError):
        pass  # 文件损坏：回退默认
    return settings


def save_settings(settings: dict, path: str = str(SETTINGS_PATH)) -> None:
    """把配置写入文件（自动创建父目录）"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
```

- [ ] **步骤 4：运行测试确保通过**

运行：`python -m pytest tests/test_settings.py -v`
预期：3 个测试全 PASS。

- [ ] **步骤 5：把 settings.json 加进 .gitignore**

读 `.gitignore`，末尾追加：

```
# 本地运行时生成的配置（不含密钥，但防本地值漂进仓库）
data/settings.json
```

- [ ] **步骤 6：提交**

```bash
git add src/settings.py tests/test_settings.py .gitignore
git commit -m "feat: 配置持久化模块(settings.json 读写/损坏回退)"
```

---

### 任务 2：存储层升级 — activities / personas 表 + faqs 关联（TDD）

**文件：**
- 修改：`src/storage.py`（建表加列 + 新增 CRUD 函数）
- 修改：`tests/test_storage.py`（末尾追加二期测试）

- [ ] **步骤 1：写失败测试**

在 `tests/test_storage.py` 末尾追加：

```python
"""--- 二期：历史作品(activities) 与人设库(personas) ---"""


def test_save_activity_creates_and_counts_faqs():
    """保存一个完整作品：activities 有一行，faq_count 对得上"""
    conn = get_connection(":memory:")
    aid = save_activity(conn, "活动X", "活动原文", "灵犀X2", "人设快照",
                        [{"question": "Q1", "answer": "A1"}])
    assert aid is not None
    acts = list_activities(conn)
    assert len(acts) == 1
    assert acts[0]["name"] == "活动X"
    assert acts[0]["content"] == "活动原文"
    assert acts[0]["faq_count"] == 1


def test_save_activity_same_name_updates_in_place():
    """同名活动再次保存：复用同一作品，更新内容与答案"""
    conn = get_connection(":memory:")
    aid1 = save_activity(conn, "活动X", "旧内容", "灵犀X2", "快照1",
                         [{"question": "Q1", "answer": "A1"}])
    aid2 = save_activity(conn, "活动X", "新内容", "灵犀X2", "快照2",
                         [{"question": "Q1", "answer": "A2"}])
    assert aid1 == aid2  # 同名复用同一作品 id
    acts = list_activities(conn)
    assert len(acts) == 1
    assert acts[0]["content"] == "新内容"
    faqs = list_faqs_by_activity(conn, aid1)
    assert len(faqs) == 1
    assert faqs[0]["answer"] == "A2"


def test_list_faqs_by_activity_only_returns_that_activity():
    """按 activity_id 只查回该作品的问答，且带 activity_id 字段"""
    conn = get_connection(":memory:")
    aid = save_activity(conn, "活动X", "内容", "灵犀X2", "快照",
                        [{"question": "Q1", "answer": "A1"}])
    save_activity(conn, "活动Y", "内容", "灵犀X2", "快照",
                  [{"question": "Q2", "answer": "B1"}])
    faqs = list_faqs_by_activity(conn, aid)
    assert len(faqs) == 1
    assert faqs[0]["question"] == "Q1"
    assert faqs[0]["activity_id"] == aid


def test_delete_activity_cascades_faqs():
    """删除作品会级联删除其名下问答"""
    conn = get_connection(":memory:")
    aid = save_activity(conn, "活动X", "内容", "灵犀X2", "快照",
                        [{"question": "Q1", "answer": "A1"}])
    delete_activity(conn, aid)
    assert list_activities(conn) == []
    assert list_faqs_by_activity(conn, aid) == []


def test_persona_insert_and_list():
    """新增人设后能列出来"""
    conn = get_connection(":memory:")
    assert insert_persona(conn, "小度", "我是小度") is True
    rows = list_personas(conn)
    assert len(rows) == 1
    assert rows[0]["name"] == "小度"


def test_persona_name_conflict_returns_false():
    """人设名字重复时返回 False，不写入"""
    conn = get_connection(":memory:")
    insert_persona(conn, "小度", "内容1")
    assert insert_persona(conn, "小度", "内容2") is False
    assert len(list_personas(conn)) == 1


def test_persona_update_and_delete():
    """能改名改内容、能删除"""
    conn = get_connection(":memory:")
    insert_persona(conn, "小度", "内容1")
    pid = list_personas(conn)[0]["id"]
    assert update_persona(conn, pid, "小度新", "内容2") is True
    rows = list_personas(conn)
    assert rows[0]["name"] == "小度新"
    delete_persona(conn, pid)
    assert list_personas(conn) == []
```

- [ ] **步骤 2：运行测试确保它失败**

运行：`python -m pytest tests/test_storage.py -v`
预期：新增测试 FAIL，报 `cannot import name 'save_activity'` 等。

- [ ] **步骤 3：写实现**

修改 `src/storage.py`：
1. `get_connection` 里，在现有 `faqs` 建表和唯一索引之后，追加建两张新表 + faqs 幂等加列（替换整个函数体，原建表逻辑保留）：

```python
def get_connection(db_path: str = str(DB_PATH)):
    """建立数据库连接，并确保所有表和索引存在（幂等）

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
    # 二期：历史作品表（一个活动 = 一个作品，活动名唯一）
    conn.execute("""
        CREATE TABLE IF NOT EXISTS activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            content TEXT NOT NULL,
            persona_name TEXT NOT NULL,
            persona_snapshot TEXT NOT NULL,
            created_at TEXT,
            updated_at TEXT
        )
    """)
    # 二期：人设库表（名字唯一）
    conn.execute("""
        CREATE TABLE IF NOT EXISTS personas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            content TEXT NOT NULL,
            created_at TEXT,
            updated_at TEXT
        )
    """)
    # 二期：faqs 幂等加 activity_id 列（旧数据为 NULL，加列前检查避免重复执行）
    cols = [r[1] for r in conn.execute("PRAGMA table_info(faqs)")]
    if "activity_id" not in cols:
        conn.execute("ALTER TABLE faqs ADD COLUMN activity_id INTEGER")
    return conn
```

2. 修改 `insert_faqs` 加可选参数 `activity_id=None`（替换整个函数体）：

```python
def insert_faqs(conn, qa_list: list[dict], activity_name: str, activity_id: int | None = None) -> int:
    """批量写入问答列表，返回写入条数

    去重规则：同活动同问题已存在 → 更新答案；否则插入新行。
    activity_id 传入时回填到 faqs 行，用于关联历史作品。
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
            # 不存在 → 插入新行（含 activity_id）
            conn.execute(
                "INSERT INTO faqs (question, answer, activity_name, activity_id, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                (qa["question"], qa["answer"], activity_name, activity_id, now, now),
            )
        count += 1
    conn.commit()
    return count
```

3. 在文件末尾追加二期函数：

```python
# ==================== 二期：历史作品（activities） ====================


def save_activity(conn, name: str, content: str, persona_name: str,
                  persona_snapshot: str, qa_list: list[dict]) -> int:
    """保存一个完整作品：upsert activities 行 + 写 faqs（回填 activity_id）

    name 已存在 → 更新该作品的 content/人设快照/时间；否则新建。
    faqs 沿用 (activity_name, question) 去重更新，activity_name 与 activities.name 一致。
    返回 activities.id。
    """
    now = datetime.now().isoformat(timespec="seconds")
    row = conn.execute("SELECT id FROM activities WHERE name=?", (name,)).fetchone()
    if row:
        act_id = row[0]
        conn.execute(
            "UPDATE activities SET content=?, persona_name=?, persona_snapshot=?, updated_at=? WHERE id=?",
            (content, persona_name, persona_snapshot, now, act_id),
        )
    else:
        cur = conn.execute(
            "INSERT INTO activities (name, content, persona_name, persona_snapshot, created_at, updated_at) VALUES (?,?,?,?,?,?)",
            (name, content, persona_name, persona_snapshot, now, now),
        )
        act_id = cur.lastrowid
    insert_faqs(conn, qa_list, name, activity_id=act_id)
    conn.commit()
    return act_id


def list_activities(conn, keyword: str | None = None) -> list[dict]:
    """列出所有作品（含每个作品的问答条数），可按活动名模糊筛选，按更新时间倒序"""
    base = """
        SELECT a.id, a.name, a.content, a.persona_name, a.persona_snapshot,
               a.created_at, a.updated_at, COUNT(f.id) AS faq_count
        FROM activities a LEFT JOIN faqs f ON f.activity_id = a.id
    """
    cols = ["id", "name", "content", "persona_name", "persona_snapshot",
            "created_at", "updated_at", "faq_count"]
    if keyword:
        rows = conn.execute(
            base + " WHERE a.name LIKE ? GROUP BY a.id ORDER BY a.updated_at DESC",
            (f"%{keyword}%",),
        ).fetchall()
    else:
        rows = conn.execute(
            base + " GROUP BY a.id ORDER BY a.updated_at DESC"
        ).fetchall()
    return [dict(zip(cols, row)) for row in rows]


def get_activity(conn, activity_id: int) -> dict | None:
    """按 id 查单个作品（不含问答）；不存在返回 None"""
    row = conn.execute(
        "SELECT id, name, content, persona_name, persona_snapshot, created_at, updated_at FROM activities WHERE id=?",
        (activity_id,),
    ).fetchone()
    if not row:
        return None
    cols = ["id", "name", "content", "persona_name", "persona_snapshot", "created_at", "updated_at"]
    return dict(zip(cols, row))


def list_faqs_by_activity(conn, activity_id: int) -> list[dict]:
    """按 activity_id 查某作品名下的所有问答"""
    rows = conn.execute(
        "SELECT id, question, answer, activity_name, activity_id, created_at, updated_at FROM faqs WHERE activity_id=? ORDER BY id",
        (activity_id,),
    ).fetchall()
    cols = ["id", "question", "answer", "activity_name", "activity_id", "created_at", "updated_at"]
    return [dict(zip(cols, row)) for row in rows]


def delete_activity(conn, activity_id: int) -> int:
    """删除一个作品，并级联删除其名下问答，返回删除的作品行数"""
    conn.execute("DELETE FROM faqs WHERE activity_id=?", (activity_id,))
    cur = conn.execute("DELETE FROM activities WHERE id=?", (activity_id,))
    conn.commit()
    return cur.rowcount


# ==================== 二期：人设库（personas） ====================


def insert_persona(conn, name: str, content: str) -> bool:
    """新增一个人设；名字已存在返回 False"""
    now = datetime.now().isoformat(timespec="seconds")
    try:
        conn.execute(
            "INSERT INTO personas (name, content, created_at, updated_at) VALUES (?,?,?,?)",
            (name, content, now, now),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False


def list_personas(conn) -> list[dict]:
    """列出所有人设，按 id 升序"""
    rows = conn.execute(
        "SELECT id, name, content, created_at, updated_at FROM personas ORDER BY id"
    ).fetchall()
    cols = ["id", "name", "content", "created_at", "updated_at"]
    return [dict(zip(cols, row)) for row in rows]


def update_persona(conn, persona_id: int, name: str, content: str) -> bool:
    """更新人设的名字和内容；新名字与他人冲突返回 False"""
    now = datetime.now().isoformat(timespec="seconds")
    try:
        conn.execute(
            "UPDATE personas SET name=?, content=?, updated_at=? WHERE id=?",
            (name, content, now, persona_id),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False


def delete_persona(conn, persona_id: int) -> int:
    """删除一个人设，返回受影响行数"""
    cur = conn.execute("DELETE FROM personas WHERE id=?", (persona_id,))
    conn.commit()
    return cur.rowcount
```

- [ ] **步骤 4：运行测试确保通过**

运行：`python -m pytest tests/test_storage.py -v`
预期：原 4 个 + 新增 7 个全 PASS。同时跑全量：`python -m pytest tests/ -q`，应仍全绿（一期 19 + 任务1 3 + 本任务 7 = 29）。

- [ ] **步骤 5：提交**

```bash
git add src/storage.py tests/test_storage.py
git commit -m "feat: 存储层升级(activities/personas表 + faqs关联activity_id)"
```

---

### 任务 3：首次启动 seed 默认人设进库（TDD）

**文件：**
- 修改：`src/persona.py`（追加 seed_personas）
- 创建：`tests/test_persona.py`

- [ ] **步骤 1：写失败测试**

`tests/test_persona.py`：

```python
"""测试默认人设 seed 逻辑（用 :memory: 库，不落盘）"""
from src.persona import get_default_persona, seed_personas
from src.storage import get_connection, list_personas


def test_seed_inserts_default_persona_once():
    """首次 seed：personas 表里出现默认人设，内容与 default.md 一致"""
    conn = get_connection(":memory:")
    seed_personas(conn)
    rows = list_personas(conn)
    assert len(rows) == 1
    assert rows[0]["name"] == "灵犀X2"
    assert rows[0]["content"] == get_default_persona()


def test_seed_is_idempotent():
    """重复调用不再重复插入"""
    conn = get_connection(":memory:")
    seed_personas(conn)
    seed_personas(conn)
    assert len(list_personas(conn)) == 1
```

- [ ] **步骤 2：运行测试确保它失败**

运行：`python -m pytest tests/test_persona.py -v`
预期：FAIL，报 `cannot import name 'seed_personas'`

- [ ] **步骤 3：写实现**

`src/persona.py` 顶部加 import，末尾追加函数：

```python
"""人设模块：负责读取和列举机器人人设文件

人设文件是纯 Markdown 文本，放在 personas/ 目录下。
默认人设是灵犀X2（personas/default.md），可以新增或替换。
二期：seed_personas 把默认人设灌进数据库的人设库表（首次启动）。
"""
from datetime import datetime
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


def seed_personas(conn) -> None:
    """首次启动把默认人设灌进 personas 表；表非空则跳过（幂等）"""
    if conn.execute("SELECT COUNT(*) FROM personas").fetchone()[0] > 0:
        return
    content = get_default_persona()
    now = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO personas (name, content, created_at, updated_at) VALUES (?,?,?,?)",
        ("灵犀X2", content, now, now),
    )
    conn.commit()
```

- [ ] **步骤 4：运行测试确保通过**

运行：`python -m pytest tests/test_persona.py -v`
预期：2 个测试全 PASS。全量：`python -m pytest tests/ -q` 应为 31 个全绿。

- [ ] **步骤 5：提交**

```bash
git add src/persona.py tests/test_persona.py
git commit -m "feat: 首次启动seed默认人设进库"
```

---

### 任务 4：app.py 分页签结构 + 配置持久化接入

**文件：**
- 修改：`app.py`（导航改分页签、侧边栏接 settings.json、主区按 page 分支、卡片①④加 key）

本任务只搭骨架：三个页面能切换；人设库页/历史作品页先放占位（后续任务填充）。侧边栏 LLM 配置三页共用并接入配置持久化。

- [ ] **步骤 1：改 import 与全局设置**

在 `app.py` 顶部改两处：
- `from src.persona import get_default_persona` → `from src.persona import get_default_persona, seed_personas`
- 新增 `from src.settings import SETTINGS_PATH, load_settings, save_settings`
- `from src.storage import ...` 行改为 `from src.storage import get_connection, insert_faqs, list_faqs, delete_faq`（保持现有；personas/activities 相关 import 在任务 5/6 再加）

连接数据库之后追加：

```python
# 首次启动：把默认人设灌进人设库（表非空则跳过）
seed_personas(conn)
```

- [ ] **步骤 2：顶部导航改版 + 分页签 radio**

把现有顶部 HTML 导航块（`.faq-topnav`）整段替换为（去掉死的"人设库/模板中心/历史作品"标签，版本升 v1.2）：

```python
# ==================== 顶部导航条 ====================
st.markdown("""
<div class="faq-topnav">
  <span class="brand">🤖 机器人活动 FAQ 问答工坊</span>
  <span class="ver">v1.2</span>
  <span style="margin-left:auto"></span>
  <span class="nav-item">🌓</span>
  <span class="avatar">郑</span>
</div>
""", unsafe_allow_html=True)

# 页面切换（三个标签页）
page = st.radio(
    "导航",
    ["faq", "personas", "history"],
    format_func=lambda v: {"faq": "📄 FAQ 生成", "personas": "🤖 人设库", "history": "🗂️ 历史作品"}[v],
    horizontal=True,
    label_visibility="collapsed",
    key="page",
)
```

- [ ] **步骤 3：侧边栏接入配置持久化**

在 `with st.sidebar:` 内部、`st.markdown("### ⚙️ LLM 配置")` 之后，把现有"若存在已保存的配置…恢复"恢复块整体替换为：

```python
    # 启动时从 settings.json 恢复配置（无则保持 .env / 默认），并校验 provider/model
    _saved = load_settings()
    _models = PROVIDER_PRESETS.get(_saved.get("provider"), {}).get("models", [])
    if _saved.get("provider") in PROVIDER_PRESETS:
        st.session_state["cfg_provider"] = _saved["provider"]
    if _saved.get("model") in _models:
        st.session_state["cfg_model"] = _saved["model"]
    if "base_url" in _saved:
        st.session_state["cfg_base_url"] = _saved["base_url"]
    if "temperature" in _saved:
        st.session_state["cfg_temperature"] = _saved["temperature"]
    if "max_tokens" in _saved:
        st.session_state["cfg_max_tokens"] = _saved["max_tokens"]
    if "extra_system" in _saved:
        st.session_state["cfg_extra_system"] = _saved["extra_system"]
```

`extra_system` 的 `st.text_area` 加 `key="cfg_extra_system"`。把"高级参数"里两个按钮替换为：

```python
        if st.button("💾 保存配置"):
            save_settings({
                "provider": provider, "model": model, "base_url": base_url,
                "temperature": temperature, "max_tokens": max_tokens,
                "extra_system": extra_system,
            })
            st.toast("配置已保存到 data/settings.json")
        if st.button("↩️ 重置默认"):
            SETTINGS_PATH.unlink(missing_ok=True)
            for _k in ["cfg_provider", "cfg_model", "cfg_api_key", "cfg_base_url",
                       "cfg_temperature", "cfg_max_tokens", "cfg_extra_system"]:
                st.session_state.pop(_k, None)
            st.rerun()
```

注意：api_key 不写入 settings.json（安全设计，继续 .env / 手填）。

- [ ] **步骤 4：主区按 page 分支**

把 `# ==================== 主区 + 右侧预览 ====================` 到文件末尾**数据库查询区结束**之间的全部内容（主区 + 右侧预览 + 底部状态栏 + 数据库查询区）重排为以下结构：

```python
# ==================== 页面内容（按顶部标签切换） ====================
if page == "faq":
    # ---- 主区 + 右侧预览（原样移入，仅两处加 key） ----
    col_main, col_preview = st.columns([3, 1], gap="large")
    with col_main:
        ...四步卡片原样...
    with col_preview:
        ...预览原样...
    # ---- 数据库查询区（旧版，只留在 FAQ 页底部） ----
    st.markdown("---")
    st.header("📚 数据库已有问答")
    ...原查询区原样...
elif page == "personas":
    st.info("🤖 人设库建设中（下一步实现）")
elif page == "history":
    st.info("🗂️ 历史作品建设中（下一步实现）")

# ==================== 底部状态栏（三个页面共用） ====================
...原状态栏原样...
```

注意：
- 数据库查询区**移入 FAQ 页分支**（历史作品页有专属的作品管理列表，不再需要旧查询区）。
- 底部状态栏**留在分支外**，三页共用。
- 同时给两个 widget 加 key（为历史作品"打开回填"铺路）：
  - 卡片①：`activity_content = st.text_area("粘贴客户发来的活动内容", height=120)` → 加 `key="activity_content"`
  - 卡片④：`activity_name = st.text_input("活动名称（如：永定区庆八一拥军活动）")` → 加 `key="activity_name"`

- [ ] **步骤 5：语法检查**

运行：`python -m py_compile app.py`
预期：无输出（exit 0）。

- [ ] **步骤 6：AppTest 冒烟（三页切换）**

在项目根目录运行（git bash heredoc）：

```bash
python - <<'PY'
from streamlit.testing.v1 import AppTest
at = AppTest.from_file("app.py", default_timeout=60).run()
assert at.radio[0].value == "faq"
at.radio[0].set_value("personas").run()
assert at.session_state["page"] == "personas"
at.radio[0].set_value("history").run()
assert at.session_state["page"] == "history"
at.radio[0].set_value("faq").run()
assert "客户内容" in "".join(m.value for m in at.markdown)
print("SMOKE OK")
PY
```

预期：输出 `SMOKE OK`，无异常。

- [ ] **步骤 7：提交**

```bash
git add app.py
git commit -m "feat: app分页签结构(FAQ/人设库/历史作品) + 配置持久化接入"
```

---

### 任务 5：人设库页面 + 卡片②从人设库选用

**文件：**
- 修改：`app.py`（人设库页分支替换占位；卡片②加"从人设库选用"下拉）

- [ ] **步骤 1：改 import**

`from src.storage import ...` 行改为：

```python
from src.storage import (
    delete_faq, delete_persona, get_connection, insert_faqs,
    insert_persona, list_faqs, list_personas, update_persona,
)
```

（history 页需要的函数在任务 6 再加。）

- [ ] **步骤 2：把任务 4 的 `elif page == "personas":` 占位整段替换为人设库页**

```python
elif page == "personas":
    st.markdown("#### 🤖 人设库")
    # 新建人设
    with st.form("new_persona_form"):
        st.markdown("**新建人设**")
        np_name = st.text_input("名字")
        np_content = st.text_area("人设内容", height=140)
        if st.form_submit_button("💾 保存人设"):
            if not np_name.strip() or not np_content.strip():
                st.warning("名字和内容都不能为空")
            elif not insert_persona(conn, np_name.strip(), np_content.strip()):
                st.error(f"人设「{np_name.strip()}」已存在")
            else:
                st.success(f"已保存人设：{np_name.strip()}")
                st.rerun()
    st.markdown("---")
    st.markdown("**现有的人设**")
    _personas = list_personas(conn)
    if not _personas:
        st.caption("人设库为空（正常情况下首次启动会自动 seed 默认人设）")
    for _p in _personas:
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
            c1.markdown(f"**{escape(_p['name'])}**\n\n{escape(_p['content'][:60])}…")
            if c2.button("设为当前", key=f"use_{_p['id']}"):
                st.session_state["persona_text"] = _p["content"]
                st.session_state["persona_selector"] = "（手动编辑）"
                st.session_state["page"] = "faq"
                st.rerun()
            if c3.button("编辑", key=f"edit_{_p['id']}"):
                st.session_state["edit_pid"] = _p["id"]
                st.session_state["edit_name"] = _p["name"]
                st.session_state["edit_content"] = _p["content"]
                st.rerun()
            if c4.button("删除", key=f"delp_{_p['id']}"):
                st.session_state["confirm_del_persona"] = _p["id"]
                st.rerun()
    # 编辑表单（点了编辑才显示）
    if st.session_state.get("edit_pid"):
        with st.form("edit_persona_form"):
            st.markdown("**编辑人设**")
            ep_name = st.text_input("名字", st.session_state["edit_name"])
            ep_content = st.text_area("人设内容", st.session_state["edit_content"], height=140)
            if st.form_submit_button("💾 保存修改"):
                ok = update_persona(
                    conn, st.session_state["edit_pid"], ep_name.strip(), ep_content.strip(),
                )
                if not ok:
                    st.error("新名字已存在")
                else:
                    for _k in ["edit_pid", "edit_name", "edit_content"]:
                        st.session_state.pop(_k, None)
                    st.rerun()
    # 删除二次确认
    _cid = st.session_state.get("confirm_del_persona")
    if _cid:
        st.warning("确定删除这个人设？历史作品里保存的人设快照不受影响。")
        cc1, cc2 = st.columns(2)
        with cc1:
            if st.button("✅ 确认删除", key="confirm_del_persona_yes"):
                delete_persona(conn, _cid)
                st.session_state.pop("confirm_del_persona", None)
                st.rerun()
        with cc2:
            if st.button("取消", key="confirm_del_persona_no"):
                st.session_state.pop("confirm_del_persona", None)
                st.rerun()
```

- [ ] **步骤 3：卡片②加「从人设库选用」下拉**

在卡片② `st.markdown("#### ② 机器人人设")` 之后、`if st.session_state.pop("persona_reset", False):` 之前插入：

```python
        # 从人设库选用：选中后覆盖人设文本区，并把下拉重置回“手动编辑”，避免反复覆盖手动修改
        _personas = list_personas(conn)
        st.selectbox(
            "从人设库选用（选中后覆盖下方内容）",
            ["（手动编辑）"] + [p["name"] for p in _personas],
            key="persona_selector",
        )
        if st.session_state.get("persona_selector") != "（手动编辑）":
            _pname = st.session_state["persona_selector"]
            for _p in _personas:
                if _p["name"] == _pname:
                    st.session_state["persona_text"] = _p["content"]
            st.session_state["persona_selector"] = "（手动编辑）"
            st.rerun()
```

- [ ] **步骤 4：语法检查**

运行：`python -m py_compile app.py`
预期：无输出（exit 0）。

- [ ] **步骤 5：AppTest 冒烟（人设库页 + 卡片②下拉）**

```bash
python - <<'PY'
from streamlit.testing.v1 import AppTest
at = AppTest.from_file("app.py", default_timeout=60).run()
at.radio[0].set_value("personas").run()
assert "人设库" in "".join(m.value for m in at.markdown)
assert len(at.form) >= 1  # 新建人设表单
at.radio[0].set_value("faq").run()
assert any("从人设库选用" in s.label for s in at.selectbox)
print("SMOKE OK")
PY
```

预期：输出 `SMOKE OK`，无异常。

- [ ] **步骤 6：提交**

```bash
git add app.py
git commit -m "feat: 人设库页面(新建/设为当前/编辑/删除) + 卡片②从人设库选用"
```

---

### 任务 6：历史作品页面 + 保存完整作品

**文件：**
- 修改：`app.py`（历史作品页分支替换占位；卡片④保存逻辑改为 save_activity）

- [ ] **步骤 1：改 import**

`from src.storage import ...` 行改为（覆盖任务 5 的 import；`insert_faqs` 被 save_activity 取代，不再直接使用，故从 import 中去掉）：

```python
from src.storage import (
    delete_activity, delete_faq, delete_persona, get_connection,
    insert_persona, list_activities, list_faqs, list_faqs_by_activity,
    list_personas, save_activity, update_persona,
)
```

- [ ] **步骤 2：卡片④保存逻辑改为保存完整作品**

把现有保存按钮里的调用：

```python
                        n = insert_faqs(conn, st.session_state["qa_list"], activity_name.strip())
                        st.session_state["last_save_time"] = "刚刚"
                        st.success(f"已保存 {n} 条问答到数据库")
```

替换为：

```python
                        # 保存完整作品：活动原文 + 人设快照 + 问答（同名活动覆盖更新）
                        save_activity(
                            conn, activity_name.strip(), activity_content,
                            persona_text, persona_text, st.session_state["qa_list"],
                        )
                        st.session_state["last_save_time"] = "刚刚"
                        st.success(f"已保存 {len(st.session_state['qa_list'])} 条问答到数据库")
```

- [ ] **步骤 3：把任务 4 的 `elif page == "history":` 占位整段替换为历史作品页**

```python
elif page == "history":
    st.markdown("#### 🗂️ 历史作品")
    kw = st.text_input("按活动名筛选（留空显示全部）")
    _acts = list_activities(conn, kw.strip() if kw.strip() else None)
    if not _acts:
        st.info("暂无作品。先到「FAQ 生成」页生成并保存一个活动吧。")
    for _a in _acts:
        with st.container(border=True):
            st.markdown(
                f"**📁 {escape(_a['name'])}** · {_a['faq_count']} 条 · 更新于 {_a['updated_at'][:10]}"
            )
            hc1, hc2, hc3 = st.columns(3)
            if hc1.button("打开", key=f"open_{_a['id']}"):
                _faqs = list_faqs_by_activity(conn, _a["id"])
                st.session_state["activity_content"] = _a["content"]
                st.session_state["persona_text"] = _a["persona_snapshot"]
                st.session_state["persona_selector"] = "（手动编辑）"
                st.session_state["qa_list"] = [
                    {"question": _f["question"], "answer": _f["answer"]} for _f in _faqs
                ]
                st.session_state["activity_name"] = _a["name"]
                st.session_state["page"] = "faq"
                st.rerun()
            if hc2.button("导出 Excel", key=f"exp_{_a['id']}"):
                _faqs = list_faqs_by_activity(conn, _a["id"])
                with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as _f:
                    _out = _f.name
                export_to_excel(_faqs, _out)
                with open(_out, "rb") as _f:
                    st.download_button(
                        "📥 下载 Excel", _f.read(),
                        file_name=f"{_a['name']}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )
                Path(_out).unlink(missing_ok=True)
            if hc3.button("删除", key=f"del_{_a['id']}"):
                st.session_state["confirm_del_activity"] = _a["id"]
                st.rerun()
    # 删除二次确认
    _cid = st.session_state.get("confirm_del_activity")
    if _cid:
        st.warning("确定删除这个作品？它名下的所有问答会一并删除，且不可恢复。")
        cc1, cc2 = st.columns(2)
        with cc1:
            if st.button("✅ 确认删除", key="confirm_del_activity_yes"):
                delete_activity(conn, _cid)
                st.session_state.pop("confirm_del_activity", None)
                st.rerun()
        with cc2:
            if st.button("取消", key="confirm_del_activity_no"):
                st.session_state.pop("confirm_del_activity", None)
                st.rerun()
```

- [ ] **步骤 4：语法检查**

运行：`python -m py_compile app.py`
预期：无输出（exit 0）。

- [ ] **步骤 5：AppTest 冒烟（历史作品页加载）**

```bash
python - <<'PY'
from streamlit.testing.v1 import AppTest
at = AppTest.from_file("app.py", default_timeout=60).run()
at.radio[0].set_value("history").run()
assert "历史作品" in "".join(m.value for m in at.markdown)
print("SMOKE OK")
PY
```

预期：输出 `SMOKE OK`，无异常。

- [ ] **步骤 6：提交**

```bash
git add app.py
git commit -m "feat: 历史作品页面(打开/导出/删除/筛选) + 保存完整作品"
```

---

### 任务 7：README 更新 + 全量测试收尾

**文件：**
- 修改：`README.md`

- [ ] **步骤 1：更新 README**

在 README 补充二期内容：
- 功能流程行更新为含"历史作品"：`客户内容 → 人设配置 → 生成FAQ初稿 → 校对/重写 → 存库 → 历史作品 → 导出Excel`
- 界面说明：顶部三标签页（FAQ 生成 / 人设库 / 历史作品），点标签切换
- 新增"人设库"一段：可新建/编辑/删除多套人设，生成前从人设库选用；首次启动自动带默认灵犀X2
- 新增"历史作品"一段：保存时连同活动原文和人设一起存，可重新打开继续编辑/重新生成/导出；删除需二次确认
- 新增"配置持久化"一段：LLM 配置保存到 `data/settings.json`，下次启动自动恢复；API Key 不落盘，仍从 `.env` 或手填
- 模块结构表补充一行：`src/settings.py | LLM 配置持久化（settings.json）`

- [ ] **步骤 2：全量测试**

运行：`python -m pytest tests/ -v`
预期：全部 PASS（一期 19 + settings 3 + storage 7 + persona 2 = 31 个）。

- [ ] **步骤 3：提交**

```bash
git add README.md
git commit -m "docs: 更新README(分页签/人设库/历史作品/配置持久化)"
```
