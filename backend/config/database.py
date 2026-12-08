import sqlite3
from config import config

_db_connection = None


def get_db():
    global _db_connection
    if _db_connection is None:
        _db_connection = sqlite3.connect(config.db_file, check_same_thread=False)
        _db_connection.row_factory = sqlite3.Row
        _db_connection.execute("PRAGMA journal_mode=WAL")
        _db_connection.execute("PRAGMA foreign_keys=ON")
    return _db_connection


def db_get(sql, params=None):
    conn = get_db()
    cur = conn.execute(sql, params or ())
    row = cur.fetchone()
    return dict(row) if row else None


def db_all(sql, params=None):
    conn = get_db()
    cur = conn.execute(sql, params or ())
    rows = cur.fetchall()
    return [dict(row) for row in rows]


def db_run(sql, params=None):
    conn = get_db()
    try:
        cur = conn.execute(sql, params or ())
        conn.commit()
    except sqlite3.OperationalError as e:
        if "no transaction is active" in str(e):
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            cur = conn.execute(sql, params or ())
            conn.commit()
        else:
            raise
    return {"lastID": cur.lastrowid, "changes": cur.rowcount}


def db_run_tx(sql, params=None):
    conn = get_db()
    cur = conn.execute(sql, params or ())
    return {"lastID": cur.lastrowid, "changes": cur.rowcount}


def db_execute_many(sql, params_list):
    conn = get_db()
    cur = conn.executemany(sql, params_list)
    conn.commit()
    return {"changes": cur.rowcount}


def db_begin():
    get_db().execute("BEGIN TRANSACTION")


def db_commit():
    get_db().commit()


def db_rollback():
    get_db().rollback()


def ensure_column(table_name, column_name, definition):
    conn = get_db()
    rows = db_all(f"PRAGMA table_info({table_name})")
    has_column = any(row["name"] == column_name for row in rows)
    if not has_column:
        db_run(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")


def ensure_tasks_table_schema():
    row = db_get(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'tasks'"
    )
    if not row or not row.get("sql"):
        return

    has_legacy = "CHECK(type IN ('VQA标注', '目标标注', '分类标注'))" in row["sql"]
    if not has_legacy:
        return

    db_begin()
    try:
        db_run_tx("""
            CREATE TABLE tasks_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(255) NOT NULL,
                type VARCHAR(50) NOT NULL,
                status VARCHAR(50) DEFAULT 'pending',
                members TEXT,
                created_by INTEGER NOT NULL,
                created_at VARCHAR(20) NOT NULL,
                total_items INTEGER DEFAULT 0,
                completed_items INTEGER DEFAULT 0
            )
        """)
        db_run_tx("""
            INSERT INTO tasks_new (id, name, type, status, members, created_by, created_at, total_items, completed_items)
            SELECT id, name,
                CASE
                    WHEN type = 'VQA标注' THEN 'vqa'
                    WHEN type = '目标标注' THEN 'object_detection'
                    WHEN type = '分类标注' THEN 'classification'
                    ELSE type
                END,
                status, members, created_by, created_at, total_items, completed_items
            FROM tasks
        """)
        db_run_tx("DROP TABLE tasks")
        db_run_tx("ALTER TABLE tasks_new RENAME TO tasks")
        db_commit()
    except Exception:
        db_rollback()
        raise

    db_run("""
        UPDATE tasks SET type = CASE
            WHEN type = 'VQA标注' THEN 'vqa'
            WHEN type = '目标标注' THEN 'object_detection'
            WHEN type = '分类标注' THEN 'classification'
            ELSE type
        END
        WHERE type IN ('VQA标注', '目标标注', '分类标注')
    """)


def init_database():
    db_run("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username VARCHAR(50) UNIQUE NOT NULL,
            name VARCHAR(50) NOT NULL,
            email VARCHAR(100) NOT NULL,
            phone VARCHAR(20) NOT NULL,
            password VARCHAR(255) NOT NULL,
            role VARCHAR(20) DEFAULT 'user',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    print("users 表已初始化")

    db_run("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(255) NOT NULL,
            type VARCHAR(50) NOT NULL,
            status VARCHAR(50) DEFAULT 'pending',
            members TEXT,
            created_by INTEGER NOT NULL,
            created_at VARCHAR(20) NOT NULL,
            total_items INTEGER DEFAULT 0,
            completed_items INTEGER DEFAULT 0
        )
    """)
    print("tasks 表已初始化")

    ensure_tasks_table_schema()

    db_run("""
        CREATE TABLE IF NOT EXISTS main_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(255) NOT NULL,
            type VARCHAR(50) NOT NULL,
            description TEXT,
            created_by INTEGER NOT NULL,
            created_at VARCHAR(20) NOT NULL,
            total_items INTEGER DEFAULT 0,
            completed_items INTEGER DEFAULT 0
        )
    """)
    print("main_tasks 表已初始化")

    ensure_column("tasks", "parent_task_id", "INTEGER")
    ensure_column("tasks", "assigned_to", "INTEGER")
    ensure_column("tasks", "seq_id", "VARCHAR(20)")
    ensure_column("tasks", "updated_at", "VARCHAR(20)")

    db_run("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            file_path VARCHAR(500) NOT NULL,
            file_name VARCHAR(255) NOT NULL,
            file_type VARCHAR(50) NOT NULL,
            status VARCHAR(50) DEFAULT 'pending',
            annotation_data TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    print("items 表已初始化")

    db_run("""
        CREATE TABLE IF NOT EXISTS annotations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL,
            tool_type VARCHAR(50),
            regions TEXT,
            frames TEXT,
            categories TEXT,
            messages TEXT,
            jev TEXT,
            image_width INTEGER DEFAULT 0,
            image_height INTEGER DEFAULT 0,
            status VARCHAR(50) DEFAULT 'pending',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    print("annotations 表已初始化")

    db_run("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_annotations_item_id
        ON annotations(item_id)
    """)
    print("annotations 索引已初始化")

    db_run("""
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            key VARCHAR(50) NOT NULL,
            value TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, key)
        )
    """)
    print("settings 表已初始化")

    ensure_column("tasks", "categories", "TEXT")
    ensure_column("annotations", "image_width", "INTEGER DEFAULT 0")
    ensure_column("annotations", "image_height", "INTEGER DEFAULT 0")
    ensure_column("annotations", "jev", "TEXT")
    ensure_column("items", "fps", "REAL")
    ensure_column("items", "total_frames", "INTEGER")

    print(f"数据库初始化完成: {config.db_file}")
