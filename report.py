"""
report.py - turns data into nicely formatted lines of text.
The same lines are printed on screen and (with colours stripped) saved to files.
"""
import os
import textwrap
from datetime import timedelta

import ui
from helpers import fmt_date, fmt_short, monday_of
from risk import WEIGHTS, CLASH_BOOST, LEVELS
from storage import REPORT_DIR


def exam_text(r):
    dl = r["days_left"]
    if dl < 0:
        return ui.paint(f"passed {-dl}d ago", "grey")
    if dl == 0:
        return ui.paint("TODAY", "bred", "bold")
    if dl == 1:
        return ui.paint("tomorrow", "bred")
    if dl <= 3:
        return ui.paint(f"in {dl} days", "byellow")
    return f"in {dl} days"


def current_streak(log, today):
    days = {e["date"] for e in log}
    d = today if today in days else today - timedelta(days=1)
    n = 0
    while d in days:
        n += 1
        d -= timedelta(days=1)
    return n


# ------------------------------------------------------------------ dashboard

def glance_lines(state, rows, alerts, log, today):
    lines = []
    live = [r for r in rows if r["days_left"] >= 0] or rows
    pct = (sum(r["readiness"] for r in live) / len(live) / 100) if live else 0
    conf = (sum(r["conf"] for r in live) / len(live)) if live else 0

    upcoming = [r for r in rows if r["days_left"] >= 0]
    if upcoming:
        nxt = min(upcoming, key=lambda r: r["exam_date"])
        lines.append(ui.paint("Next exam      ", "grey") + ui.paint(nxt["name"], "bold") +
                     "  " + exam_text(nxt) + ui.paint(f"  ({fmt_short(nxt['exam_date'])})", "grey"))
    else:
        lines.append(ui.paint("Next exam      ", "grey") + "none scheduled")

    lines.append(ui.paint("Readiness      ", "grey") + ui.bar(pct, 22, "bgreen") + f"  {pct * 100:.0f}%  "
                 + ui.paint(f"(avg of {len(live)} subjects)", "grey"))
    conf_color = "bred" if conf < 2.5 else "byellow" if conf < 3.75 else "bgreen"
    lines.append(ui.paint("Confidence     ", "grey") + ui.bar(conf / 5, 22, conf_color) + f"  {conf:.1f}/5")

    risky = [r for r in rows if r["status"] == "active"]
    if risky:
        top = risky[0]
        lines.append(ui.paint("Most at risk   ", "grey") + ui.paint(ui.short(top["name"], 22), "bold") + "  "
                     + ui.bar(top["risk"], 8, ui.level_color(top["label"])) + f" {top['risk'] * 100:.0f}%  "
                     + ui.level_tag(top["label"]))
    else:
        lines.append(ui.paint("Most at risk   ", "grey") + "nothing pending")

    today_count = sum(1 for e in log if e["date"] == today)
    streak = current_streak(log, today)
    lines.append(ui.paint("Momentum       ", "grey") + f"{today_count} topic(s) done today  ·  "
                 + f"{streak}-day streak")

    danger = sum(1 for a in alerts if a["level"] == "danger")
    warns = sum(1 for a in alerts if a["level"] == "warn")
    if danger or warns:
        lines.append(ui.paint("Alerts         ", "grey") + ui.paint(f"{danger} critical", "bred") + "  ·  "
                     + ui.paint(f"{warns} warnings", "byellow") + ui.paint("   (option 3)", "grey"))
    else:
        lines.append(ui.paint("Alerts         ", "grey") + ui.paint("all clear", "bgreen"))
    return ui.box("TODAY AT A GLANCE", lines, color="bcyan", title_style=("bold", "bwhite"))


# ------------------------------------------------------------------ ranking

