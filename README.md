# Student Feedback Management System

A full-stack **Student Feedback Management System** built with **Python**, **Flask**, **SQLite**, **Bootstrap 5**, **Chart.js**, and **JavaScript**. It provides separate **Participant** and **Admin** modules with dynamic database storage, one-question-at-a-time navigation, question-specific response options, and color-coded feedback analytics.

---

## Features

### Participant Module (`/`)
- **Welcome & Details Form**: Collects participant name (required) and optional email and department.
- **Duplicate Submission Prevention**: Prevents duplicate submissions using the same email address or re-submission via browser back navigation.
- **One-Question-at-a-Time Navigation**: Displays each of the 5 training feedback questions sequentially with a progress indicator (`Question X of 5`), **Previous** and **Next** buttons, and a **Submit Feedback** button on the final question.
- **Client & Server Validation**: Prevents proceeding with unanswered questions or empty participant names.
- **Question 5 Conditional Comments**: When a participant selects **Yes** on Question 5, an additional text field appears asking for the specific topic on which they need further training.

### Admin Module (`/admin`)
- **Secure Authentication**: Username and password login (`/admin/login`) with `werkzeug.security` password hashing (`generate_password_hash` / `check_password_hash`) and session-based `@admin_required` access control.
- **Dashboard Overview (`/admin/dashboard`)**:
  - Total participants, total responses, and Question 5 further-training requests.
  - Overall training feedback summary.
  - Interactive Chart.js bar and doughnut visualizations for every question.
  - Recent participant submissions table.
- **Feedback Analysis (`/admin/analysis`)**:
  - Question-wise counts, percentages, color-coded badges, and stacked distribution bars for each question's specific response options.
  - Question 5 requested training topics list.
- **Participant Feedback (`/admin/participants`)**:
  - Searchable list of all participants with response summaries and individual detail pages (`/admin/participants/<id>`).
- **Logout (`/admin/logout`)**: Clears admin session and redirects to login.

---

## Project Structure

```
.
├── app.py                          # Flask application factory and routes
├── config.py                       # Configuration and feedback questions
├── database.py                     # SQLite schema initialization and parameterized queries
├── requirements.txt                # Python dependencies
├── static/
│   ├── css/style.css               # Custom responsive styling and color-coded badges
│   └── js/main.js                  # Interactive radio cards and client-side validation
├── templates/
│   ├── base.html                   # Base HTML template (Bootstrap 5)
│   ├── participant/
│   │   ├── welcome.html            # Participant welcome & details form
│   │   ├── question.html           # One-question-at-a-time feedback form
│   │   └── success.html            # Submission confirmation page
│   └── admin/
│       ├── base_admin.html         # Admin layout with sidebar navigation
│       ├── login.html              # Admin login page
│       ├── dashboard.html          # Admin overview dashboard & charts
│       ├── analysis.html           # Question-wise analysis & Q5 comments
│       ├── participants.html       # All participant submissions & search
│       └── participant_detail.html # Individual participant responses
└── tests/
    └── test_app.py                 # Automated pytest test suite
```

---

## Database Schema (SQLite)

- **`admins`**: `admin_id`, `username`, `password_hash`
- **`participants`**: `participant_id`, `participant_name`, `email`, `department`, `submission_date`
- **`feedback`**: `feedback_id`, `participant_id`, `question_id`, `question`, `response` (`Good`/`Average`/`Bad`), `additional_comments`

---

## Installation & Running

1. **Create and activate a virtual environment** (a `.venv` is already included if set up):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

3. **Run the application**:
   ```powershell
   python app.py
   ```

4. **Access the application**:
   - **Participant Portal**: http://127.0.0.1:5000/
   - **Admin Portal**: http://127.0.0.1:5000/admin/login

### Default Admin Credentials
- **Username**: `admin`
- **Password**: `admin123`

*(You can override these using the `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and `SECRET_KEY` environment variables.)*

---

## Running Tests

Run the automated test suite with `pytest`:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
