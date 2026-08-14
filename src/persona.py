"""人设模块：负责读取和列举机器人人设文件

人设文件是纯 Markdown 文本，放在 personas/ 目录下。
默认人设是灵犀X2（personas/default.md），可以新增或替换。
二期：seed_personas 把默认人设灌进数据库的人设库表（首次启动）。
"""
from datetime import datetime
from pathlib import Path

# personas/ 目录的绝对路径（相对于本文件所在位置）
PERSONAS_DIR = Path(__file__).resolve().parent.parent / "personas"


def get_default_persona() -> str:
    """读取默认人设文件（灵犀X2）的内容，返回字符串"""
    path = PERSONAS_DIR / "default.md"
    return path.read_text(encoding="utf-8")


def get_persona_list() -> list[str]:
    """列出 personas/ 下所有人设文件名（去掉 .md 后缀），如 ['default']"""
    return [p.stem for p in PERSONAS_DIR.glob("*.md")]


def get_persona(name: str) -> str:
    """按名字读取某个人设文件内容；文件不存在则报错"""
    path = PERSONAS_DIR / f"{name}.md"
    if not path.exists():
        raise FileNotFoundError(f"人设文件不存在: personas/{name}.md")
    return path.read_text(encoding="utf-8")


def seed_personas(conn) -> None:
    """首次启动把默认人设灌进 personas 表；表非空则跳过（幂等）"""
    if conn.execute("SELECT COUNT(*) FROM personas").fetchone()[0] > 0:
        return
    content = get_default_persona()
    now = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO personas (name, content, created_at, updated_at) VALUES (?,?,?,?)",
        ("灵犀X2", content, now, now),
    )
    conn.commit()
