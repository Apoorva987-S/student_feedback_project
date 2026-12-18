import os
import sqlite3
import tempfile
import pytest

from app import create_app
from config import QUESTIONS


@pytest.fixture
def app_ctx():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": db_path,
            "SECRET_KEY": "test-secret",
        }
    )
    yield app, db_path
    if os.path.exists(db_path):
        os.remove(db_path)


@pytest.fixture
def client(app_ctx):
    app, _ = app_ctx
    return app.test_client()


def _login_admin(client, username="admin", password="admin123"):
    return client.post(
        "/admin/login",
        data={"username": username, "password": password},
        follow_redirects=True,
    )


def _submit_full_feedback(
    client,
    name="Alice Johnson",
    email="alice@example.com",
    department="Engineering",
    responses=None,
    q5_comment="Kubernetes and CI/CD",
):
    if responses is None:
        responses = [
            "Completely",
            "Excellent",
            "Strongly Agree",
            "Extremely Helpful",
            "Yes",
        ]

    resp = client.post(
        "/",
        data={
            "participant_name": name,
            "email": email,
            "department": department,
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200

    for idx, ans in enumerate(responses, start=1):
        action = "submit" if idx == len(QUESTIONS) else "next"
        payload = {"response": ans, "action": action}
        if idx == 5:
            payload["additional_comments"] = q5_comment
        resp = client.post(
            f"/feedback/question/{idx}",
            data=payload,
            follow_redirects=True,
        )
        assert resp.status_code == 200
    return resp


def test_01_all_questions_display_updated_options(client):
    client.post("/", data={"participant_name": "Tester"}, follow_redirects=True)
    for idx, q in enumerate(QUESTIONS, start=1):
        page = client.get(f"/feedback/question/{idx}")
        assert page.status_code == 200
        assert q["text"].encode() in page.data
        for opt in q["options"]:
            assert opt["label"].encode() in page.data
        if idx == 5:
            assert b"Please mention the specific topic on which you need further training." in page.data


def test_02_participant_feedback_submission_and_db_storage(app_ctx):
    app, db_path = app_ctx
    client = app.test_client()

    resp = _submit_full_feedback(
        client,
        name="David Lee",
        email="david@example.com",
        department="Cloud",
        responses=["Mostly", "Very Good", "Agree", "Very Helpful", "Yes"],
        q5_comment="Docker Networking",
    )
    assert b"Thank You, David Lee!" in resp.data

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    participants = conn.execute("SELECT * FROM participants").fetchall()
    feedback_rows = conn.execute(
        "SELECT * FROM feedback ORDER BY question_id ASC"
    ).fetchall()
    conn.close()

    assert len(participants) == 1
    assert participants[0]["participant_name"] == "David Lee"
    assert [r["response"] for r in feedback_rows] == [
        "Mostly",
        "Very Good",
        "Agree",
        "Very Helpful",
        "Yes",
    ]
    assert feedback_rows[4]["additional_comments"] == "Docker Networking"


def test_03_q5_comment_ignored_when_not_yes(app_ctx):
    app, db_path = app_ctx
    client = app.test_client()

    _submit_full_feedback(
        client,
        name="Nora",
        email="nora@example.com",
        responses=["Completely", "Good", "Neutral", "Moderately Helpful", "No"],
        q5_comment="Should not be saved",
    )

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    q5 = conn.execute("SELECT response, additional_comments FROM feedback WHERE question_id = 5").fetchone()
    conn.close()

    assert q5["response"] == "No"
    assert q5["additional_comments"] == ""


def test_04_navigation_between_questions_next_and_previous(client):
    client.post("/", data={"participant_name": "Bob Smith"}, follow_redirects=True)

    r1 = client.post(
        "/feedback/question/1",
        data={"response": "Completely", "action": "next"},
        follow_redirects=True,
    )
    assert b"Question 2 of 5" in r1.data

    r2 = client.post(
        "/feedback/question/2",
        data={"response": "Very Good", "action": "next"},
        follow_redirects=True,
    )
    assert b"Question 3 of 5" in r2.data

    r_prev = client.post(
        "/feedback/question/3",
        data={"action": "prev"},
        follow_redirects=True,
    )
    assert b"Question 2 of 5" in r_prev.data
    assert b'value="Very Good"' in r_prev.data
    assert b"checked" in r_prev.data


def test_05_validation_rejects_unanswered_or_wrong_question_option(client):
    client.post("/", data={"participant_name": "Carol"}, follow_redirects=True)

    # Missing selection
    r_empty = client.post("/feedback/question/1", data={"action": "next"})
    assert r_empty.status_code == 400
    assert b"Please select an option before continuing." in r_empty.data

    # Option from Q2 submitted to Q1 must be rejected
    r_invalid = client.post(
        "/feedback/question/1",
        data={"response": "Excellent", "action": "next"},
    )
    assert r_invalid.status_code == 400


def test_06_admin_dashboard_and_analysis_counts_and_percentages(client):
    _submit_full_feedback(
        client,
        name="User One",
        email="u1@example.com",
        responses=["Completely", "Excellent", "Strongly Agree", "Extremely Helpful", "Yes"],
        q5_comment="Terraform",
    )
    client.get("/feedback/new")
    _submit_full_feedback(
        client,
        name="User Two",
        email="u2@example.com",
        responses=["Mostly", "Excellent", "Neutral", "Very Helpful", "Maybe"],
        q5_comment="",
    )

    _login_admin(client)

    dash = client.get("/admin/dashboard")
    assert dash.status_code == 200
    assert b"2" in dash.data
    assert b"50.0%" in dash.data

    analysis = client.get("/admin/analysis")
    assert analysis.status_code == 200
    assert b"Completely" in analysis.data
    assert b"Excellent" in analysis.data
    assert b"100.0%" in analysis.data
    assert b"50.0%" in analysis.data
    assert b"Terraform" in analysis.data

    pdetail = client.get("/admin/participants/1")
    assert pdetail.status_code == 200
    assert b"Completely" in pdetail.data
    assert b"Terraform" in pdetail.data


def test_07_safe_database_migration_preserves_existing_records():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        # Simulate an existing legacy database with the old CHECK constraint
        conn = sqlite3.connect(db_path)
        conn.executescript(
            """
            CREATE TABLE admins (
                admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL
            );
            CREATE TABLE participants (
                participant_id INTEGER PRIMARY KEY AUTOINCREMENT,
                participant_name TEXT NOT NULL,
                email TEXT,
                department TEXT,
                submission_date TEXT NOT NULL
            );
            CREATE TABLE feedback (
                feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
                participant_id INTEGER NOT NULL,
                question_id INTEGER NOT NULL,
                question TEXT NOT NULL,
                response TEXT NOT NULL CHECK(response IN ('Good', 'Average', 'Bad')),
                additional_comments TEXT DEFAULT '',
                FOREIGN KEY (participant_id) REFERENCES participants (participant_id)
                    ON DELETE CASCADE
            );
            INSERT INTO participants (participant_name, email, department, submission_date)
            VALUES ('Legacy User', 'legacy@example.com', 'IT', '2026-01-01 00:00:00 UTC');
            INSERT INTO feedback (participant_id, question_id, question, response, additional_comments)
            VALUES
                (1, 1, 'Whether the topics are covered as per the plan.', 'Good', ''),
                (1, 2, 'Understanding of the knowledge of the resource person.', 'Good', ''),
                (1, 3, 'The topics covered both in theory and hands-on are helpful.', 'Average', ''),
                (1, 4, 'The topics are supportive of the examination.', 'Good', ''),
                (1, 5, 'We need specific training on a particular topic further.', 'Bad', 'Legacy comment');
            """
        )
        conn.close()

        # Boot app -> triggers safe migration
        app = create_app({"TESTING": True, "DATABASE_PATH": db_path, "SECRET_KEY": "test"})
        client = app.test_client()

        # Submit a new participant using the new options
        _submit_full_feedback(
            client,
            name="New User",
            email="new@example.com",
            responses=["Completely", "Excellent", "Strongly Agree", "Extremely Helpful", "Yes"],
            q5_comment="Serverless",
        )

        # Verify legacy record is still intact alongside the new record
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        p_count = conn.execute("SELECT COUNT(*) AS cnt FROM participants").fetchone()["cnt"]
        legacy_row = conn.execute(
            "SELECT response FROM feedback WHERE participant_id = 1 AND question_id = 1"
        ).fetchone()
        new_row = conn.execute(
            "SELECT response FROM feedback WHERE participant_id = 2 AND question_id = 1"
        ).fetchone()
        conn.close()

        assert p_count == 2
        assert legacy_row["response"] == "Good"
        assert new_row["response"] == "Completely"

        # Admin analysis renders both without errors
        _login_admin(client)
        analysis = client.get("/admin/analysis")
        assert analysis.status_code == 200
        assert b"Good (Legacy)" in analysis.data
        assert b"Completely" in analysis.data
    finally:
        if os.path.exists(db_path):
            os.remove(db_path)


def test_08_admin_login_logout_and_access_control(client):
    # Unauthenticated access redirects
    blocked = client.get("/admin/dashboard", follow_redirects=False)
    assert blocked.status_code == 302
    assert "/admin/login" in blocked.location

    # Invalid login
    bad_login = client.post(
        "/admin/login",
        data={"username": "admin", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Valid login + logout
    good_login = _login_admin(client)
    assert good_login.status_code == 200
    assert b"Dashboard Overview" in good_login.data

    logout = client.post("/admin/logout", follow_redirects=True)
    assert logout.status_code == 200
    assert b"You have been logged out successfully." in logout.data
