"""
scheduler.py - turns risk scores into a daily plan and warnings.

How the plan works
  1. Budget = your daily study hours (reduced to 60% on a "light day" after 3 heavy days in a row).
  2. Each subject with an exam still ahead gets a share of the budget proportional to risk squared.
  3. No subject may take more than MAX share of the day (burnout rule).
  4. Hours are rounded to half-hours (largest-remainder method so the total is kept).
  5. Inside a subject, the topics you feel least confident about are planned first.
  6. The day before a paper is a BUFFER DAY: revision only, no new topics.
  Missed a day? Nothing breaks - the plan is rebuilt every day from the topics still left.
"""
from datetime import timedelta

from helpers import format_alert, get_today

STEP = 0.5            # plan in half-hour blocks
HEAVY_HOURS = 7       # a day planned above this many hours counts as "heavy"
HEAVY_STREAK = 3      # this many heavy days in a row ...
LIGHT_FACTOR = 0.6    # ... makes the next day lighter
WEAK_LIMIT = 2        # confidence <= this is a "weak" topic
SHARPNESS = 2         # weight = risk ** 2, so really risky subjects get clearly more time
MIN_WEIGHT = 0.02     # so ready subjects still get a little revision time
SUBJECT_FULL_HOURS = 12   # study hours for a whole syllabus when a subject has no topics


def plan_weight(risk):
    return max(risk ** SHARPNESS, MIN_WEIGHT)


def unfinished(r):
    """True if the subject still has anything left to study."""
    return r["left"] > 0 if r["mode"] == "topics" else r["covered"] < 100


def needed_hours(r, cfg):
    if r["mode"] == "subject":
        return (1 - r["covered"] / 100) * SUBJECT_FULL_HOURS
    return r["left"] * cfg["hours_per_topic"]


def pending_text(r):
    if r["mode"] == "subject":
        return f"Only {r['covered']}% of the syllabus is covered."
    return f"{r['left']} topic(s) still pending."


def round_step(hours):
    return round(hours / STEP) * STEP


def is_light_day(plan_log, today, settings):
    for i in range(1, HEAVY_STREAK + 1):
        if plan_log.get(today - timedelta(days=i), 0) <= HEAVY_HOURS:
            return False
    return True


def split_hours(weights, total, max_share=1.0):
    """Share `total` hours between subjects by weight, respecting max_share, in STEP blocks."""
    n = len(weights)
    if n == 0 or total <= 0:
        return [0.0] * n
    s = sum(weights)
    shares = [w / s for w in weights] if s > 0 else [1 / n] * n

    if max_share * n >= 1:                       # the cap is only possible if it can add up to 100%
        for _ in range(10):
            over = [i for i, x in enumerate(shares) if x > max_share + 1e-9]
            if not over:
                break
            excess = sum(shares[i] - max_share for i in over)
            for i in over:
                shares[i] = max_share
            free = [i for i in range(n) if shares[i] < max_share - 1e-9]
            free_sum = sum(shares[i] for i in free)
            if not free or free_sum == 0:
                break
            for i in free:
                shares[i] += excess * shares[i] / free_sum

    units = int(round(total / STEP))
    raw = [x * units for x in shares]
    base = [int(r) for r in raw]
    leftover = units - sum(base)
    for i in sorted(range(n), key=lambda i: raw[i] - base[i], reverse=True)[:max(leftover, 0)]:
        base[i] += 1
    return [b * STEP for b in base]


