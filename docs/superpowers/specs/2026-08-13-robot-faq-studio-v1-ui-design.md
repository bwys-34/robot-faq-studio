# 机器人活动 FAQ 问答工坊 · 一期（UI 升级 + 按意见重写）设计

## 1. 背景与目标

现有应用是一个"四步平铺"的 Streamlit 页面，功能完整但**视觉单调、专业感弱**。
本次一期把界面升级为工具型产品的骨架布局，并加入核心交互功能「按意见重写某条问答」，
让它成为求职展示里"有完整产品感"的作品。

用户（郑炜航）编程基础一般，要求：代码加中文备注、能看懂、能学到做项目方法论、逐步 git 提交。

## 2. 一期范围（做什么 / 不做什么）

**本期做：**
1. UI 布局升级：顶部导航 + 左侧配置栏（基础/高级折叠）+ 中央分步卡片 + 右侧预览栏 + 底部状态栏
2. 配色：深色科技蓝主题（用户已选方案 A）
3. 功能：按意见重写某条问答（含预设意见标签、连问题一起改开关）
4. 支撑改动：LLM 客户端支持温度/最大token 参数；Provider 多选项（DeepSeek/豆包/通义/智谱/Mock）
5. 生成设置：条数（5/10/15/20）+ 问答风格（正式/活泼/科普）

**本期不做（留二期三期）：**
- 人设库管理（多套人设增删改/默认）
- 场景化模板中心（展厅迎宾/科创科普/舞台表演等）
- 历史作品管理（回溯/复用/删除/重命名）
- 多格式导出（Excel/Word/JSON）
- 顶部导航的 4 个功能标签本期为占位（点击提示"二期开放"）
- 深浅色模式切换（本期固定深色，按钮留占位）

## 3. 技术约束（为什么这样实现）

Streamlit 是"从上往下流式"布局引擎，**原生不支持**固定顶部导航、固定右栏、下拉多级菜单等桌面应用布局。
可落地的实现手段：

| 想要的效果 | Streamlit 实现手段 |
|---|---|
| 顶部导航不随滚动消失 | CSS `position: sticky` 注入 `st.markdown`，放在主区顶部 |
| 左侧配置栏 | `st.sidebar` 原生支持，`st.expander` 做"高级参数"折叠 |
| 中央分步卡片 | `st.container` + CSS 边框/圆角/左边框高亮 |
| 右侧预览栏 | 主区 `st.columns([6, 2])` 分左右，宽屏显示，窄屏自动塌到下方 |
| 底部状态栏 | 页面底部 `st.markdown`/`st.columns` 一行 |
| 配色 | `.streamlit/config.toml` 深色主题 + 少量 CSS 覆盖 |
| 进度条 | 自定义 HTML（✓ 已完成 / 高亮当前步骤） |

**一期不追求** position:fixed 的绝对固定（会与 sidebar 滚动容器冲突），用 sticky 达到同等视觉效果。

## 4. UI 结构设计

### 4.1 配色（深色科技蓝）

`.streamlit/config.toml`：

```toml
[theme]
base = "dark"
primaryColor = "#38bdf8"
backgroundColor = "#0f172a"        # 深蓝夜空
secondaryBackgroundColor = "#111c33"
textColor = "#e2e8f0"
```

按钮/高亮用蓝紫渐变：`linear-gradient(90deg, #0ea5e9, #6366f1)`。

### 4.2 顶部导航条（主区顶部，sticky）

从左到右：
- **Logo + 名称**：「🤖 机器人活动 FAQ 问答工坊」+ 版本徽章 `v1.1`
- **4 个功能标签**：FAQ 生成（当前）/ 人设库 / 模板中心 / 历史作品 —— 后三个点击提示"二期开放"
- **右侧**：导出按钮（真实功能，复用现有导出逻辑）、深浅色切换（占位灰显）、头像徽章「郑」

实现：`st.markdown` 注入 sticky header CSS，内容用 `st.columns` 摆放。

### 4.3 左侧配置栏（st.sidebar）

