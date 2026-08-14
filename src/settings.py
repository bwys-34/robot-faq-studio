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
    # ValueError 同时覆盖 json.JSONDecodeError（非法 JSON）和 UnicodeDecodeError（非 UTF-8 字节）
    except (OSError, ValueError):
        pass  # 文件损坏：回退默认
    return settings


def save_settings(settings: dict, path: str = str(SETTINGS_PATH)) -> None:
    """把配置写入文件（自动创建父目录）"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
