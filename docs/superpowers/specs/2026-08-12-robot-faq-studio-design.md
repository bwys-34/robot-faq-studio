# Robot FAQ Studio 设计文档

- 日期：2026-08-12
- 作者：郑炜航 + Claude
- 状态：已批准（设计确认后编写实现计划）

## 1. 项目概述

**项目名**：robot-faq-studio（机器人活动 FAQ 问答工坊）

**一句话**：把客户发来的活动内容（活动方案/节目单文字），整理成机器人 AI 人设下的 FAQ 问答数据库，支持人工校对、SQLite 存储、一键导出平台固定格式 Excel，导入灵心灵创群控平台。

**背景**：作者在佳联智创实习，负责智元灵犀 X2 人形机器人 / 机械狗商演活动全流程执行。平台数据库以"一问一答（FAQ）"形式存储，机器人在活动现场按 AI 人设回答观众提问。此前靠人工逐条整理问答，本工具用大模型自动生成初稿 + 人工校对，提高效率。

**学习目标**（与功能目标同等重要）：
- 作者编程基础一般，本项目要让作者**看懂代码**
- 通过本项目学习**做项目的完整方法论**：需求→设计→开发→测试→git 提交→迭代
- 学习**调试方法**：print/日志、错误栈解读、断点
- 在 VSCode 中直观看到运行过程

## 2. 目标与成功标准

### 功能目标
1. 输入客户活动内容（文本 / txt / md / docx）→ 输出平台格式 FAQ Excel
2. 大模型自动生成 FAQ 问答初稿，人工可校对（增删改）
3. 问答入库 SQLite，支持再次读取、管理
4. LLM 可配置：云 API（OpenAI 兼容）、本地 Ollama、无 Key 时 Mock 模式
5. 人设固定模板可替换，默认载入灵犀 X2 人设

### 成功标准
- [ ] `streamlit run app.py` 可一键启动
- [ ] 无 API Key 时用 Mock 模式跑通"内容→生成→校对→存库→导出 Excel"全流程
- [ ] 导出的 Excel 与 `FAQ样例.xlsx` 格式一致（Question / Answer 两列）
- [ ] 所有模块通过 pytest 测试
- [ ] git log 呈现清晰的功能提交记录

## 3. 用户流程 / 数据流

```
客户发来内容(活动方案/节目单文本)
        │ ① 粘贴或上传
        ▼
┌─────────────────────────────────────────────────┐
│  Streamlit 网页应用                              │
│  ① 客户内容输入（文本框 / 文件上传）               │
│  ② 人设配置（默认载入 灵犀X2 人设，可改可换）        │
│  ③ 生成 FAQ 初稿（大模型返回 JSON → 解析成表格）    │
│  ④ 人工校对（可编辑表格：改 / 增 / 删）             │
│  ⑤ 保存到 SQLite 数据库                           │
│  ⑥ 一键导出 → 平台格式 Excel（Q/A 两列）            │
└─────────────────────────────────────────────────┘
        │
        ▼
导入灵心灵创群控平台 → 机器人在活动现场按人设回答观众提问
```

## 4. 技术栈

- Python 3.13
- Streamlit（Web 界面）
- openai SDK（OpenAI 兼容接口，可接 DeepSeek/通义/Ollama 等）
- pandas（Excel 读写、表格展示）
- SQLite（内置 sqlite3，零依赖存储）
- pytest（测试）
- python-dotenv（读取 .env 配置）
- git（版本管理）

## 5. 架构与模块

```
robot-faq-studio/
├── app.py                  # Streamlit 主入口（界面编排）
├── src/
│   ├── persona.py          # 人设模板读取与管理
│   ├── llm_client.py       # LLM 客户端（云API / Ollama / Mock）
│   ├── generator.py        # FAQ 生成器：prompt 构建 + 调用 + 解析 JSON
│   ├── storage.py          # SQLite 增删改查
│   └── exporter.py         # 导出平台格式 Excel
├── personas/
│   └── default.md          # 灵犀X2 默认人设模板
├── data/                   # SQLite 数据库文件目录（gitignore）
│   └── faq.db
├── tests/
│   ├── test_generator.py
│   ├── test_storage.py
│   └── test_exporter.py
├── prompts/
│   └── faq_generation.py   # 提示词模板常量
├── .env.example            # 配置示例（含 API Key 占位）
├── requirements.txt
├── .gitignore
└── README.md
```

**模块职责**（单一职责，边界清晰）：

| 模块 | 做什么 | 不做什么 |
|---|---|---|
| `persona.py` | 读人设文件/校验人设文本 | 不生成内容 |
| `llm_client.py` | 统一对话接口，三模式切换 | 不涉及 prompt 业务 |
| `generator.py` | 拼 prompt → 调 LLM → 解析 JSON 成问答列表 | 不存库不导出 |
| `storage.py` | SQLite 表 CRUD | 不生成问答 |
| `exporter.py` | 写 Excel（Q/A 两列） | 不管理数据 |

## 6. 数据结构（SQLite）

表 `faqs`：

| 字段 | 类型 | 说明 |
|---|---|---|
| id | INTEGER PK | 自增主键 |
| question | TEXT NOT NULL | 问题 |
| answer | TEXT NOT NULL | 答案 |
| activity_name | TEXT | 所属活动名 |
| created_at | TEXT | 创建时间 |
| updated_at | TEXT | 更新时间 |

唯一约束：`(activity_name, question)` 去重——同活动同问题重复生成时更新而非插入。

## 7. 人设与提示词设计

