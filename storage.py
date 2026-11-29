"""
storage.py - everything that touches the CSV files.

Files (inside ./data):
    subjects.csv      subject, exam_date, credits
    topics.csv        subject, topic, confidence, done
    settings.csv      key, value
    progress_log.csv  date, subject, topic        (one row per topic finished)
    plan_log.csv      date, hours                 (hours planned on days you saved a plan)

Loading is defensive: a bad row is skipped and reported, it never crashes the program.
"""
import csv
import os
from datetime import timedelta

from helpers import parse_date

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
REPORT_DIR = os.path.join(BASE_DIR, "reports")

SUBJECTS_FILE = os.path.join(DATA_DIR, "subjects.csv")
TOPICS_FILE = os.path.join(DATA_DIR, "topics.csv")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.csv")
LOG_FILE = os.path.join(DATA_DIR, "progress_log.csv")
PLAN_LOG_FILE = os.path.join(DATA_DIR, "plan_log.csv")

SUBJECT_HEADER = ["subject", "exam_date", "credits", "confidence", "covered"]
TOPIC_HEADER = ["subject", "topic", "confidence", "done"]
SETTINGS_HEADER = ["key", "value"]
LOG_HEADER = ["date", "subject", "topic"]
PLAN_LOG_HEADER = ["date", "hours"]

DEFAULT_SETTINGS = {"daily_hours": 6.0, "hours_per_topic": 1.5, "max_share": 50.0}
SETTING_LIMITS = {"daily_hours": (0.5, 16), "hours_per_topic": (0.25, 6), "max_share": (30, 100)}


# ---------------------------------------------------------------- low level helpers

def _clean(value):
    return (value or "").strip()


