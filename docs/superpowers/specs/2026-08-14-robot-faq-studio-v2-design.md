# robot-faq-studio 二期设计：历史作品管理 + 人设库 + 配置持久化

> 日期：2026-08-14
> 状态：已与用户逐章确认（数据模型 / 界面交互 / 测试安全）

## 1. 背景与目标

一期把界面升级为深色工具型布局并加入"按意见重写"。二期把产品从"单机演示工具"推向"可落地产品"，补齐三个基础能力：

1. **历史作品管理**——以"活动"为单位完整保存作品（活动原文 + 人设 + 问答），可重新打开继续编辑/生成/导出。
2. **人设库**——保存多套机器人人设（名字 + 内容），生成时选用，支持增删改。
3. **配置持久化**——LLM 配置保存到本地文件，下次启动自动恢复，不再只活在当前会话。

**已确认的范围决策：**
- 历史作品 = **完整作品还原**（引入 activities 表）
- 人设条目 = **名字 + 内容** 两字段
- 配置持久化 = **本地 JSON 文件**（`data/settings.json`）
- 界面结构 = **方案 A：顶部分页签多页面**（FAQ生成 / 人设库 / 历史作品）

## 2. 数据模型

数据库 `data/faq.db`（SQLite）新增两张表、faqs 表加一列：

```
faqs 表（现有，加 activity_id 列）
  id, question, answer, activity_name, activity_id(新,可空), created_at, updated_at
  保留唯一索引 (activity_name, question)：同活动同问题去重更新

activities 表（新增）——一个活动 = 一个作品
  id            INTEGER PK AUTOINCREMENT
  name          TEXT NOT NULL UNIQUE  -- 活动名，唯一（同名视为同一作品，保存时 upsert）
  content       TEXT NOT NULL      -- 活动原文（第①步粘贴/上传的内容）
  persona_name  TEXT NOT NULL      -- 保存时用的人设名
  persona_snapshot TEXT NOT NULL   -- 人设全文快照（非引用 id）
  created_at / updated_at          -- ISO 时间文本
  -- 唯一索引 idx_activities_name ON activities(name)

personas 表（新增）——人设库
  id            INTEGER PK AUTOINCREMENT
  name          TEXT NOT NULL UNIQUE  -- 名字，唯一
  content       TEXT NOT NULL         -- 人设内容
  created_at / updated_at
```

配置文件 `data/settings.json`（新增，本地 JSON）：

```json
{
  "provider": "deepseek",
  "model": "deepseek-chat",
  "base_url": "https://api.deepseek.com/v1",
  "temperature": 1.3,
  "max_tokens": 2048,
  "extra_system": ""
}
```

### 关键设计决策

- **人设存"快照"而非引用**：`activities.persona_snapshot` 保存当时人设的全文，不关联 `personas.id`。之后修改/删除人设库条目不影响历史作品，保证"作品还原"的确定性。
- **API Key 不进 settings.json**：`settings.json` 只持久化 provider/model/base_url/temperature/max_tokens/extra_system；API Key 继续从 `.env`（`FAQ_API_KEY`）或侧边栏手填读取。因此 `settings.json` 可放心提交 git，不含敏感信息。追加 `data/settings.json` 到 `.gitignore`（防止本地配置漂进仓库）。
- **旧数据兼容**：`faqs` 加 `activity_id` 列（`ALTER TABLE ... ADD COLUMN`，可空）。`get_connection` 每次启动都会执行建表/加列，必须**幂等**：加列前先检查列是否已存在（`PRAGMA table_info`），已存在则跳过。旧行 `activity_id = NULL`、`activity_name` 保留；新保存的作品写入时回填 `activity_id`。历史作品页只显示 `activities` 里的作品，旧数据仍在库中不丢。
- **首次启动 seed 默认人设**：`personas` 表为空时，把 `personas/default.md` 的灵犀X2 读入作为默认人设。

## 3. 界面结构（方案 A：顶部分页签）

- 全局状态 `st.session_state["page"] ∈ {"faq", "personas", "history"}`，默认 `"faq"`。
- 顶部导航 `FAQ生成 / 人设库 / 历史作品` 变为可点击标签，点击设置 `page` 并 `st.rerun()`，高亮当前页。
- 左侧 `st.sidebar` LLM 配置与底部状态栏**三个页面共用**，不随页面切换。
- 右侧预览栏只在 FAQ生成 页显示。

