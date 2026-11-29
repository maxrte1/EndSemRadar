"""
risk.py - the risk score.

For every subject we build four factors, each scaled to 0..1:

    remaining : topics still left / total topics            (no topics? 1 - % of syllabus covered)
    weakness  : how low your confidence is on the topics still left   ((5 - avg confidence) / 4)
                (no topics? your overall subject confidence is used instead)
    urgency   : how close the exam is (1/days, scaled so the nearest exam = 1)
    credits   : credits / highest credits among your subjects

    risk = 0.30*remaining + 0.30*weakness + 0.25*urgency + 0.15*credits
    risk = risk * 1.2   if another exam is 0-1 days away (clash-aware gap)

Change WEIGHTS below to tune the formula (they should add up to 1).
"""
from helpers import days_left as _days_left, get_today, readiness_percent

WEIGHTS = {"remaining": 0.30, "weakness": 0.30, "urgency": 0.25, "credits": 0.15}
LEVELS = [(0.75, "CRITICAL"), (0.55, "HIGH"), (0.35, "MEDIUM"), (0.0, "LOW")]
CLASH_GAP = 1        # exams this many days apart (or fewer) count as a clash
CLASH_BOOST = 1.2


def risk_level(risk):
    for limit, name in LEVELS:
        if risk >= limit:
            return name
    return "LOW"


def calculate_risks(subjects, topics, today=None):
    """Return one dict per subject, sorted from most to least risky."""
    today = today or get_today()
    max_credits = max([s["credits"] for s in subjects], default=1)
    upcoming = [s["exam_date"] for s in subjects if s["exam_date"] >= today]
    rows = []

    for s in subjects:
        mine = [t for t in topics if t["subject"] == s["name"]]
        pending = [t for t in mine if not t["done"]]
        total, left = len(mine), len(pending)
        dl = _days_left(s["exam_date"], today)
        topic_mode = total > 0
        covered = s.get("covered", 0)

        if topic_mode:
            avg_conf = sum(t["confidence"] for t in pending) / left if left else 0.0
            overall_conf = sum(t["confidence"] for t in mine) / total
            readiness = readiness_percent(total - left, total)
            finished = left == 0
        else:                                    # subject-level mode: no topics were added
            avg_conf = overall_conf = float(s.get("confidence", 3))
            readiness = float(covered)
            finished = covered >= 100

        if dl < 0:
            status = "passed"
        elif finished:
            status = "complete"
        else:
            status = "active"

        clash = dl >= 0 and sum(1 for d in upcoming if abs((d - s["exam_date"]).days) <= CLASH_GAP) > 1
        remaining = left / total if topic_mode else 1 - covered / 100
        factors = {
            "remaining": remaining,
            "weakness": min(1.0, max(0.0, (5 - avg_conf) / 4)) if not finished else 0.0,
            "urgency": 1 / max(dl, 1) if status == "active" else 0.0,   # scaled below
            "credits": s["credits"] / max_credits,
        }
        rows.append({
            "name": s["name"], "exam_date": s["exam_date"], "credits": s["credits"],
            "days_left": dl, "total": total, "done": total - left, "left": left,
            "avg_conf": avg_conf, "conf": overall_conf, "covered": covered,
            "mode": "topics" if topic_mode else "subject", "readiness": readiness,
            "status": status, "clash": clash, "factors": factors,
        })

    top_urgency = max([r["factors"]["urgency"] for r in rows], default=0)
    for r in rows:
        f = r["factors"]
        f["urgency"] = f["urgency"] / top_urgency if top_urgency else 0.0
        r["points"] = {k: WEIGHTS[k] * f[k] for k in WEIGHTS}
        raw = sum(r["points"].values()) if r["status"] == "active" else 0.0
        if r["clash"]:
            raw *= CLASH_BOOST
        r["risk"] = min(1.0, raw)
        r["label"] = _label(r)

    rows.sort(key=lambda r: (-r["risk"], r["exam_date"]))
    for i, r in enumerate(rows, start=1):
        r["rank"] = i
    return rows


def _label(r):
    if r["status"] == "passed":
        return "PASSED"
    if r["status"] == "complete":
        return "READY"
    if r["days_left"] == 0:
        return "EXAM TODAY"
    return risk_level(r["risk"])
