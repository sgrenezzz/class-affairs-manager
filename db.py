# -*- coding: utf-8 -*-
"""数据库层（DAO）：负责 SQLite 连接、建表以及数据的增删改查。

数据模型：
    colleges (学院) 1 ──── n majors (专业) 1 ──── n students (学生)
    学生同时外键关联学院与专业。
    users (用户)    1 ──── n affairs (班级事务)
    事务通过 publisher_id 外键关联发布人（实验二要求的「用户—事务」一对多关系）。

层次：Controller(app.py) → Service(affairs.py) → DAO(本模块) → SQLite。
开发阶段使用 SQLite（单文件，零配置）；如需迁移到 MySQL/PostgreSQL，
只需替换本模块中的 SQL 语句与连接方式，上层接口保持不变。
"""
import sqlite3

DB_PATH = "class_roster.db"

# 学号前缀与起始编号（与前端默认演示数据保持一致）
ID_PREFIX = "S2024"


def get_conn():
    """获取数据库连接（开启外键，行工厂返回 dict，便于直接序列化）。"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """初始化数据库：建表、迁移旧库、首次启动时写入演示数据。"""
    conn = get_conn()

    # 1. 学院表
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS colleges (
            id         INTEGER PRIMARY KEY,
            name       TEXT UNIQUE NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        )
        """
    )
    # 2. 专业表（隶属学院）
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS majors (
            id         INTEGER PRIMARY KEY,
            name       TEXT NOT NULL,
            college_id INTEGER NOT NULL REFERENCES colleges(id),
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        )
        """
    )
    # 3. 学生表（新装时为完整结构）
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS students (
            id         TEXT PRIMARY KEY,                 -- 学号
            name       TEXT NOT NULL,                    -- 姓名
            email      TEXT,                             -- 邮箱
            status     TEXT NOT NULL DEFAULT 'active',   -- active=在读 / leave=请假休学
            college_id INTEGER REFERENCES colleges(id),  -- 学院
            major_id   INTEGER REFERENCES majors(id),    -- 专业
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        )
        """
    )
    # 4. 用户表（用于登录认证，role 区分管理员/普通用户）
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role          TEXT NOT NULL DEFAULT 'student',
            created_at    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        )
        """
    )
    # 5. 班级事务表（实验二步骤 01 的关系模式，publisher_id 外键维护引用完整性）
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS affairs (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            title        VARCHAR(100) NOT NULL,
            description  TEXT,
            type         VARCHAR(40),
            publisher_id INTEGER REFERENCES users(id),
            created_at   DATETIME NOT NULL DEFAULT (datetime('now','localtime')),
            status       VARCHAR(20) NOT NULL DEFAULT 'pending'
        )
        """
    )

    # 6. 旧库迁移：给已存在的 students 表补充学院/专业列（保留原有数据）
    cols = [r[1] for r in conn.execute("PRAGMA table_info(students)").fetchall()]
    if "college_id" not in cols:
        conn.execute("ALTER TABLE students ADD COLUMN college_id INTEGER REFERENCES colleges(id)")
    if "major_id" not in cols:
        conn.execute("ALTER TABLE students ADD COLUMN major_id INTEGER REFERENCES majors(id)")
    # 旧库迁移：给 users 表补 role 列，并把 admin 标记为管理员
    ucols = [r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "role" not in ucols:
        conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'student'")
    conn.execute("UPDATE users SET role = 'admin' WHERE username = 'admin'")

    # 7. 写入演示数据（仅当对应表为空时）
    _seed_colleges(conn)
    _seed_majors(conn)
    _seed_students(conn)
    # 8. 旧库回填：为已知演示学号补充学院/专业（仅当其原本为空，不覆盖已设置的数据）
    _backfill_seed_students(conn)

    conn.commit()
    conn.close()


def _seed_colleges(conn):
    if conn.execute("SELECT COUNT(*) FROM colleges").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO colleges (id, name) VALUES (?, ?)",
            [(1, "软件工程学院"), (2, "计算机学院"), (3, "数学与统计学院")],
        )


def _seed_majors(conn):
    if conn.execute("SELECT COUNT(*) FROM majors").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO majors (id, name, college_id) VALUES (?, ?, ?)",
            [
                (1, "软件工程", 1),
                (2, "数据科学与大数据技术", 1),
                (3, "计算机科学与技术", 2),
                (4, "人工智能", 2),
                (5, "数学与应用数学", 3),
                (6, "统计学", 3),
            ],
        )


