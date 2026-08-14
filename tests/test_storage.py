"""测试 SQLite 存储模块（用 :memory: 内存库，不落盘）"""
from src.storage import (
    get_connection, insert_faqs, list_faqs, delete_faq,
    save_activity, list_activities, list_faqs_by_activity, delete_activity,
    insert_persona, list_personas, update_persona, delete_persona,
)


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
