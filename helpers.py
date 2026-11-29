"""
helpers.py - small shared helpers.

Holds the three "small code pieces" from the team briefing:
    days_left(exam_date)             -> Teammate 3
    format_alert(subject, days)      -> Teammate 2
    readiness_percent(done, total)   -> Teammate 1
plus a few date utilities used everywhere.
"""
import os
from datetime import date, datetime, timedelta

DATE_FORMATS = ("%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d")


def get_today():
    """Today's date. Set ENDSEMRADAR_TODAY=YYYY-MM-DD to fake it (handy for demos/tests)."""
    override = os.environ.get("ENDSEMRADAR_TODAY")
    if override:
        try:
            return datetime.strptime(override, "%Y-%m-%d").date()
        except ValueError:
            pass
    return date.today()


# ---- the three teammate functions -------------------------------------------

def days_left(exam_date, today=None):
    """Number of days from today until the exam (negative if it is over)."""
    today = today or get_today()
    return (exam_date - today).days


def format_alert(subject, days):
    """Warning sentence, e.g. 'Physics has only 2 days of prep.'"""
    unit = "day" if days == 1 else "days"
    return f"{subject} has only {days:g} {unit} of prep."


def readiness_percent(done, total):
    """Percentage of topics completed (0 when there are no topics)."""
    if total == 0:
        return 0.0
    return round(done / total * 100, 1)


# ---- date utilities -------------------------------------------------------------

def parse_date(text):
    """Turn user text into a date. Accepts DD-MM-YYYY, DD/MM/YYYY, DD.MM.YYYY, YYYY-MM-DD."""
    text = (text or "").strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def fmt_date(d):
    return d.strftime("%a %d %b %Y")      # Sun 29 Nov 2026


def fmt_short(d):
    return d.strftime("%d %b")            # 29 Nov


def monday_of(d):
    return d - timedelta(days=d.weekday())