def ranking_lines(rows):
    if not rows:
        return [ui.warn("No subjects yet. Add some from the main menu (option 9).")]
    table_rows = []
    for r in rows:
        if r["days_left"] >= 0:
            exam = f"{fmt_short(r['exam_date'])} · {r['days_left']}d"
            if r["days_left"] <= 2:
                exam = ui.paint(exam, "bred")
        else:
            exam = ui.paint(fmt_short(r["exam_date"]) + " · over", "grey")
        if r["clash"]:
            exam += ui.paint(" ⚡", "byellow")
        risk_cell = ui.bar(r["risk"], 6, ui.level_color(r["label"])) + f" {r['risk'] * 100:3.0f}%"
        table_rows.append([ui.paint(str(r["rank"]), "bold"), ui.short(r["name"], 22), exam,
                           (f"{r['left']}/{r['total']}" if r["mode"] == "topics" else f"{100 - r['covered']}%"), risk_cell,
                           ui.paint(r["label"], *ui.LEVEL_STYLE[r["label"]])])
    lines = ui.table(["#", "Subject", "Exam", "Left", "Risk", "Level"], table_rows,
                     ["right", "left", "left", "right", "left", "left"])
    lines.append(ui.paint("  Left = topics left, or % of syllabus left for subjects rated without topics", "grey"))
    lines.append(ui.paint("  ⚡ = clash-aware: another exam is within 1 day (risk x" + f"{CLASH_BOOST:g})", "grey"))
    lines.append("  Levels: " + "  ".join(ui.paint(f"{name} {int(limit * 100)}%+" if limit else f"{name} below", ui.level_color(name))
                                          for limit, name in LEVELS))
    return lines


def method_lines():
    lines = ui.box("HOW THE RISK METER WORKS", [
        "Each subject gets four scores from 0 to 100%:",
        "",
        f"  Topics still left   x {WEIGHTS['remaining']:.2f}   (or % of syllabus left, if no topics)",
        f"  Low confidence      x {WEIGHTS['weakness']:.2f}   (how unsure you are of what is left)",
        f"  Exam closeness      x {WEIGHTS['urgency']:.2f}   (1 / days left; nearest exam = 100%)",
        f"  Credit weight       x {WEIGHTS['credits']:.2f}   (credits / your highest credits)",
        "",
        "Add them up = risk. If another exam is within 1 day, risk x 1.2.",
        "Finished subjects score 0. The result is capped at 100%.",
        "",
        "Meter:  " + "   ".join(ui.paint(f"{n} >= {int(l * 100)}%", ui.level_color(n)) if l else ui.paint(f"{n} < {int(LEVELS[-2][0] * 100)}%", ui.level_color(n))
                               for l, n in LEVELS),
    ], color="bmagenta", title_style=("bold", "bwhite"))
    lines.append(ui.paint("  Study hours are shared out in proportion to risk squared.", "grey"))
    return lines


def breakdown_lines(r):
    names = {"remaining": "Topics still left", "weakness": "Low confidence", "urgency": "Exam closeness",
             "credits": "Credit weight"}
    rows = []
    for k in WEIGHTS:
        rows.append([names[k], ui.bar(r["factors"][k], 10, "bcyan") + f" {r['factors'][k] * 100:3.0f}%",
                     f"x {WEIGHTS[k]:.2f}", f"{r['points'][k]:.3f}"])
    if r["mode"] == "topics":
        summary = (f"{r['left']} of {r['total']} topics left · avg confidence of those: {r['avg_conf']:.1f}/5 · "
                   f"{r['credits']} credits")
    else:
        summary = (f"No topics added: using subject ratings · {r['covered']}% covered · "
                   f"confidence {r['conf']:.0f}/5 · {r['credits']} credits")
    lines = ui.box(f"WHY IS {r['name'].upper()} RANKED #{r['rank']}?", [summary], color="bmagenta")
    lines += ui.table(["Factor", "Value", "Weight", "Points"], rows, ["left", "left", "right", "right"])
    total = sum(r["points"].values())
    if r["clash"]:
        lines.append(f"  Sum {total:.3f}  x {CLASH_BOOST:g} (clash boost)  =  " +
                     ui.paint(f"{r['risk']:.3f}", "bold") + "  (capped at 1.0)")
    else:
        lines.append(f"  Risk score = " + ui.paint(f"{r['risk']:.3f}", "bold") + f"  ->  {ui.level_tag(r['label'])}")
    return lines