def _read_rows(path):
    """Read a CSV into a list of dicts. Missing/empty file -> empty list."""
    if not os.path.exists(path):
        return []
    try:
        with open(path, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except (OSError, csv.Error, UnicodeDecodeError):
        return []


def _write_rows(path, header, rows):
    """Write atomically (temp file, then replace) so a crash never corrupts data."""
    tmp = path + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    os.replace(tmp, path)


def ensure_dirs():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(REPORT_DIR, exist_ok=True)
    for path, header in ((SUBJECTS_FILE, SUBJECT_HEADER), (TOPICS_FILE, TOPIC_HEADER),
                         (SETTINGS_FILE, SETTINGS_HEADER), (LOG_FILE, LOG_HEADER),
                         (PLAN_LOG_FILE, PLAN_LOG_HEADER)):
        if not os.path.exists(path):
            _write_rows(path, header, [])


# ---------------------------------------------------------------- load / save everything

def load_all():
    """Return (state, problems). state = {'subjects', 'topics', 'settings'}."""
    problems = []
    subjects, seen = [], set()
    for n, row in enumerate(_read_rows(SUBJECTS_FILE), start=2):
        name = _clean(row.get("subject"))
        exam = parse_date(_clean(row.get("exam_date")))
        if not name:
            problems.append(f"subjects.csv line {n}: empty subject name - skipped")
            continue
        if exam is None:
            problems.append(f"subjects.csv line {n}: bad exam date for '{name}' - skipped")
            continue
        try:
            credits = int(_clean(row.get("credits")))
            if not 1 <= credits <= 10:
                raise ValueError
        except ValueError:
            problems.append(f"subjects.csv line {n}: credits for '{name}' must be 1-10 - skipped")
            continue
        if name.lower() in seen:
            problems.append(f"subjects.csv line {n}: duplicate subject '{name}' - skipped")
            continue
        seen.add(name.lower())
        conf, covered = 3, 0                      # subject-level ratings (used when a subject has no topics)
        try:
            conf = int(_clean(row.get("confidence")) or 3)
            if not 1 <= conf <= 5:
                raise ValueError
        except ValueError:
            conf = 3
            problems.append(f"subjects.csv line {n}: confidence for '{name}' must be 1-5 - 3 used")
        try:
            covered = int(float(_clean(row.get("covered")) or 0))
            if not 0 <= covered <= 100:
                raise ValueError
        except ValueError:
            covered = 0
            problems.append(f"subjects.csv line {n}: covered % for '{name}' must be 0-100 - 0 used")
        subjects.append({"name": name, "exam_date": exam, "credits": credits,
                         "confidence": conf, "covered": covered})

    topics, known = [], {s["name"] for s in subjects}
    for n, row in enumerate(_read_rows(TOPICS_FILE), start=2):
        subject, topic = _clean(row.get("subject")), _clean(row.get("topic"))
        if subject not in known:
            problems.append(f"topics.csv line {n}: unknown subject '{subject}' - skipped")
            continue
        if not topic:
            problems.append(f"topics.csv line {n}: empty topic name - skipped")
            continue
        try:
            conf = int(_clean(row.get("confidence")))
            if not 1 <= conf <= 5:
                raise ValueError
        except ValueError:
            problems.append(f"topics.csv line {n}: confidence for '{topic}' must be 1-5 - skipped")
            continue
        done = _clean(row.get("done")).lower() in ("1", "true", "yes", "y")
        topics.append({"subject": subject, "topic": topic, "confidence": conf, "done": done})

    settings = dict(DEFAULT_SETTINGS)
    for row in _read_rows(SETTINGS_FILE):
        key = _clean(row.get("key"))
        if key in settings:
            try:
                value = float(_clean(row.get("value")))
                lo, hi = SETTING_LIMITS[key]
                if not lo <= value <= hi:
                    raise ValueError
                settings[key] = value
            except ValueError:
                problems.append(f"settings.csv: invalid value for '{key}' - default used")

    return {"subjects": subjects, "topics": topics, "settings": settings}, problems


def save_all(state):
    _write_rows(SUBJECTS_FILE, SUBJECT_HEADER,
                [[s["name"], s["exam_date"].isoformat(), s["credits"], s.get("confidence", 3), s.get("covered", 0)]
                 for s in state["subjects"]])
    _write_rows(TOPICS_FILE, TOPIC_HEADER,
                [[t["subject"], t["topic"], t["confidence"], 1 if t["done"] else 0] for t in state["topics"]])
    _write_rows(SETTINGS_FILE, SETTINGS_HEADER, [[k, v] for k, v in state["settings"].items()])


# ---------------------------------------------------------------- progress + plan logs

def load_log():
    entries = []
    for row in _read_rows(LOG_FILE):
        day = parse_date(_clean(row.get("date")))
        if day:
            entries.append({"date": day, "subject": _clean(row.get("subject")), "topic": _clean(row.get("topic"))})
    return entries


def save_log(entries):
    _write_rows(LOG_FILE, LOG_HEADER, [[e["date"].isoformat(), e["subject"], e["topic"]] for e in entries])


def append_log(day, subject, topic):
    entries = load_log()
    entries.append({"date": day, "subject": subject, "topic": topic})
    save_log(entries)


def remove_last_log(subject, topic):
    entries = load_log()
    for i in range(len(entries) - 1, -1, -1):
        if entries[i]["subject"] == subject and entries[i]["topic"] == topic:
            entries.pop(i)
            break
    save_log(entries)


def load_plan_log():
    """{date: planned hours}"""
    result = {}
    for row in _read_rows(PLAN_LOG_FILE):
        day = parse_date(_clean(row.get("date")))
        try:
            hours = float(_clean(row.get("hours")))
        except ValueError:
            continue
        if day:
            result[day] = hours
    return result


def record_plan(day, hours):
    log = load_plan_log()
    log[day] = hours
    _write_rows(PLAN_LOG_FILE, PLAN_LOG_HEADER, [[d.isoformat(), h] for d, h in sorted(log.items())])


# ---------------------------------------------------------------- data operations

def rename_subject(state, old, new):
    for s in state["subjects"]:
        if s["name"] == old:
            s["name"] = new
    for t in state["topics"]:
        if t["subject"] == old:
            t["subject"] = new
    entries = load_log()
    for e in entries:
        if e["subject"] == old:
            e["subject"] = new
    save_log(entries)


def delete_subject(state, name):
    state["subjects"] = [s for s in state["subjects"] if s["name"] != name]
    state["topics"] = [t for t in state["topics"] if t["subject"] != name]
    save_log([e for e in load_log() if e["subject"] != name])


def rename_topic(state, subject, old, new):
    for t in state["topics"]:
        if t["subject"] == subject and t["topic"] == old:
            t["topic"] = new
    entries = load_log()
    for e in entries:
        if e["subject"] == subject and e["topic"] == old:
            e["topic"] = new
    save_log(entries)


def delete_topic(state, subject, topic):
    state["topics"] = [t for t in state["topics"] if not (t["subject"] == subject and t["topic"] == topic)]
    save_log([e for e in load_log() if not (e["subject"] == subject and e["topic"] == topic)])


def clear_everything(state):
    state["subjects"], state["topics"] = [], []
    state["settings"] = dict(DEFAULT_SETTINGS)
    save_all(state)
    save_log([])
    _write_rows(PLAN_LOG_FILE, PLAN_LOG_HEADER, [])


# ---------------------------------------------------------------- demo data

def demo_log(state, today):
    """Spread the demo 'done' topics over the past days so the weekly history has something to show."""
    entries, i = [], 0
    for t in state["topics"]:
        if t["done"]:
            entries.append({"date": today - timedelta(days=(i * 2) % 9 + 1), "subject": t["subject"], "topic": t["topic"]})
            i += 1
    return entries


def demo_state(today):
    """Six sample subjects with exams spread over the next two weeks (includes a clash)."""
    plan = [
        ("Computational Thinking", 3, 4, [("Variables & data types", 4, True), ("Loops & conditions", 4, True),
                                          ("Functions", 3, False), ("Lists & dictionaries", 2, False),
                                          ("File handling", 1, False), ("Modules & datetime", 2, False)]),
        ("Mathematics", 4, 4, [("Limits & continuity", 3, True), ("Differentiation", 2, False),
                               ("Integration", 1, False), ("Matrices", 2, False), ("Series", 3, False)]),
        ("Physics", 8, 3, [("Kinematics", 4, True), ("Laws of motion", 3, True), ("Work & energy", 3, False),
                           ("Waves", 2, False), ("Optics", 4, False)]),
        ("Environmental Studies", 11, 2, [("Ecosystems", 4, True), ("Biodiversity", 4, False),
                                          ("Pollution", 3, False), ("Climate change", 3, False)]),
        ("Communication Skills", 13, 2, []),          # no topics: rated at subject level
        ("Design Thinking", 16, 3, [("Empathy maps", 3, False), ("Ideation", 4, False),
                                    ("Prototyping", 2, False), ("Testing", 2, False)]),
    ]
    subjects, topics = [], []
    subject_level = {"Communication Skills": (2, 30)}      # (confidence, % covered)
    for name, offset, credits, items in plan:
        conf, covered = subject_level.get(name, (3, 0))
        subjects.append({"name": name, "exam_date": today + timedelta(days=offset), "credits": credits,
                         "confidence": conf, "covered": covered})
        for topic, conf, done in items:
            topics.append({"subject": name, "topic": topic, "confidence": conf, "done": done})
    return {"subjects": subjects, "topics": topics, "settings": dict(DEFAULT_SETTINGS)}