def _seed_students(conn):
    if conn.execute("SELECT COUNT(*) FROM students").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO students (id, name, email, status, college_id, major_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [
                ("S2024001", "张逸凡", "yifan.zhang@univ.edu", "active", 1, 1),
                ("S2024002", "李雨桐", "yutong.li@univ.edu", "active", 1, 1),
                ("S2024003", "王思远", "siyuan.wang@univ.edu", "leave", 2, 3),
                ("S2024004", "陈欣然", "xinran.chen@univ.edu", "active", 2, 4),
                ("S2024005", "刘子涵", "zihan.liu@univ.edu", "active", 3, 5),
                ("S2024006", "赵宇轩", "yuxuan.zhao@univ.edu", "leave", 1, 2),
                ("S2024007", "孙雅静", "yajing.sun@univ.edu", "active", 3, 6),
                ("S2024008", "周子豪", "zihao.zhou@univ.edu", "active", 2, 3),
            ],
        )


def _backfill_seed_students(conn):
    """为旧库中已存在的演示学生补上学院/专业（仅当两者均为空时，不覆盖用户已设置的数据）。"""
    mapping = {
        "S2024001": (1, 1),
        "S2024002": (1, 1),
        "S2024003": (2, 3),
        "S2024004": (2, 4),
        "S2024005": (3, 5),
        "S2024006": (1, 2),
        "S2024007": (3, 6),
        "S2024008": (2, 3),
    }
    for sid, (college_id, major_id) in mapping.items():
        conn.execute(
            "UPDATE students SET college_id = ?, major_id = ? "
            "WHERE id = ? AND college_id IS NULL AND major_id IS NULL",
            (college_id, major_id, sid),
        )