# ------------------------------------------------------------------ plan

def plan_lines(plan, alerts):
    lines = ui.heading(f"Daily study plan  ·  {fmt_date(plan['date'])}",
                       f"Budget {plan['budget']:g} h  ·  planned {plan['total_hours']:g} h")
    for note in plan["notes"]:
        lines.append(ui.warn(note))
    if plan["notes"]:
        lines.append("")
    total = plan["total_hours"] or 1
    for i, p in enumerate(plan["rows"], start=1):
        color = ui.level_color(p["label"])
        when = "exam TOMORROW" if p["days_left"] == 1 else f"exam in {p['days_left']} days"
        body = [ui.level_tag(p["label"]) + f"   risk {p['risk'] * 100:.0f}%   ·   {when}" +
                (ui.paint("   ⚡ clash", "byellow") if p["clash"] else ""),
                ui.bar(p["hours"] / total, 20, color) + "  " + ui.paint(f"{p['hours']:g} h", "bold") +
                ui.paint(f"  ·  {p['mode']}", "grey")]
        if p["subject_mode"]:
            body.append("▸ " + ui.pad("Whole syllabus", 30) + " " + ui.dots(round(p["conf"])) +
                        ui.paint(f"  {p['covered']}% covered", "grey"))
        for t in p["topics"]:
            tag = ui.paint("  ⚠ weak", "bred") if t["weak"] and not t["done"] else (
                ui.paint("  ✔ revise", "green") if t["done"] else "")
            body.append("▸ " + ui.pad(ui.short(t["topic"], 30), 30) + " " + ui.dots(t["confidence"]) + tag)
        if p["more"]:
            body.append(ui.paint(f"+ {p['more']} more topic(s) queued for later days", "grey"))
        lines += ui.box(f"{i}. {p['name']}", body, color=color)
    if plan["rows"]:
        lines.append(ui.paint("  Weakest topics come first. Tick them off in option 6 and tomorrow's plan adapts.", "grey"))
    top_alerts = [a for a in alerts if a["level"] != "info"][:3]
    if top_alerts:
        lines.append("")
        lines.append("  " + ui.paint("Heads-up:", "bold"))
        lines += alert_lines(top_alerts)
    return lines


# ------------------------------------------------------------------ alerts

ICONS = {"danger": ("✖", "bred"), "warn": ("⚠", "byellow"), "info": ("ℹ", "bcyan")}


def alert_lines(alerts):
    if not alerts:
        return [ui.ok("No warnings - every paper has enough preparation time.")]
    lines = []
    for a in alerts:
        icon, color = ICONS[a["level"]]
        wrapped = textwrap.wrap(a["text"], ui.WIDTH - 10)
        for i, chunk in enumerate(wrapped):
            lines.append("  " + (ui.paint(icon + " ", color) if i == 0 else "  ") + chunk)
    return lines


# ------------------------------------------------------------------ timetable

def timetable_lines(rows, today):
    upcoming = sorted([r for r in rows if r["days_left"] >= 0], key=lambda r: r["exam_date"])
    if not upcoming:
        return [ui.info("No upcoming exams. Add a subject with a deadline from option 9.")]
    lines = []
    for i, r in enumerate(upcoming):
        when = r["exam_date"].strftime("%a %d %b")
        lines.append("  " + ui.paint(when, "bold") + "   " + ui.pad(ui.short(r["name"], 24), 24) + " " +
                     ui.pad(exam_text(r), 14) + ui.level_tag(r["label"]))
        if i + 1 < len(upcoming):
            gap = (upcoming[i + 1]["exam_date"] - r["exam_date"]).days
            if gap <= 1:
                text, color = f"{gap} day gap  ·  TIGHT", "bred"
            elif gap == 2:
                text, color = f"{gap} day gap  ·  short", "byellow"
            else:
                text, color = f"{gap} day gap", "grey"
            lines.append("  " + ui.paint("            │  " + text, color))
    first, last = upcoming[0], upcoming[-1]
    lines.append("")
    lines.append(ui.paint(f"  Exam window: {first['days_left']} to {last['days_left']} days from today "
                          f"({(last['exam_date'] - first['exam_date']).days + 1} days long).", "grey"))
    return lines


