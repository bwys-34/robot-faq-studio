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


def test_load_falls_back_on_non_utf8_file(tmp_path):
    """文件含非 UTF-8 字节（手改出错）时回退默认值，不抛异常"""
    p = tmp_path / "settings.json"
    p.write_bytes(b"\xff\xfe\x00 invalid")
    assert load_settings(str(p)) == DEFAULT_SETTINGS
