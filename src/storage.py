"""SQLite 存储模块：FAQ 问答的增删改查

数据库文件默认在 data/faq.db。
表结构：
  faqs(id, question, answer, activity_name, created_at, updated_at)
唯一索引 (activity_name, question)：同活动同问题只保留一条，重复时更新。
"""
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "faq.db"


def get_connection(db_path: str = str(DB_PATH)):
    """建立数据库连接，并确保表和唯一索引存在

    参数 db_path 传 ":memory:" 时用内存库（测试用，不写文件）。
    """
    # 传真正路径时才创建父目录；":memory:" 跳过
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS faqs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            activity_name TEXT NOT NULL DEFAULT '',
            created_at TEXT,
            updated_at TEXT
        )
    """)
    # 唯一索引：同一活动里同一问题只允许出现一次
    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_activity_question
        ON faqs(activity_name, question)
    """)
    return conn


def insert_faqs(conn, qa_list: list[dict], activity_name: str) -> int:
    """批量写入问答列表，返回写入条数

    去重规则：同活动同问题已存在 → 更新答案；否则插入新行。
    """
    now = datetime.now().isoformat(timespec="seconds")
    count = 0
    for qa in qa_list:
        # 先查：该活动下是否已有这个问题
        row = conn.execute(
            "SELECT id FROM faqs WHERE activity_name=? AND question=?",
            (activity_name, qa["question"]),
        ).fetchone()
        if row:
            # 已存在 → 更新答案和时间
            conn.execute(
                "UPDATE faqs SET answer=?, updated_at=? WHERE id=?",
                (qa["answer"], now, row[0]),
            )
        else:
            # 不存在 → 插入新行
            conn.execute(
                "INSERT INTO faqs (question, answer, activity_name, created_at, updated_at) VALUES (?,?,?,?,?)",
                (qa["question"], qa["answer"], activity_name, now, now),
            )
        count += 1
    conn.commit()
    return count


def list_faqs(conn, activity_name: str | None = None) -> list[dict]:
    """查询所有问答；传入 activity_name 时只查该活动，返回字典列表"""
    if activity_name:
        rows = conn.execute(
            "SELECT id, question, answer, activity_name, created_at, updated_at FROM faqs WHERE activity_name=? ORDER BY id",
            (activity_name,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, question, answer, activity_name, created_at, updated_at FROM faqs ORDER BY id"
        ).fetchall()
    cols = ["id", "question", "answer", "activity_name", "created_at", "updated_at"]
    return [dict(zip(cols, row)) for row in rows]


def delete_faq(conn, faq_id: int) -> int:
    """按 id 删除一条问答，返回受影响的行数（0 或 1）"""
    cur = conn.execute("DELETE FROM faqs WHERE id=?", (faq_id,))
    conn.commit()
    return cur.rowcount