# ---------- 学院 ----------
def list_colleges():
    """查询所有学院，附带专业数与学生数。"""
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT c.id, c.name, c.created_at,
               (SELECT COUNT(*) FROM majors m WHERE m.college_id = c.id)  AS major_count,
               (SELECT COUNT(*) FROM students s WHERE s.college_id = c.id) AS student_count
        FROM colleges c
        ORDER BY c.id
        """
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_college(college_id):
    """按 id 查询学院，不存在返回 None。"""
    conn = get_conn()
    row = conn.execute("SELECT * FROM colleges WHERE id = ?", (college_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def add_college(name):
    """新增学院，返回 (college_dict, error)。"""
    conn = get_conn()
    exists = conn.execute("SELECT id FROM colleges WHERE name = ?", (name,)).fetchone()
    if exists:
        conn.close()
        return None, "学院名称已存在"
    cur = conn.execute("INSERT INTO colleges (name) VALUES (?)", (name,))
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return get_college(new_id), None


def update_college(college_id, name):
    """更新学院名称，返回 (college_dict, error)。"""
    conn = get_conn()
    dup = conn.execute(
        "SELECT id FROM colleges WHERE name = ? AND id != ?", (name, college_id)
    ).fetchone()
    if dup:
        conn.close()
        return None, "学院名称已存在"
    cur = conn.execute("UPDATE colleges SET name = ? WHERE id = ?", (name, college_id))
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        return None, "学院不存在"
    return get_college(college_id), None


def delete_college(college_id):
    """删除学院，返回 (bool, error)。有专业或学生时拒绝删除。"""
    conn = get_conn()
    if conn.execute("SELECT COUNT(*) FROM majors WHERE college_id = ?", (college_id,)).fetchone()[0] > 0:
        conn.close()
        return False, "该学院下还有专业，请先删除或转移专业"
    if conn.execute("SELECT COUNT(*) FROM students WHERE college_id = ?", (college_id,)).fetchone()[0] > 0:
        conn.close()
        return False, "该学院下还有学生，请先调整学生信息"
    cur = conn.execute("DELETE FROM colleges WHERE id = ?", (college_id,))
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        return False, "学院不存在"
    return True, None


# ---------- 专业 ----------
def list_majors(college_id=None):
    """查询专业列表，可按学院筛选，附带学生数。"""
    conn = get_conn()
    sql = """
        SELECT m.id, m.name, m.college_id, c.name AS college_name, m.created_at,
               (SELECT COUNT(*) FROM students s WHERE s.major_id = m.id) AS student_count
        FROM majors m
        LEFT JOIN colleges c ON m.college_id = c.id
    """
    params = []
    if college_id is not None:
        sql += " WHERE m.college_id = ?"
        params.append(college_id)
    sql += " ORDER BY m.college_id, m.id"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_major(major_id):
    """按 id 查询专业，不存在返回 None。"""
    conn = get_conn()
    row = conn.execute("SELECT * FROM majors WHERE id = ?", (major_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def add_major(name, college_id):
    """新增专业，返回 (major_dict, error)。"""
    if get_college(college_id) is None:
        return None, "所属学院不存在"
    conn = get_conn()
    exists = conn.execute(
        "SELECT id FROM majors WHERE name = ? AND college_id = ?", (name, college_id)
    ).fetchone()
    if exists:
        conn.close()
        return None, "该学院下已存在同名专业"
    cur = conn.execute(
        "INSERT INTO majors (name, college_id) VALUES (?, ?)", (name, college_id)
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return get_major(new_id), None


def update_major(major_id, name, college_id):
    """更新专业，返回 (major_dict, error)。"""
    if get_college(college_id) is None:
        return None, "所属学院不存在"
    conn = get_conn()
    dup = conn.execute(
        "SELECT id FROM majors WHERE name = ? AND college_id = ? AND id != ?",
        (name, college_id, major_id),
    ).fetchone()
    if dup:
        conn.close()
        return None, "该学院下已存在同名专业"
    cur = conn.execute(
        "UPDATE majors SET name = ?, college_id = ? WHERE id = ?",
        (name, college_id, major_id),
    )
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        return None, "专业不存在"
    return get_major(major_id), None


def delete_major(major_id):
    """删除专业，返回 (bool, error)。有学生时拒绝删除。"""
    conn = get_conn()
    if conn.execute("SELECT COUNT(*) FROM students WHERE major_id = ?", (major_id,)).fetchone()[0] > 0:
        conn.close()
        return False, "该专业下还有学生，请先调整学生信息"
    cur = conn.execute("DELETE FROM majors WHERE id = ?", (major_id,))
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        return False, "专业不存在"
    return True, None


# ---------- 学生 ----------
def list_students(search="", status=""):
    """查询学生列表，支持按关键词（姓名/学号/邮箱）与状态筛选，附带学院/专业名称。"""
    sql = """
        SELECT s.*, c.name AS college_name, m.name AS major_name
        FROM students s
        LEFT JOIN colleges c ON s.college_id = c.id
        LEFT JOIN majors m ON s.major_id = m.id
        WHERE 1=1
    """
    params = []
    if search:
        sql += " AND (s.name LIKE ? OR s.id LIKE ? OR s.email LIKE ?)"
        like = f"%{search}%"
        params.extend([like, like, like])
    if status in ("active", "leave"):
        sql += " AND s.status = ?"
        params.append(status)
    sql += " ORDER BY s.id"

    conn = get_conn()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_stats():
    """返回统计信息：总数、在读数、请假/休学数。"""
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    active = conn.execute("SELECT COUNT(*) FROM students WHERE status = 'active'").fetchone()[0]
    leave = conn.execute("SELECT COUNT(*) FROM students WHERE status = 'leave'").fetchone()[0]
    conn.close()
    return {"total": total, "active": active, "leave": leave}


def next_student_id():
    """根据已有学号自动生成下一个学号（如 S2024009）。"""
    conn = get_conn()
    row = conn.execute(
        "SELECT MAX(CAST(SUBSTR(id, ?) AS INTEGER)) FROM students WHERE id LIKE ?",
        (len(ID_PREFIX) + 1, f"{ID_PREFIX}%"),
    ).fetchone()
    conn.close()
    max_num = row[0] if row and row[0] is not None else 0
    return f"{ID_PREFIX}{max_num + 1:03d}"


def get_student(student_id):
    """按学号查询单个学生，附带学院/专业名称，不存在时返回 None。"""
    conn = get_conn()
    row = conn.execute(
        """
        SELECT s.*, c.name AS college_name, m.name AS major_name
        FROM students s
        LEFT JOIN colleges c ON s.college_id = c.id
        LEFT JOIN majors m ON s.major_id = m.id
        WHERE s.id = ?
        """,
        (student_id,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def add_student(name, email, status="active", college_id=None, major_id=None):
    """新增学生，自动分配学号，返回完整记录。"""
    student_id = next_student_id()
    conn = get_conn()
    conn.execute(
        "INSERT INTO students (id, name, email, status, college_id, major_id) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (student_id, name, email, status, college_id, major_id),
    )
    conn.commit()
    conn.close()
    return get_student(student_id)


def update_student(student_id, name, email, status, college_id=None, major_id=None):
    """更新学生信息，成功返回 True，学生不存在返回 False。"""
    conn = get_conn()
    cur = conn.execute(
        "UPDATE students SET name = ?, email = ?, status = ?, college_id = ?, major_id = ? "
        "WHERE id = ?",
        (name, email, status, college_id, major_id, student_id),
    )
    conn.commit()
    conn.close()
    return cur.rowcount > 0


def delete_student(student_id):
    """删除学生，成功返回 True，学生不存在返回 False。"""
    conn = get_conn()
    cur = conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
    conn.commit()
    conn.close()
    return cur.rowcount > 0


# ---------- 用户（登录认证） ----------
def get_user(username):
    """按用户名查询用户，不存在时返回 None。"""
    conn = get_conn()
    row = conn.execute(
        "SELECT id, username, password_hash FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def add_user(username, password_hash):
    """新增用户（password_hash 已由上层加密）。"""
    conn = get_conn()
    conn.execute(
        "INSERT INTO users (username, password_hash) VALUES (?, ?)",
        (username, password_hash),
    )
    conn.commit()
    conn.close()


def check_db():
    """健康检查：能否连上数据库并执行查询，返回 bool。"""
    try:
        conn = get_conn()
        conn.execute("SELECT 1").fetchone()
        conn.close()
        return True
    except sqlite3.Error:
        return False


# ---------- 班级事务（affairs） ----------
AFFAIR_SELECT = """
    SELECT a.*, u.username AS publisher_name
    FROM affairs a
    LEFT JOIN users u ON a.publisher_id = u.id