### FAQ生成页（现有工作区，改动最小）

- 卡片②人设上方新增「从人设库选用」下拉：列出 `personas` 全部人设，选中后自动填入人设文本区。
- 其余四步卡片逻辑不变（含按意见重写、保存导出）。

### 人设库页

- 顶部「+ 新建人设」：弹出输入（名字 + 内容），保存前校验名字不重复。
- 人设列表：每行显示名字 + 内容摘要 + 四个操作：
  - **设为当前**：写入 `session_state` 选中人设并填入人设文本，跳回 FAQ生成 页
  - **编辑**：填入表单，改名字/内容后保存
  - **删除**：弹确认后删除；历史作品快照不受影响
- 空态：暂无其他人设，保留默认灵犀X2。

### 历史作品页

- 作品列表：每个作品一行，显示活动名 + 问答条数 + 更新时间 + 三个操作：
  - **打开**：加载作品回工作区——①填 `content`、②填 `persona_snapshot`、③载入该活动全部问答到 `qa_list`、④填 `name` → 跳回 FAQ生成 页，可直接继续编辑/重新生成/导出
  - **导出 Excel**：直接导出该作品的问答
  - **删除**：弹确认后删除作品（`activities` 行）并级联删除其名下 `faqs`
- 顶部按活动名筛选。
- 空态：暂无作品。

## 4. 核心交互与数据流

| 触发 | 动作 |
|---|---|
| 保存作品（卡片④） | 按活动名 upsert `activities`（存在则更新时间+覆盖快照，不存在则新建）；`faqs` 沿用现有 `(activity_name, question)` 唯一索引去重更新，同时回填 `activity_id` 与活动名（两者一致） |
| 设为当前人设 | 写 `session_state` → 填人设文本区 → `page="faq"` + `st.rerun()` |
| 打开作品 | 读 `activities` 行 + 该活动 `faqs` → 回填①content ②persona_snapshot ③qa_list ④name → `page="faq"` + `st.rerun()` |
| 删除作品 | 确认后：删 `faqs WHERE activity_id=?`，再删 `activities WHERE id=?` |
| 恢复配置 | 应用启动读 `settings.json` → 有则恢复到各控件（沿用 cfg_* key 机制） |

## 5. 测试（TDD，全程不联网）

- `tests/test_storage.py` 增补：
  - `insert_activity` / `list_activities` / `get_activity` / `update_activity` / `delete_activity`（含级联删 faqs）
  - `list_faqs_by_activity`（按 activity_id 查）
  - 活动重名 → 更新现有作品
  - 保存作品时 faqs 回填 activity_id
  - `personas` CRUD + 名字唯一冲突处理
- `tests/test_settings.py` 新增：
  - 写入 settings.json → 读回一致
  - 文件损坏/JSON 错误 → 回退默认值，不抛异常
- `tests/test_persona.py` 新增：首次启动 seed 默认人设；非空不重复 seed
- `app.py`：`py_compile` + AppTest 冒烟（三页面切换、"打开作品"回填后各卡片值正确）
- 收尾：全量 `python -m pytest tests/ -v` 全绿

## 6. 安全与错误处理

- API Key 永不写入 `settings.json`；`.gitignore` 追加 `data/settings.json`。
- 渲染人设/问答内容沿用 `html.escape`（一期 XSS 防护延续到新页面）。
- 删除作品/人设必须二次确认。
- `settings.json` 损坏 → 回退默认值并提示，不让应用崩溃。
- 人设名重复 → 提示"该人设已存在"。

## 7. 涉及文件

| 文件 | 动作 |
|---|---|
| `src/storage.py` | 改：activities / personas CRUD、faqs 加 activity_id、级联删除 |
| `src/persona.py` | 改：seed 默认人设进库 |
| `src/settings.py` | 新：`load_settings()` / `save_settings()` |
| `app.py` | 改：分页签结构 + 人设库页 + 历史作品页 + 卡片②选用人设 |
| `tests/test_storage.py` | 改：增补 activities/personas 测试 |
| `tests/test_settings.py` | 新 |
| `tests/test_persona.py` | 新 |
| `.gitignore` | 改：追加 `data/settings.json` |
| `README.md` | 改：二期功能说明 |
