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
    """建立数据库连接，并确保所有表和索引存在（幂等）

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
    # 二期：历史作品表（一个活动 = 一个作品，活动名唯一）
    conn.execute("""
        CREATE TABLE IF NOT EXISTS activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            content TEXT NOT NULL,
            persona_name TEXT NOT NULL,
            persona_snapshot TEXT NOT NULL,
            created_at TEXT,
            updated_at TEXT
        )
    """)
    # 二期：人设库表（名字唯一）
    conn.execute("""
        CREATE TABLE IF NOT EXISTS personas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            content TEXT NOT NULL,
            created_at TEXT,
            updated_at TEXT
        )
    """)
    # 二期：faqs 幂等加 activity_id 列（旧数据为 NULL，加列前检查避免重复执行）
    cols = [r[1] for r in conn.execute("PRAGMA table_info(faqs)")]
    if "activity_id" not in cols:
        conn.execute("ALTER TABLE faqs ADD COLUMN activity_id INTEGER")
    return conn


def insert_faqs(conn, qa_list: list[dict], activity_name: str, activity_id: int | None = None) -> int:
    """批量写入问答列表，返回写入条数

    去重规则：同活动同问题已存在 → 更新答案；否则插入新行。
    activity_id 传入时回填到 faqs 行，用于关联历史作品。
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
            # 已存在 → 更新答案、时间；传入 activity_id 时一并回填（兼容一期旧数据）
            if activity_id is not None:
                conn.execute(
                    "UPDATE faqs SET answer=?, activity_id=?, updated_at=? WHERE id=?",
                    (qa["answer"], activity_id, now, row[0]),
                )
            else:
                conn.execute(
                    "UPDATE faqs SET answer=?, updated_at=? WHERE id=?",
                    (qa["answer"], now, row[0]),
                )
        else:
            # 不存在 → 插入新行（含 activity_id）
            conn.execute(
                "INSERT INTO faqs (question, answer, activity_name, activity_id, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                (qa["question"], qa["answer"], activity_name, activity_id, now, now),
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


# ==================== 二期：历史作品（activities） ====================


def save_activity(conn, name: str, content: str, persona_name: str,
                  persona_snapshot: str, qa_list: list[dict]) -> int:
    """保存一个完整作品：upsert activities 行 + 写 faqs（回填 activity_id）

    name 已存在 → 更新该作品的 content/人设快照/时间；否则新建。
    faqs 沿用 (activity_name, question) 去重更新，activity_name 与 activities.name 一致。
    返回 activities.id。
    """
    now = datetime.now().isoformat(timespec="seconds")
    row = conn.execute("SELECT id FROM activities WHERE name=?", (name,)).fetchone()
    if row:
        act_id = row[0]
        conn.execute(
            "UPDATE activities SET content=?, persona_name=?, persona_snapshot=?, updated_at=? WHERE id=?",
            (content, persona_name, persona_snapshot, now, act_id),
        )
    else:
        cur = conn.execute(
            "INSERT INTO activities (name, content, persona_name, persona_snapshot, created_at, updated_at) VALUES (?,?,?,?,?,?)",
            (name, content, persona_name, persona_snapshot, now, now),
        )
        act_id = cur.lastrowid
    insert_faqs(conn, qa_list, name, activity_id=act_id)
    conn.commit()
    return act_id


def list_activities(conn, keyword: str | None = None) -> list[dict]:
    """列出所有作品（含每个作品的问答条数），可按活动名模糊筛选，按更新时间倒序"""
    base = """
        SELECT a.id, a.name, a.content, a.persona_name, a.persona_snapshot,
               a.created_at, a.updated_at, COUNT(f.id) AS faq_count
        FROM activities a LEFT JOIN faqs f ON f.activity_id = a.id
    """
    cols = ["id", "name", "content", "persona_name", "persona_snapshot",
            "created_at", "updated_at", "faq_count"]
    if keyword:
        rows = conn.execute(
            base + " WHERE a.name LIKE ? GROUP BY a.id ORDER BY a.updated_at DESC",
            (f"%{keyword}%",),
        ).fetchall()
    else:
        rows = conn.execute(
            base + " GROUP BY a.id ORDER BY a.updated_at DESC"
        ).fetchall()
    return [dict(zip(cols, row)) for row in rows]


def get_activity(conn, activity_id: int) -> dict | None:
    """按 id 查单个作品（不含问答）；不存在返回 None"""
    row = conn.execute(
        "SELECT id, name, content, persona_name, persona_snapshot, created_at, updated_at FROM activities WHERE id=?",
        (activity_id,),
    ).fetchone()
    if not row:
        return None
    cols = ["id", "name", "content", "persona_name", "persona_snapshot", "created_at", "updated_at"]
    return dict(zip(cols, row))


def list_faqs_by_activity(conn, activity_id: int) -> list[dict]:
    """按 activity_id 查某作品名下的所有问答"""
    rows = conn.execute(
        "SELECT id, question, answer, activity_name, activity_id, created_at, updated_at FROM faqs WHERE activity_id=? ORDER BY id",
        (activity_id,),
    ).fetchall()
    cols = ["id", "question", "answer", "activity_name", "activity_id", "created_at", "updated_at"]
    return [dict(zip(cols, row)) for row in rows]


def delete_activity(conn, activity_id: int) -> int:
    """删除一个作品，并级联删除其名下问答，返回删除的作品行数"""
    conn.execute("DELETE FROM faqs WHERE activity_id=?", (activity_id,))
    cur = conn.execute("DELETE FROM activities WHERE id=?", (activity_id,))
    conn.commit()
    return cur.rowcount


# ==================== 二期：人设库（personas） ====================


def insert_persona(conn, name: str, content: str) -> bool:
    """新增一个人设；名字已存在返回 False"""
    now = datetime.now().isoformat(timespec="seconds")
    try:
        conn.execute(
            "INSERT INTO personas (name, content, created_at, updated_at) VALUES (?,?,?,?)",
            (name, content, now, now),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False


def list_personas(conn) -> list[dict]:
    """列出所有人设，按 id 升序"""
    rows = conn.execute(
        "SELECT id, name, content, created_at, updated_at FROM personas ORDER BY id"
    ).fetchall()
    cols = ["id", "name", "content", "created_at", "updated_at"]
    return [dict(zip(cols, row)) for row in rows]


def update_persona(conn, persona_id: int, name: str, content: str) -> bool:
    """更新人设的名字和内容；新名字与他人冲突返回 False"""
    now = datetime.now().isoformat(timespec="seconds")
    try:
        conn.execute(
            "UPDATE personas SET name=?, content=?, updated_at=? WHERE id=?",
            (name, content, now, persona_id),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False


def delete_persona(conn, persona_id: int) -> int:
    """删除一个人设，返回受影响行数"""
    cur = conn.execute("DELETE FROM personas WHERE id=?", (persona_id,))
    conn.commit()
    return cur.rowcount
