import sqlite3
from datetime import datetime, timezone
from flask import current_app, g
from werkzeug.security import generate_password_hash

from config import QUESTIONS, get_option_style


def get_db():
    """Return a SQLite connection for the current application context."""
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE_PATH"])
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


def close_db(e=None):
    """Close the database connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _migrate_feedback_table_if_needed(db):
    """Safely remove the legacy ('Good', 'Average', 'Bad') CHECK constraint without losing data."""
    row = db.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'feedback'"
    ).fetchone()
    if row is None:
        return

    create_sql = row["sql"] or ""
    if "('Good', 'Average', 'Bad')" not in create_sql:
        return

    db.execute("PRAGMA foreign_keys = OFF;")
    try:
        db.executescript(
            """
            BEGIN TRANSACTION;
            CREATE TABLE feedback_migrated (
                feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
                participant_id INTEGER NOT NULL,
                question_id INTEGER NOT NULL,
                question TEXT NOT NULL,
                response TEXT NOT NULL,
                additional_comments TEXT DEFAULT '',
                FOREIGN KEY (participant_id) REFERENCES participants (participant_id)
                    ON DELETE CASCADE
            );
            INSERT INTO feedback_migrated (
                feedback_id, participant_id, question_id, question, response, additional_comments
            )
            SELECT
                feedback_id, participant_id, question_id, question, response, additional_comments
            FROM feedback;
            DROP TABLE feedback;
            ALTER TABLE feedback_migrated RENAME TO feedback;
            COMMIT;
            """
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.execute("PRAGMA foreign_keys = ON;")


def init_db(app):
    """Initialize SQLite schema, migrate legacy constraints if needed, and seed default admin."""
    with app.app_context():
        db = get_db()
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS admins (
                admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS participants (
                participant_id INTEGER PRIMARY KEY AUTOINCREMENT,
                participant_name TEXT NOT NULL,
                email TEXT,
                department TEXT,
                submission_date TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS feedback (
                feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
                participant_id INTEGER NOT NULL,
                question_id INTEGER NOT NULL,
                question TEXT NOT NULL,
                response TEXT NOT NULL,
                additional_comments TEXT DEFAULT '',
                FOREIGN KEY (participant_id) REFERENCES participants (participant_id)
                    ON DELETE CASCADE
            );
            """
        )

        _migrate_feedback_table_if_needed(db)

        default_user = app.config["DEFAULT_ADMIN_USERNAME"]
        default_pass = app.config["DEFAULT_ADMIN_PASSWORD"]
        existing = db.execute(
            "SELECT admin_id FROM admins WHERE username = ?",
            (default_user,),
        ).fetchone()
        if existing is None:
            db.execute(
                "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
                (default_user, generate_password_hash(default_pass)),
            )
        db.commit()


def get_admin_by_username(username):
    db = get_db()
    return db.execute(
        "SELECT admin_id, username, password_hash FROM admins WHERE username = ?",
        (username,),
    ).fetchone()


def get_admin_by_id(admin_id):
    db = get_db()
    return db.execute(
        "SELECT admin_id, username FROM admins WHERE admin_id = ?",
        (admin_id,),
    ).fetchone()


def email_already_submitted(email):
    """Check if a non-empty email has already submitted feedback."""
    cleaned = (email or "").strip().lower()
    if not cleaned:
        return False
    db = get_db()
    row = db.execute(
        "SELECT participant_id FROM participants WHERE LOWER(TRIM(email)) = ?",
        (cleaned,),
    ).fetchone()
    return row is not None


