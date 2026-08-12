"""测试 SQLite 存储模块（用 :memory: 内存库，不落盘）"""
from src.storage import get_connection, insert_faqs, list_faqs, delete_faq


def test_insert_and_list():
    """插入一条问答后，能按活动名查出来"""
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
    """不同活动之间互不影响"""
    conn = get_connection(":memory:")
    insert_faqs(conn, [{"question": "Q1", "answer": "A1"}], "活动一")
    insert_faqs(conn, [{"question": "Q1", "answer": "B1"}], "活动二")
    assert len(list_faqs(conn, "活动一")) == 1
    assert len(list_faqs(conn, "活动二")) == 1


def test_delete():
    """按 id 删除一条问答"""
    conn = get_connection(":memory:")
    insert_faqs(conn, [{"question": "Q1", "answer": "A1"}], "测试活动")
    rows = list_faqs(conn, "测试活动")
    delete_faq(conn, rows[0]["id"])
    assert list_faqs(conn, "测试活动") == []