"""


def list_affairs(search="", type_="", status=""):
    """查询事务列表，可按关键词（标题/描述）、类型、状态筛选。"""
    sql = AFFAIR_SELECT + " WHERE 1=1"
    params = []
    if search:
        sql += " AND (a.title LIKE ? OR a.description LIKE ?)"
        like = f"%{search}%"
        params.extend([like, like])
    if type_:
        sql += " AND a.type = ?"
        params.append(type_)
    if status:
        sql += " AND a.status = ?"
        params.append(status)
    sql += " ORDER BY a.id DESC"

    conn = get_conn()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_affair(affair_id):
    """按 id 查询单条事务，不存在返回 None。"""
    conn = get_conn()
    row = conn.execute(AFFAIR_SELECT + " WHERE a.id = ?", (affair_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def add_affair(title, description, type_, status, publisher_id):
    """新增事务，返回完整记录（publisher_id 来自登录会话，不接受客户端伪造）。"""
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO affairs (title, description, type, status, publisher_id) "
        "VALUES (?, ?, ?, ?, ?)",
        (title, description, type_, status, publisher_id),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return get_affair(new_id)


def update_affair(affair_id, fields):
    """按给定字段更新事务（允许部分字段），返回完整记录；不存在返回 None。"""
    if not fields:
        return get_affair(affair_id)
    conn = get_conn()
    sets = ", ".join(f"{k} = ?" for k in fields)
    cur = conn.execute(
        f"UPDATE affairs SET {sets} WHERE id = ?",
        (*fields.values(), affair_id),
    )
    conn.commit()
    conn.close()
    return get_affair(affair_id) if cur.rowcount > 0 else None


def delete_affair(affair_id):
    """删除事务，成功返回 True，不存在返回 False。"""
    conn = get_conn()
    cur = conn.execute("DELETE FROM affairs WHERE id = ?", (affair_id,))
    conn.commit()
    conn.close()
    return cur.rowcount > 0


def affair_stats():
    """事务统计：总数 / 待办 / 进行中 / 已完成。"""
    conn = get_conn()
    rows = conn.execute("SELECT status, COUNT(*) AS n FROM affairs GROUP BY status").fetchall()
    conn.close()
    stats = {"total": 0, "pending": 0, "ongoing": 0, "done": 0}
    for r in rows:
        stats["total"] += r["n"]
        if r["status"] in stats:
            stats[r["status"]] = r["n"]
    return stats


def seed_affairs():
    """首次启动时写入演示事务（仅当表为空），发布人关联默认管理员。"""
    conn = get_conn()
    if conn.execute("SELECT COUNT(*) FROM affairs").fetchone()[0] > 0:
        conn.close()
        return
    row = conn.execute("SELECT id FROM users WHERE username = 'admin'").fetchone()
    uid = row[0] if row else None
    conn.executemany(
        "INSERT INTO affairs (title, description, type, status, publisher_id) "
        "VALUES (?, ?, ?, ?, ?)",
        [
            ("期末复习安排", "各班学习委员于周五前提交复习计划汇总表。", "通知", "ongoing", uid),
            ("班级团建活动", "周六下午两点在校体育馆集合，统计参与人数。", "活动", "pending", uid),
            ("第一学期班费公示", "班费收支明细已上传至群文件，请全班同学核对。", "通知", "done", uid),
        ],
    )
    conn.commit()
    conn.close()