### 人设文件格式
- 存于 `personas/*.md`，纯 Markdown 文本
- 默认 `personas/default.md` = 灵犀X2 完整人设（名称/身份/基础信息/角色性格/能力表现/个人喜好/应用场景/其他特性/公司产品背景）
- 界面允许：选已有人设文件 或 粘贴自定义人设文本

### 提示词模板（prompts/faq_generation.py）

**System**：
```
你是人形机器人 {robot_name}，以下是你的人设：
{persona_text}

你的回答必须严格符合人设的性格、语气和知识范围，
只回答与机器人身份和当前活动相关的问题。
```

**User**：
```
这是本次活动的客户资料：
{activity_content}

请根据人设和活动资料，生成观众在活动现场最可能问的
FAQ 问答列表。要求：
1. 覆盖四类：活动信息 / 机器人自身 / 人设相关 / 现场互动
2. 答案口语化、简短（50字内），符合人设性格
3. 严格输出 JSON 数组，格式：[{"question": "...", "answer": "..."}]
```

### 解析策略
- 用正则提取 ```json ... ``` 或纯 JSON 数组
- `json.loads` 解析，失败时捕获异常并返回错误提示（调试学习点）

## 8. LLM 客户端设计（llm_client.py）

统一接口 `generate(system_prompt, user_prompt) -> str`。

| 模式 | 实现 | 适用 |
|---|---|---|
| `openai-compat` | openai SDK，`base_url`/`api_key`/`model` 可配 | DeepSeek / 通义 / 智谱 / OpenAI / 其他 |
| `ollama` | 同上，`base_url=http://localhost:11434/v1` | 本地免费 |
| `mock` | 内置规则模板返回示例问答 | 无 Key 演示 / 测试 |

- 工厂函数 `create_client(config)` 按配置返回对应实例
- 配置读取：`.env`（python-dotenv），提供 `.env.example`
- 所有调用统一超时与错误包装，把原始异常信息返回给界面（调试学习点）

## 9. 界面设计（Streamlit）

单页四步，从左到右：

1. **侧边栏**：LLM Provider 选择、API Key、model、Base URL、连接测试按钮
2. **① 客户内容**：文本输入框（可粘贴）+ 文件上传（txt/md/docx，用 python-docx 或文本提取）
3. **② 人设配置**：默认载入 personas/default.md，文本域可编辑；提供"恢复默认"按钮
4. **③ 生成与校对**：
   - "生成 FAQ 初稿"按钮 → 调用 generator → 展示可编辑表格（st.data_editor）
   - 手动"添加一行"；选中删除
5. **④ 保存与导出**：
   - 活动名称输入框
   - "保存到数据库" → storage 写入（同活动同问题去重更新）
   - "导出 Excel" → 生成 xlsx 下载（Question/Answer 两列）
   - "查看数据库已有问答" → 列表展示

**运行方式**：`streamlit run app.py`

## 10. 测试设计

用 pytest，每个模块独立测试，Mock 不依赖网络/Key：

| 测试 | 覆盖 |
|---|---|
| `test_generator.py` | mock 返回的 JSON 被正确解析成 list；非法 JSON 报错不崩溃 |
| `test_storage.py` | 增/查/改/删；同活动同问题去重更新；in-memory 数据库 |
| `test_exporter.py` | 导出后 pandas 读回，列名=Question/Answer，行数正确 |

**学习点**：测试是"可重复验证代码行为"的方法，跑 `pytest` 看绿色通过。

## 11. Git 工作流

按功能分步提交，每个提交信息说明这次做了什么：

```
第 0 步  git init + .gitignore + README        → init: 项目骨架
第 1 步  personas/default.md                   → feat: 灵犀X2 默认人设
第 2 步  src/persona.py                        → feat: 人设模块
第 3 步  src/llm_client.py                     → feat: LLM 客户端(云/Ollama/Mock)
第 4 步  src/generator.py + prompts            → feat: FAQ 生成器
第 5 步  src/storage.py                        → feat: SQLite 存储
第 6 步  src/exporter.py                       → feat: Excel 导出
第 7 步  tests/*                               → test: 各模块测试
第 8 步  app.py                                → feat: Streamlit 界面
第 9 步  收尾（README 完善、requirements）       → docs: 完善说明
```

**语义化提交信息规范**：`feat:` 新功能 / `fix:` 修 bug / `test:` 测试 / `docs:` 文档 / `init:` 初始化

## 12. 调试学习（本项目教学重点）

边开发边教，遇到问题演示标准调试流程：

1. **读错误信息**：Python 错误栈从下往上读——先看最后一行"哪错了"，再看"在哪一行"
2. **print 大法**：关键步骤打印变量，看数据长什么样
3. **Streamlit 日志**：终端里的红字就是运行时错误，浏览器 st.error 显示业务错误
4. **拆开测**：先用 Mock 模式跑通，再切云 API，隔离"代码问题"和"网络/Key 问题"
5. **git 回退**：改坏了用 `git diff` / `git checkout -- 文件` 找回

## 13. 代码规范（教学要求）

- 每个文件顶部用注释说明"这个文件是干什么的"
- 每个函数用中文注释说明：做什么、参数、返回值
- 关键逻辑步骤内联中文注释，解释"这一步为什么这么做"
- 变量/函数用清晰的英文命名，配合中文注释
- 报错统一 `st.error`（界面）和日志（终端）双重呈现，便于调试学习

## 14. 范围外（YAGNI，本期不做）

- ❌ RAG 历史知识库增强（二期候选）
- ❌ 多用户 / 登录权限
- ❌ 数据库迁移框架
- ❌ 前端框架（非 Streamlit）
- ❌ 云部署 / Docker
