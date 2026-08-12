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
python -m streamlit run app.py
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
