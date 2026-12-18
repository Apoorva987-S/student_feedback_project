import re
from functools import wraps
from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from config import QUESTIONS, Config, get_option_style, get_valid_options
from database import (
    close_db,
    email_already_submitted,
    get_admin_by_id,
    get_admin_by_username,
    get_all_participants,
    get_dashboard_stats,
    get_participant_detail,
    get_question5_comments,
    get_question_wise_analysis,
    init_db,
    save_participant_feedback,
)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    app.teardown_appcontext(close_db)
    app.jinja_env.globals["get_option_style"] = get_option_style
    init_db(app)

    def admin_required(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            admin_id = session.get("admin_id")
            if not admin_id or get_admin_by_id(admin_id) is None:
                session.pop("admin_id", None)
                session.pop("admin_username", None)
                flash("Please log in as an administrator to access that page.", "warning")
                return redirect(url_for("admin_login"))
            return view(*args, **kwargs)

        return wrapped_view

    # ------------------------------------------------------------------
    # Participant Module Routes
    # ------------------------------------------------------------------

    @app.route("/", methods=["GET", "POST"])
    def welcome():
        if request.method == "POST":
            name = (request.form.get("participant_name") or "").strip()
            email = (request.form.get("email") or "").strip()
            department = (request.form.get("department") or "").strip()

            if not name:
                flash("Please enter your full name to begin the feedback.", "danger")
                return render_template(
                    "participant/welcome.html",
                    form_data={"participant_name": name, "email": email, "department": department},
                ), 400

            if len(name) > 120:
                flash("Name must be 120 characters or fewer.", "danger")
                return render_template(
                    "participant/welcome.html",
                    form_data={"participant_name": name, "email": email, "department": department},
                ), 400

            if email and not EMAIL_REGEX.match(email):
                flash("Please enter a valid email address or leave it blank.", "danger")
                return render_template(
                    "participant/welcome.html",
                    form_data={"participant_name": name, "email": email, "department": department},
                ), 400

            if email and email_already_submitted(email):
                flash(
                    "Feedback has already been submitted with this email address. Duplicate submissions are not allowed.",
                    "warning",
                )
                return render_template(
                    "participant/welcome.html",
                    form_data={"participant_name": name, "email": email, "department": department},
                ), 409

            session.pop("feedback_submitted", None)
            session.pop("last_participant_name", None)
            session["participant_info"] = {
                "name": name,
                "email": email,
                "department": department,
            }
            session["feedback_answers"] = {}
            session.modified = True
            return redirect(url_for("feedback_question", q_num=1))

        return render_template("participant/welcome.html", form_data={})

    @app.route("/feedback/question/<int:q_num>", methods=["GET", "POST"])
    def feedback_question(q_num):
        if session.get("feedback_submitted"):
            return redirect(url_for("feedback_success"))

        participant_info = session.get("participant_info")
        if not participant_info:
            flash("Please enter your details before starting the feedback.", "warning")
            return redirect(url_for("welcome"))

        total_questions = len(QUESTIONS)
        if q_num < 1 or q_num > total_questions:
            abort(404)

        question = QUESTIONS[q_num - 1]
        valid_options = get_valid_options(q_num)
        answers = session.get("feedback_answers", {})
        saved_answer = answers.get(str(q_num), {})

        if request.method == "POST":
            action = request.form.get("action", "next")
            response = (request.form.get("response") or "").strip()
            comments = (request.form.get("additional_comments") or "").strip()

            if action == "prev":
                if response in valid_options:
                    answers[str(q_num)] = {
                        "response": response,
                        "comments": comments if (question["has_comments"] and response == "Yes") else "",
                    }
                    session["feedback_answers"] = answers
                    session.modified = True
                prev_q = max(1, q_num - 1)
                return redirect(url_for("feedback_question", q_num=prev_q))

            if response not in valid_options:
                flash("Please select an option before continuing.", "danger")
                return (
                    render_template(
                        "participant/question.html",
                        question=question,
                        q_num=q_num,
                        total_questions=total_questions,
                        saved_response=response,
                        saved_comments=comments,
                        participant_info=participant_info,
                    ),
                    400,
                )

            answers[str(q_num)] = {
                "response": response,
                "comments": comments if (question["has_comments"] and response == "Yes") else "",
            }
            session["feedback_answers"] = answers
            session.modified = True

            if q_num < total_questions:
                return redirect(url_for("feedback_question", q_num=q_num + 1))

            # Final submission: validate all questions are answered with valid per-question options
            for q in QUESTIONS:
                ans = answers.get(str(q["id"]))
                if not ans or ans.get("response") not in get_valid_options(q["id"]):
                    flash(
                        f"Please answer Question {q['id']} before submitting.",
                        "danger",
                    )
                    return redirect(url_for("feedback_question", q_num=q["id"]))

            if participant_info.get("email") and email_already_submitted(
                participant_info["email"]
            ):
                flash(
                    "Feedback has already been submitted with this email address.",
                    "warning",
                )
                return redirect(url_for("welcome"))

            save_participant_feedback(
                name=participant_info["name"],
                email=participant_info.get("email", ""),
                department=participant_info.get("department", ""),
                answers=answers,
            )

            session["feedback_submitted"] = True
            session["last_participant_name"] = participant_info["name"]
            session.pop("participant_info", None)
            session.pop("feedback_answers", None)
            session.modified = True
            return redirect(url_for("feedback_success"))

        return render_template(
            "participant/question.html",
            question=question,
            q_num=q_num,
            total_questions=total_questions,
            saved_response=saved_answer.get("response", ""),
            saved_comments=saved_answer.get("comments", ""),
            participant_info=participant_info,
        )

    @app.route("/feedback/success")
    def feedback_success():
        if not session.get("feedback_submitted"):
            return redirect(url_for("welcome"))
        participant_name = session.get("last_participant_name", "Participant")
        return render_template(
            "participant/success.html", participant_name=participant_name
        )

    @app.route("/feedback/new")
    def feedback_new():
        session.pop("feedback_submitted", None)
        session.pop("last_participant_name", None)
        session.pop("participant_info", None)
        session.pop("feedback_answers", None)
        return redirect(url_for("welcome"))

    # ------------------------------------------------------------------
    # Admin Module Routes
    # ------------------------------------------------------------------

    @app.route("/admin")
    def admin_index():
        if session.get("admin_id") and get_admin_by_id(session["admin_id"]):
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("admin_login"))

    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        if session.get("admin_id") and get_admin_by_id(session["admin_id"]):
            return redirect(url_for("admin_dashboard"))

        if request.method == "POST":
            username = (request.form.get("username") or "").strip()
            password = request.form.get("password") or ""

            if not username or not password:
                flash("Username and password are required.", "danger")
                return render_template("admin/login.html", username=username), 400

            admin = get_admin_by_username(username)
            if admin is None or not check_password_hash(admin["password_hash"], password):
                flash("Invalid username or password.", "danger")
                return render_template("admin/login.html", username=username), 401

            session["admin_id"] = admin["admin_id"]
            session["admin_username"] = admin["username"]
            session.modified = True
            flash(f"Welcome back, {admin['username']}!", "success")
            return redirect(url_for("admin_dashboard"))

        return render_template("admin/login.html", username="")

    @app.route("/admin/logout", methods=["GET", "POST"])
    def admin_logout():
        session.pop("admin_id", None)
        session.pop("admin_username", None)
        session.modified = True
        flash("You have been logged out successfully.", "info")
        return redirect(url_for("admin_login"))

    @app.route("/admin/dashboard")
    @admin_required
    def admin_dashboard():
        stats = get_dashboard_stats()
        question_analysis = get_question_wise_analysis()
        recent_participants = get_all_participants()[:5]
        return render_template(
            "admin/dashboard.html",
            stats=stats,
            question_analysis=question_analysis,
            recent_participants=recent_participants,
            active_page="dashboard",
        )

    @app.route("/admin/analysis")
    @admin_required
    def admin_analysis():
        stats = get_dashboard_stats()
        question_analysis = get_question_wise_analysis()
        q5_comments = get_question5_comments()
        return render_template(
            "admin/analysis.html",
            stats=stats,
            question_analysis=question_analysis,
            q5_comments=q5_comments,
            active_page="analysis",
        )

    @app.route("/admin/participants")
    @admin_required
    def admin_participants():
        search_query = (request.args.get("q") or "").strip()
        participants = get_all_participants(search_query)
        return render_template(
            "admin/participants.html",
            participants=participants,
            search_query=search_query,
            active_page="participants",
        )

    @app.route("/admin/participants/<int:participant_id>")
    @admin_required
    def admin_participant_detail(participant_id):
        participant, responses = get_participant_detail(participant_id)
        if participant is None:
            flash("Participant record not found.", "danger")
            return redirect(url_for("admin_participants"))
        return render_template(
            "admin/participant_detail.html",
            participant=participant,
            responses=responses,
            active_page="participants",
        )

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(debug=True, host="127.0.0.1", port=5000)