**基础配置（默认展开）**
- `Provider` 下拉：`deepseek / mock / 豆包 / 通义 / 智谱`（映射表见 §5）
- `模型选择` 下拉：随 Provider 变化，给出该家默认模型
- `API Key` 输入：`type="password"`，加"显示密钥"复选框切换明文
- `测试连接` 按钮 + 状态指示灯：绿=成功 / 红=失败 / 灰=未检测（`st.session_state["conn_status"]`）

**高级参数（st.expander 默认折叠）**
- 温度 `st.slider(0.0, 2.0, 1.0)`（默认值按 Provider 映射）
- 最大输出 Token `st.slider/number_input`
- 自定义系统提示词 `st.text_area`（可追加到 SYSTEM_TEMPLATE）
- 底部：`保存配置` / `重置默认` 两个按钮

### 4.4 中央工作区（分步卡片）

- **顶部进度条**：自定义 HTML 一行四步
  `✓ ①客户内容 → ✓ ②机器人人设 → ③生成FAQ(高亮) → ④优化导出`
  已完成步骤打 ✓，当前步骤高亮，未到步骤置灰。
- **分步卡片**（`st.container` + CSS，每张卡片左侧色条，当前步骤高亮放大）：
  - 卡片① 客户内容：`text_area` + 文件上传（txt/md/docx）+ 字数统计
  - 卡片② 机器人人设：`text_area`（默认灵犀X2）+「恢复默认人设」
  - 卡片③ 生成 FAQ 初稿：生成设置（条数/风格）+「🚀 生成」+ 可编辑表格（`st.data_editor`）
  - 卡片④ 优化导出：按意见重写面板 + 保存数据库 + 导出 Excel
- 当前步骤用 `st.session_state["current_step"]` 记录，用于高亮与折叠。

### 4.5 右侧预览栏（一期一个 Tab）

主区 `st.columns([6, 2])`，右栏 `st.tabs(["效果预览"])`（一期只做一个 tab）：
- 下拉选一条问答 → 以"观众提问 / 机器人回答"两个气泡展示，模拟现场口吻
- 内容随表格编辑实时更新（读 `st.session_state["qa_list"]`）

### 4.6 底部状态栏

一行 `st.columns`：
- 左：当前模型连接状态（`● 已连接 DeepSeek` / `● 未连接`）
- 中：当前 FAQ 条数、总字数统计
- 右：最近一次保存时间（`st.session_state["last_save_time"]`）

## 5. 支撑改动

### 5.1 Provider 映射表（src/llm_client.py 新增）

```python
PROVIDER_PRESETS = {
    "deepseek": {
        "base_url": "https://api.deepseek.com/v1",
        "models": ["deepseek-chat", "deepseek-reasoner"],
        "default_model": "deepseek-chat",
        "default_temperature": 1.3,
    },
    "mock": {"base_url": "", "models": ["mock"], "default_model": "mock", "default_temperature": 0.7},
    "豆包": {"base_url": "https://ark.cn-beijing.volces.com/api/v3", "models": ["doubao-seed-1-6-250615"], "default_model": "doubao-seed-1-6-250615", "default_temperature": 0.7},
    "通义": {"base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "models": ["qwen-plus"], "default_model": "qwen-plus", "default_temperature": 0.7},
    "智谱": {"base_url": "https://open.bigmodel.cn/api/paas/v4", "models": ["glm-4-plus"], "default_model": "glm-4-plus", "default_temperature": 0.7},
}
```

`create_client(config)` 用 provider 取默认值，config 里的值优先。

### 5.2 LLM 客户端支持温度/最大token

`LLMClient.generate(self, system, user, **kwargs)` 接口签名不变，`OpenAICompatClient.generate`
把 `kwargs` 里的 `temperature`、`max_tokens` 透传给 `chat.completions.create`。
`MockClient.generate` 忽略 kwargs。

### 5.3 生成设置进入提示词

`USER_TEMPLATE` 增加两个占位 `{style}`（正式/活泼/科普）与 `{count}`（条数），
`generate_faq` 签名扩展为 `generate_faq(llm_client, persona_text, activity_content, style="活泼", count=15, robot_name="灵犀X2")`。

### 5.4 按意见重写（核心新功能）