def build_plan(state, risk_rows, plan_log=None, last_done=None, today=None):
    today = today or get_today()
    cfg = state["settings"]
    light = is_light_day(plan_log or {}, today, cfg)
    total = round_step(cfg["daily_hours"] * (LIGHT_FACTOR if light else 1))

    eligible = []
    for r in risk_rows:
        if r["days_left"] >= 1 and (r["status"] == "active" or (r["status"] == "complete" and r["days_left"] == 1)):
            eligible.append(r)

    weights = [plan_weight(r["risk"]) for r in eligible]
    hours = split_hours(weights, total, cfg["max_share"] / 100)

    rows, skipped = [], []
    for r, h in zip(eligible, hours):
        if h <= 0:
            skipped.append(r["name"])
            continue
        buffer_day = r["days_left"] == 1
        mine = [t for t in state["topics"] if t["subject"] == r["name"]]
        if r["mode"] == "subject":
            pool = []
            mode = "Revision only (buffer day)" if buffer_day else "Whole-syllabus study (no topics added)"
        elif buffer_day:
            pool = sorted([t for t in mine if t["done"]], key=lambda t: t["confidence"]) \
                   or [t for t in mine if not t["done"]]
            mode = "Revision only (buffer day)"
        else:
            pool = sorted([t for t in mine if not t["done"]], key=lambda t: t["confidence"])
            mode = "New topics + revision"
        count = max(1, int(h / cfg["hours_per_topic"] + 0.5))
        picked = [{"topic": t["topic"], "confidence": t["confidence"],
                   "weak": t["confidence"] <= WEAK_LIMIT, "done": t["done"]} for t in pool[:count]]
        rows.append({"name": r["name"], "risk": r["risk"], "label": r["label"], "days_left": r["days_left"],
                     "hours": h, "mode": mode, "buffer": buffer_day, "clash": r["clash"],
                     "topics": picked, "more": max(len(pool) - count, 0),
                     "subject_mode": r["mode"] == "subject", "covered": r["covered"], "conf": r["conf"]})

    rows.sort(key=lambda p: (-p["hours"], -p["risk"]))
    notes = []
    if light:
        notes.append(f"Light day: you studied heavily for {HEAVY_STREAK} days, so today is cut to "
                     f"{int(LIGHT_FACTOR * 100)}% ({total:g} h) to avoid burnout.")
    if last_done is not None and (today - last_done).days >= 2:
        notes.append(f"No progress logged for {(today - last_done).days} days - the plan has been "
                     "rebalanced around what is still left.")
    if skipped:
        notes.append("Not enough hours today for: " + ", ".join(skipped) + ".")
    if not rows:
        notes.append("Nothing to plan: no upcoming exam has unfinished topics.")
    return {"date": today, "total_hours": sum(p["hours"] for p in rows), "budget": total,
            "light": light, "rows": rows, "notes": notes}


def make_alerts(state, risk_rows, today=None):
    """Early warnings. Returns a list of {'level': danger|warn|info, 'text': str}."""
    today = today or get_today()
    cfg = state["settings"]
    alerts = []
    active = [r for r in risk_rows if r["days_left"] >= 1 and r["status"] == "active"]
    weight_sum = sum(plan_weight(r["risk"]) for r in active)

    for r in risk_rows:
        name, dl = r["name"], r["days_left"]
        if dl < 0 and unfinished(r):
            alerts.append({"level": "info", "text": f"{name}: the exam date has passed but the syllabus was not "
                                                    "finished. Update the date if it was postponed."})
        if dl == 0:
            alerts.append({"level": "danger", "text": f"{name} exam is TODAY."})
        if r["status"] == "active" and 1 <= dl <= 3:
            level = "danger" if dl <= 1 else "warn"
            alerts.append({"level": level, "text": f"{format_alert(name, dl)} {pending_text(r)}"})
        if r["status"] == "active" and dl >= 1 and weight_sum > 0:
            share = min(plan_weight(r["risk"]) / weight_sum, cfg["max_share"] / 100)
            available = max(dl - 1, 0) * cfg["daily_hours"] * share
            needed = needed_hours(r, cfg)
            if needed > available + 0.01:
                alerts.append({"level": "warn", "text": f"{name} needs about {needed:.1f} h but only ~{available:.1f} h "
                                                        f"fits at the current plan (short by {needed - available:.1f} h)."})

    upcoming = sorted([r for r in risk_rows if r["days_left"] >= 0], key=lambda r: r["exam_date"])
    for a, b in zip(upcoming, upcoming[1:]):
        gap = (b["exam_date"] - a["exam_date"]).days
        if gap == 0:
            alerts.append({"level": "danger", "text": f"CLASH: {a['name']} and {b['name']} are on the same day."})
        elif gap == 1:
            alerts.append({"level": "warn", "text": f"Back-to-back papers: {a['name']} then {b['name']} the next day."})

    order = {"danger": 0, "warn": 1, "info": 2}
    alerts.sort(key=lambda a: order[a["level"]])
    return alerts
