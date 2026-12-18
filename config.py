import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

QUESTIONS = [
    {
        "id": 1,
        "text": "Whether the topics are covered as per the plan.",
        "has_comments": False,
        "options": [
            {"label": "Completely", "color": "#16a34a", "bg": "#dcfce7", "text_color": "#166534"},
            {"label": "Mostly", "color": "#22c55e", "bg": "#ecfdf5", "text_color": "#15803d"},
            {"label": "Partially", "color": "#eab308", "bg": "#fef9c3", "text_color": "#854d0e"},
            {"label": "Slightly", "color": "#f97316", "bg": "#ffedd5", "text_color": "#9a3412"},
            {"label": "Not at all", "color": "#dc2626", "bg": "#fee2e2", "text_color": "#991b1b"},
        ],
    },
    {
        "id": 2,
        "text": "Understanding of the knowledge of the resource person.",
        "has_comments": False,
        "options": [
            {"label": "Excellent", "color": "#16a34a", "bg": "#dcfce7", "text_color": "#166534"},
            {"label": "Very Good", "color": "#22c55e", "bg": "#ecfdf5", "text_color": "#15803d"},
            {"label": "Good", "color": "#eab308", "bg": "#fef9c3", "text_color": "#854d0e"},
            {"label": "Satisfactory", "color": "#f97316", "bg": "#ffedd5", "text_color": "#9a3412"},
            {"label": "Needs Improvement", "color": "#dc2626", "bg": "#fee2e2", "text_color": "#991b1b"},
        ],
    },
    {
        "id": 3,
        "text": "The topics covered both in theory and hands-on are helpful.",
        "has_comments": False,
        "options": [
            {"label": "Strongly Agree", "color": "#16a34a", "bg": "#dcfce7", "text_color": "#166534"},
            {"label": "Agree", "color": "#22c55e", "bg": "#ecfdf5", "text_color": "#15803d"},
            {"label": "Neutral", "color": "#eab308", "bg": "#fef9c3", "text_color": "#854d0e"},
            {"label": "Disagree", "color": "#f97316", "bg": "#ffedd5", "text_color": "#9a3412"},
            {"label": "Strongly Disagree", "color": "#dc2626", "bg": "#fee2e2", "text_color": "#991b1b"},
        ],
    },
    {
        "id": 4,
        "text": "The topics are supportive of the examination.",
        "has_comments": False,
        "options": [
            {"label": "Extremely Helpful", "color": "#16a34a", "bg": "#dcfce7", "text_color": "#166534"},
            {"label": "Very Helpful", "color": "#22c55e", "bg": "#ecfdf5", "text_color": "#15803d"},
            {"label": "Moderately Helpful", "color": "#eab308", "bg": "#fef9c3", "text_color": "#854d0e"},
            {"label": "Slightly Helpful", "color": "#f97316", "bg": "#ffedd5", "text_color": "#9a3412"},
            {"label": "Not Helpful", "color": "#dc2626", "bg": "#fee2e2", "text_color": "#991b1b"},
        ],
    },
    {
        "id": 5,
        "text": "We need specific training on a particular topic further.",
        "has_comments": True,
        "options": [
            {"label": "Yes", "color": "#2563eb", "bg": "#dbeafe", "text_color": "#1e40af"},
            {"label": "No", "color": "#16a34a", "bg": "#dcfce7", "text_color": "#166534"},
            {"label": "Maybe", "color": "#eab308", "bg": "#fef9c3", "text_color": "#854d0e"},
        ],
    },
]

OPTION_STYLES = {
    opt["label"]: opt
    for q in QUESTIONS
    for opt in q["options"]
}
# Fallback style for any legacy responses preserved during migration
LEGACY_OPTION_STYLE = {
    "Good": {"color": "#16a34a", "bg": "#dcfce7", "text_color": "#166534"},
    "Average": {"color": "#eab308", "bg": "#fef9c3", "text_color": "#854d0e"},
    "Bad": {"color": "#dc2626", "bg": "#fee2e2", "text_color": "#991b1b"},
}


def get_valid_options(question_id):
    for q in QUESTIONS:
        if q["id"] == question_id:
            return [opt["label"] for opt in q["options"]]
    return []


def get_option_style(response_label):
    if response_label in OPTION_STYLES:
        return OPTION_STYLES[response_label]
    return LEGACY_OPTION_STYLE.get(
        response_label,
        {"color": "#64748b", "bg": "#f1f5f9", "text_color": "#334155"},
    )


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
    DATABASE_PATH = os.environ.get(
        "DATABASE_PATH", os.path.join(BASE_DIR, "feedback.db")
    )
    DEFAULT_ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
    DEFAULT_ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")
