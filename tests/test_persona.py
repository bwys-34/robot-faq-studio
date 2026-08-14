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