# ------------------------------------------------------------------ weak topics

def weak_lines(state, rows, limit=2):
    by_name = {r["name"]: r for r in rows}
    weak = [t for t in state["topics"] if t["confidence"] <= limit and not t["done"]
            and by_name[t["subject"]]["days_left"] >= 0]
    weak.sort(key=lambda t: (by_name[t["subject"]]["exam_date"], t["confidence"]))
    if not weak:
        return [ui.ok(f"No weak topics (confidence <= {limit}). Nice.")]
    data = [[ui.short(t["subject"], 22), ui.short(t["topic"], 28), ui.dots(t["confidence"]),
             f"{by_name[t['subject']]['days_left']}d"] for t in weak]
    lines = ui.table(["Subject", "Topic", "Confidence", "Exam in"], data, ["left", "left", "left", "right"], "bred")
    lines.append(ui.paint(f"  {len(weak)} weak topic(s). The planner schedules these first.", "grey"))
    return lines


# ------------------------------------------------------------------ progress

def progress_lines(state, rows, log, today):
    lines = []
    if not rows:
        return [ui.warn("No subjects yet.")]
    data = []
    for r in sorted(rows, key=lambda r: r["exam_date"]):
        color = "bgreen" if r["readiness"] >= 70 else "byellow" if r["readiness"] >= 35 else "bred"
        done = f"{r['done']}/{r['total']}" if r["mode"] == "topics" else "n/a"
        data.append([ui.short(r["name"], 22), done,
                     ui.bar(r["readiness"] / 100, 14, color) + f" {r['readiness']:5.1f}%",
                     ui.dots(max(1, round(r["conf"]))) + f" {r['conf']:.1f}"])
    lines += ui.table(["Subject", "Done", "Readiness", "Confidence"], data, ["left", "right", "left", "left"], "bgreen")
    live = [r for r in rows if r["days_left"] >= 0] or rows
    ready = sum(r["readiness"] for r in live) / len(live)
    conf = sum(r["conf"] for r in live) / len(live)
    conf_color = "bred" if conf < 2.5 else "byellow" if conf < 3.75 else "bgreen"
    lines.append(f"  Overall readiness  {ui.bar(ready / 100, 24, 'bgreen')} {ready:.1f}%")
    lines.append(f"  Overall confidence {ui.bar(conf / 5, 24, conf_color)} {conf:.1f}/5")
    lines.append(ui.paint("  Confidence = average of your topic ratings, or your overall rating if a subject has no topics.", "grey"))

    lines += ui.heading("Weekly history", "Topics finished per week")
    this_week = monday_of(today)
    counts = {}
    for e in log:
        counts[monday_of(e["date"])] = counts.get(monday_of(e["date"]), 0) + 1
    weeks = [this_week - timedelta(weeks=i) for i in range(5, -1, -1)]
    peak = max([counts.get(w, 0) for w in weeks] + [1])
    for w in weeks:
        n = counts.get(w, 0)
        mark = ui.paint("  ◂ this week", "bcyan") if w == this_week else ""
        lines.append(f"  Week of {fmt_short(w)}  {ui.bar(n / peak, 22, 'bmagenta')}  {n}{mark}")
    streak = current_streak(log, today)
    lines.append("")
    lines.append(f"  Current streak: {ui.paint(str(streak), 'bold')} day(s)   ·   "
                 f"Total topics logged: {ui.paint(str(len(log)), 'bold')}")
    return lines


# ------------------------------------------------------------------ files

def save_report(filename, lines):
    """Save lines as plain text (colours removed). Returns the file path."""
    os.makedirs(REPORT_DIR, exist_ok=True)
    path = os.path.join(REPORT_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(ui.strip_ansi(l) for l in lines) + "\n")
    return path
