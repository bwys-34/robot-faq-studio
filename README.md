# Robot FAQ Studio 机器人活动 FAQ 问答工坊

面向机器人商演场景的 FAQ 生产工具：粘贴客户活动内容 → 选用机器人人设 → 大模型批量生成问答初稿（对接 DeepSeek / 豆包 / 通义 / 智谱，Mock 模式离线可跑通全流程）→ 人工校对 / 按意见重写 → 存库 → 一键导出平台固定格式 Excel。

亮点：内置人设库可多套增删改、历史作品完整还原（活动原文 + 人设快照 + 问答一键回填续编）、LLM 配置持久化且 API Key 不落盘；Streamlit 实现，遵循 TDD（33 个单元测试全绿）与语义化 Git 提交。

## 功能流程

```
客户内容 → 人设配置 → 生成FAQ初稿 → 校对/重写 → 存库 → 历史作品 → 导出Excel
```

## 界面

- 深色工具型布局：顶部导航 / 左侧配置 / 中央分步卡片 / 右侧效果预览 / 底部状态栏
- 顶部三个标签页：**FAQ 生成 / 人设库 / 历史作品**，点标签即可切换
- 按意见重写某一条：在"保存与导出"卡片里选择一条问答，点预设意见标签或输入自己的意见，点"按意见重新生成"即可只重写该条（默认只改答案，勾选"连问题一起改"可连问题一起改）

## 人设库

可新建 / 编辑 / 删除多套机器人人设；生成 FAQ 前从人设库选用一套，也支持直接手动编辑。
首次启动自动带上默认人设「灵犀X2」，无需手工配置即可跑通全流程。

## 历史作品

保存 FAQ 时连同活动原文、所选人设和问答一起存为一件作品（同名活动覆盖更新）。
可随时打开作品继续编辑 / 重新生成 / 导出 Excel；删除需二次确认，并级联删除其名下问答。

## 配置持久化

LLM 配置（Provider、模型、Base URL、温度、最大 Token、自定义系统提示词）可保存到 `data/settings.json`，
下次启动自动恢复；API Key 永不落盘，仍从 `.env` 读取或侧边栏手动填写。

## 快速开始

```bash
# 1. 安装依赖
python -m pip install -r requirements.txt

# 2. 启动应用
python -m streamlit run app.py
```

浏览器打开 http://localhost:8501。

## LLM 配置

左侧栏选择 Provider（DeepSeek / 豆包 / 通义 / 智谱 / Mock），支持模型选择、API Key（可显示/隐藏）、Base URL。

| Provider | 说明 |
|---|---|
| deepseek | DeepSeek 官方 API（需 Key） |
| 豆包 | 火山引擎豆包（需 Key） |
| 通义 | 阿里云百炼（需 Key） |
| 智谱 | 智谱 GLM（需 Key） |
| mock | 离线演示，无需 Key，可跑通全流程 |

高级参数（温度 / 最大 Token / 自定义系统提示词）在左侧栏"高级参数"折叠区，可保存配置。

## 模块结构

| 文件 | 职责 |
|---|---|
| app.py | Streamlit 界面（FAQ生成 / 人设库 / 历史作品 三页签） |
| src/persona.py | 人设文件读取 + 首次启动 seed 默认人设 |
| src/settings.py | LLM 配置持久化（settings.json） |
| src/llm_client.py | LLM 客户端（多 Provider/Mock） |
| src/generator.py | 提示词构建 + 回答解析 |
| src/storage.py | SQLite 增删改查（问答 / 人设库 / 历史作品） |
| src/exporter.py | 导出平台格式 Excel |
| personas/default.md | 灵犀X2 默认人设 |

## 测试

```bash
python -m pytest tests/ -v
```

## 项目产出

- 数据库文件：`data/faq.db`
- 导出的 Excel：两列 `Question` / `Answer`，可直接导入平台