**新模板** `REGENERATE_TEMPLATE`（prompts/faq_generation.py）：

- System：仍放人设全文 → 保证重写后口吻一致
- User：原问题、原答案、用户意见；`rewrite_question=False` 时明确"问题保持不变，只重写答案"
- 输出仍是 JSON 数组 → **复用现有 `parse_qa_json()`**，取第一条

**新函数**（src/generator.py）：

```python
def rewrite_qa(llm_client, persona_text, question, answer,
               feedback, rewrite_question=False, robot_name="灵犀X2") -> dict:
    """按用户意见重写一条问答，返回新的 {"question": ..., "answer": ...}"""
```

**界面面板（卡片④内）**：
- 下拉：选择要改哪条（显示 `序号. 问题前15字`）
- 意见输入框（`st.text_input`，key 绑定 session_state 以便预设标签写入）
- 4 个预设标签按钮：更口语化 / 更正式 / 缩短字数 / 增加互动感 —— 点击把对应文案填入意见框
- 复选框：`连问题一起改`（默认不勾）
- 按钮「🔁 重新生成」：调 `rewrite_qa`，成功后把返回替换回 `qa_list` 对应行，`st.rerun()` 刷新表格
- 错误与空输入处理：空意见 → 警告；LLM 异常 → st.error

## 6. 数据流

```
用户(意见+选择条目) ─→ rewrite_qa()
                       ├→ SYSTEM = 人设全文
                       ├→ USER = 原问题+原答案+意见(+是否改问题)
                       ├→ LLM 返回 JSON 数组
                       └→ parse_qa_json() → 取第1条
替换回 st.session_state["qa_list"][index] → 表格自动刷新
```

## 7. 测试策略（不联网、不用 Key，与现有风格一致）

- `tests/test_generator.py` 新增 `rewrite_qa` 测试（用假的 LLM 客户端模拟返回）：
  1. 返回正确解析的新问答
  2. 意见内容确实传给模型（检查 fake client 收到的 user 提示词）
  3. `rewrite_question=False` 时提示词含"问题保持不变"
  4. `rewrite_question=True` 时提示词允许改问题
- 生成设置：验证 `build_prompts` 拼出的 user 提示词包含风格与条数
- 既有 11 个测试保持全绿：`python -m pytest tests/ -v`

## 8. 提交计划（预计 6 次提交）

| # | 内容 | 验证 |
|---|---|---|
| 1 | `.streamlit/config.toml` 深色主题 + `.gitignore` 加 `.superpowers/` | `streamlit run` 主题生效 |
| 2 | `llm_client`：Provider 映射表 + 温度/最大token 透传 | 单测/手工测试连接 |
| 3 | 生成设置（条数/风格）+ `rewrite_qa`（TDD） | `pytest tests/test_generator.py` 全绿 |
| 4 | `app.py` UI 重构：导航/侧栏分层/分步卡片/右预览/底部状态栏 | mock 模式走通全流程 |
| 5 | `app.py` 按意见重写面板 | mock 模式重写一条 |
| 6 | README 更新 + 全量测试 + 收尾 | `pytest` 全绿，VSCode 演示 |

## 9. 二期/三期规划（不在本期）

- **二期**：人设库管理、模板中心、历史作品管理、多格式导出
- **三期**：右侧预览扩展为 导出预览/参考资料 两个 Tab、深浅色切换、批量重写

## 10. 目录/文件变动清单

| 文件 | 动作 | 说明 |
|---|---|---|
| `.streamlit/config.toml` | 新增 | 深色主题 |
| `.gitignore` | 修改 | 追加 `.superpowers/` |
| `src/llm_client.py` | 修改 | Provider 映射表 + generate 支持温度/token |
| `prompts/faq_generation.py` | 修改 | USER_TEMPLATE 加风格/条数；新增 REGENERATE_TEMPLATE |
| `src/generator.py` | 修改 | generate_faq 加参数；新增 rewrite_qa |
| `app.py` | 修改 | UI 重构 + 按意见重写面板 |
| `tests/test_generator.py` | 修改 | 新增 rewrite_qa / 生成设置测试 |
| `README.md` | 修改 | 界面说明更新 |
