import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "jobs.db"

VALID_CATEGORIES = {"on_campus", "off_campus", ""}


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                title TEXT,
                employer TEXT,
                location TEXT,
                pay_rate TEXT,
                job_type TEXT,
                posted_date TEXT,
                deadline TEXT,
                description TEXT,
                url TEXT,
                source TEXT DEFAULT '',
                category TEXT DEFAULT 'off_campus',
                seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                applied INTEGER DEFAULT 0,
                applied_at TIMESTAMP,
                emailed INTEGER DEFAULT 0
            )
        """)
        # Migrate existing databases that predate source/category columns
        for col, default in [("source", ""), ("category", "off_campus")]:
            try:
                conn.execute(f"ALTER TABLE jobs ADD COLUMN {col} TEXT DEFAULT '{default}'")
            except Exception:
                pass  # Column already exists
        conn.commit()


def is_new_job(job_id: str) -> bool:
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return row is None


def save_job(job: dict):
    with get_conn() as conn:
        data = {
            **job,
            "source": job.get("source", ""),
            "category": job.get("category", "off_campus"),
        }
        conn.execute("""
            INSERT OR IGNORE INTO jobs
                (id, title, employer, location, pay_rate, job_type, posted_date,
                 deadline, description, url, source, category)
            VALUES
                (:id, :title, :employer, :location, :pay_rate, :job_type, :posted_date,
                 :deadline, :description, :url, :source, :category)
        """, data)
        conn.commit()


def mark_applied(job_id: str):
    with get_conn() as conn:
        conn.execute(
            "UPDATE jobs SET applied = 1, applied_at = CURRENT_TIMESTAMP WHERE id = ?",
            (job_id,)
        )
        conn.commit()


def mark_emailed(job_id: str):
    with get_conn() as conn:
        conn.execute("UPDATE jobs SET emailed = 1 WHERE id = ?", (job_id,))
        conn.commit()


def get_unemailed_jobs() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM jobs WHERE emailed = 0 ORDER BY category ASC, seen_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_unapplied_jobs() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM jobs WHERE applied = 0 ORDER BY seen_at ASC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_all_jobs(status: str = "all", category: str = "") -> list[dict]:
    if category not in VALID_CATEGORIES:
        category = ""
    with get_conn() as conn:
        conditions = []
        params = []
        if status == "applied":
            conditions.append("applied = 1")
        elif status == "pending":
            conditions.append("applied = 0")
        if category:
            conditions.append("category = ?")
            params.append(category)
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        order = "applied_at DESC" if status == "applied" else "seen_at DESC"
        rows = conn.execute(f"SELECT * FROM jobs {where} ORDER BY {order}", params).fetchall()
        return [dict(r) for r in rows]


def get_stats() -> dict:
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        applied = conn.execute("SELECT COUNT(*) FROM jobs WHERE applied = 1").fetchone()[0]
        pending = conn.execute("SELECT COUNT(*) FROM jobs WHERE applied = 0").fetchone()[0]
        this_week = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE seen_at >= datetime('now', '-7 days')"
        ).fetchone()[0]
        on_campus = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE category = 'on_campus'"
        ).fetchone()[0]
        off_campus = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE category = 'off_campus'"
        ).fetchone()[0]
        return {
            "total": total,
            "applied": applied,
            "pending": pending,
            "this_week": this_week,
            "on_campus": on_campus,
            "off_campus": off_campus,
        }