def save_participant_feedback(name, email, department, answers):
    """
    Persist a participant and all 5 question responses in a single transaction.
    `answers` is a dict keyed by str(question_id) -> {"response": ..., "comments": ...}.
    """
    db = get_db()
    submission_date = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    try:
        cursor = db.execute(
            """
            INSERT INTO participants (participant_name, email, department, submission_date)
            VALUES (?, ?, ?, ?)
            """,
            (name.strip(), (email or "").strip(), (department or "").strip(), submission_date),
        )
        participant_id = cursor.lastrowid

        for q in QUESTIONS:
            q_key = str(q["id"])
            ans = answers[q_key]
            comments = (
                ans.get("comments", "").strip()
                if q["has_comments"] and ans["response"] == "Yes"
                else ""
            )
            db.execute(
                """
                INSERT INTO feedback (
                    participant_id, question_id, question, response, additional_comments
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (participant_id, q["id"], q["text"], ans["response"], comments),
            )
        db.commit()
        return participant_id
    except Exception:
        db.rollback()
        raise


def get_dashboard_stats():
    """Return overall participant, submission, and Question 5 training-need summary."""
    db = get_db()
    total_participants = db.execute(
        "SELECT COUNT(*) AS cnt FROM participants"
    ).fetchone()["cnt"]

    total_responses = db.execute(
        "SELECT COUNT(*) AS cnt FROM feedback"
    ).fetchone()["cnt"]

    q5_row = db.execute(
        """
        SELECT
            COUNT(*) AS q5_total,
            COALESCE(SUM(CASE WHEN response = 'Yes' THEN 1 ELSE 0 END), 0) AS yes_count
        FROM feedback
        WHERE question_id = 5
        """
    ).fetchone()

    q5_total = q5_row["q5_total"]
    q5_yes_count = q5_row["yes_count"]
    q5_yes_pct = round((q5_yes_count / q5_total) * 100, 1) if q5_total else 0.0

    q5_topics_count = db.execute(
        """
        SELECT COUNT(*) AS cnt
        FROM feedback
        WHERE question_id = 5 AND TRIM(COALESCE(additional_comments, '')) != ''
        """
    ).fetchone()["cnt"]

    if total_participants == 0:
        overall_summary = "No feedback submissions recorded yet."
    else:
        overall_summary = (
            f"{total_participants} participant(s) have submitted {total_responses} responses. "
            f"{q5_yes_count} participant(s) ({q5_yes_pct}%) requested further training."
        )

    return {
        "total_participants": total_participants,
        "total_submissions": total_participants,
        "total_responses": total_responses,
        "q5_yes_count": q5_yes_count,
        "q5_yes_pct": q5_yes_pct,
        "q5_topics_count": q5_topics_count,
        "overall_summary": overall_summary,
    }


def get_question_wise_analysis():
    """Return counts, percentages, and colors for every option of each question."""
    db = get_db()
    rows = db.execute(
        """
        SELECT question_id, response, COUNT(*) AS cnt
        FROM feedback
        GROUP BY question_id, response
        """
    ).fetchall()

    counts_by_q = {}
    for row in rows:
        counts_by_q.setdefault(row["question_id"], {})[row["response"]] = row["cnt"]

    analysis = []
    for q in QUESTIONS:
        q_counts = counts_by_q.get(q["id"], {})
        total = sum(q_counts.values())
        configured_labels = [opt["label"] for opt in q["options"]]

        option_stats = []
        for opt in q["options"]:
            cnt = q_counts.get(opt["label"], 0)
            pct = round((cnt / total) * 100, 1) if total > 0 else 0.0
            option_stats.append(
                {
                    "label": opt["label"],
                    "count": cnt,
                    "percentage": pct,
                    "color": opt["color"],
                    "bg": opt["bg"],
                    "text_color": opt["text_color"],
                }
            )

        # Preserve any legacy responses from prior schema versions in the breakdown
        for resp_label, cnt in q_counts.items():
            if resp_label not in configured_labels:
                style = get_option_style(resp_label)
                pct = round((cnt / total) * 100, 1) if total > 0 else 0.0
                option_stats.append(
                    {
                        "label": f"{resp_label} (Legacy)",
                        "count": cnt,
                        "percentage": pct,
                        "color": style["color"],
                        "bg": style["bg"],
                        "text_color": style["text_color"],
                    }
                )

        top_option = None
        if total > 0:
            best = max(option_stats, key=lambda o: o["count"])
            if best["count"] > 0:
                top_option = best["label"]

        analysis.append(
            {
                "question_id": q["id"],
                "question": q["text"],
                "total": total,
                "top_option": top_option,
                "options": option_stats,
            }
        )
    return analysis


def get_question5_comments():
    """Return all non-empty additional training topic comments from Question 5."""
    db = get_db()
    return db.execute(
        """
        SELECT
            p.participant_id,
            p.participant_name,
            p.submission_date,
            f.response,
            f.additional_comments
        FROM feedback f
        JOIN participants p ON p.participant_id = f.participant_id
        WHERE f.question_id = 5 AND TRIM(COALESCE(f.additional_comments, '')) != ''
        ORDER BY p.participant_id DESC
        """
    ).fetchall()


def get_all_participants(search_query=""):
    """Return all participants with their response count and key question responses."""
    db = get_db()
    cleaned = search_query.strip()
    pattern = f"%{cleaned}%"
    return db.execute(
        """
        SELECT
            p.participant_id,
            p.participant_name,
            p.email,
            p.department,
            p.submission_date,
            COUNT(f.feedback_id) AS response_count,
            MAX(CASE WHEN f.question_id = 2 THEN f.response END) AS q2_response,
            MAX(CASE WHEN f.question_id = 5 THEN f.response END) AS q5_response
        FROM participants p
        LEFT JOIN feedback f ON f.participant_id = p.participant_id
        WHERE (? = '' OR p.participant_name LIKE ? OR COALESCE(p.department, '') LIKE ? OR COALESCE(p.email, '') LIKE ?)
        GROUP BY p.participant_id
        ORDER BY p.participant_id DESC
        """,
        (cleaned, pattern, pattern, pattern),
    ).fetchall()


def get_participant_detail(participant_id):
    """Return a single participant record and their ordered feedback responses."""
    db = get_db()
    participant = db.execute(
        """
        SELECT participant_id, participant_name, email, department, submission_date
        FROM participants
        WHERE participant_id = ?
        """,
        (participant_id,),
    ).fetchone()
    if participant is None:
        return None, []

    rows = db.execute(
        """
        SELECT feedback_id, question_id, question, response, additional_comments
        FROM feedback
        WHERE participant_id = ?
        ORDER BY question_id ASC
        """,
        (participant_id,),
    ).fetchall()

    responses = []
    for r in rows:
        style = get_option_style(r["response"])
        responses.append(
            {
                "feedback_id": r["feedback_id"],
                "question_id": r["question_id"],
                "question": r["question"],
                "response": r["response"],
                "additional_comments": r["additional_comments"],
                "style": style,
            }
        )
    return participant, responses
