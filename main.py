"""
EndSemRadar - exam clash & revision-risk planner (CLI).

Run:  python main.py          (add --fast to skip the start-up animation)

main.py only handles menus and user input. The thinking lives in:
    storage.py    CSV files          risk.py       risk score
    scheduler.py  plan + warnings    report.py     formatted output
    ui.py         colours, tables    helpers.py    dates + small functions
"""
import copy
import sys

import qr_tools
import report
import storage
import ui
from helpers import fmt_date, fmt_short, get_today
from risk import calculate_risks
from scheduler import build_plan, make_alerts


# ====================================================================== shared helpers

def analyse(state):
    """Everything the screens need, calculated fresh each time."""
    today = get_today()
    rows = calculate_risks(state["subjects"], state["topics"], today)
    return today, rows


def save(state):
    try:
        storage.save_all(state)
        return True
    except OSError as e:
        print(ui.err(f"Could not save ({e.strerror or e}). Is the CSV open in Excel? Close it and retry."))
        return False


def subject_by_name(state, name):
    return next((s for s in state["subjects"] if s["name"] == name), None)


def topics_of(state, name):
    return [t for t in state["topics"] if t["subject"] == name]


def pick_subject(state, text="Choose a subject", need_topics=False, need_pending=False, no_topics=False):
    subs = sorted(state["subjects"], key=lambda s: s["exam_date"])
    if no_topics:
        subs = [s for s in subs if not topics_of(state, s["name"])]
    if need_topics:
        subs = [s for s in subs if topics_of(state, s["name"])]
    if need_pending:
        subs = [s for s in subs if any(not t["done"] for t in topics_of(state, s["name"]))]
    if not subs:
        print(ui.warn("Nothing to choose from yet."))
        ui.pause()
        return None
    labels = []
    for s in subs:
        ts = topics_of(state, s["name"])
        progress = f"{sum(t['done'] for t in ts)}/{len(ts)} topics done" if ts else \
            f"no topics · {s.get('covered', 0)}% covered · conf {s.get('confidence', 3)}/5"
        labels.append(ui.pad(ui.short(s["name"], 26), 26) + ui.paint(f"{fmt_short(s['exam_date'])}  ·  {progress}", "grey"))
    idx = ui.choose(text, labels)
    return None if idx is None else subs[idx]


def pick_topic(state, subject, text="Choose a topic", only_pending=False):
    ts = [t for t in topics_of(state, subject) if not (only_pending and t["done"])]
    if not ts:
        print(ui.warn("No topics available."))
        ui.pause()
        return None
    labels = [ui.pad(ui.short(t["topic"], 30), 30) + ui.dots(t["confidence"]) for t in ts]
    idx = ui.choose(text, labels)
    return None if idx is None else ts[idx]


def name_validator(state, current=None):
    def check(text):
        if len(text) > 30:
            return "Keep the name under 30 characters."
        for s in state["subjects"]:
            if s["name"].lower() == text.lower() and s["name"] != current:
                return "A subject with that name already exists."
        return None
    return check


# ====================================================================== home

MENU_LEFT = [("ANALYSE", None), ("1", "Risk ranking"), ("2", "Today's study plan"), ("3", "Alerts & warnings"),
             ("4", "Exam timetable & gaps"), ("5", "Weak topics"), ("", None),
             ("TRACK", None), ("6", "Mark topics done"), ("7", "Progress & readiness"), ("8", "What-if lab")]
MENU_RIGHT = [("MANAGE", None), ("9", "Subjects & deadlines"), ("10", "Topics & confidence"), ("11", "Settings"),
              ("12", "Export reports"), ("13", "Data tools & demo"), ("14", "QR codes (plan & repo)"),
              ("", None), ("", None), ("", None), ("0", "Exit")]


def menu_lines(alert_count):
    def render(items):
        out = []
        for key, label in items:
            if label is None:
                out.append(ui.paint(key, "bold", "bmagenta") if key else "")
            else:
                extra = ui.paint(f"  ({alert_count})", "bred") if key == "3" and alert_count else ""
                out.append(" " + ui.paint(f"{key:>2}", "bcyan", "bold") + "  " + label + extra)
        return out

    left, right = render(MENU_LEFT), render(MENU_RIGHT)
    return ui.box("MENU", [ui.pad(l, 38) + r for l, r in zip(left, right)], color="bmagenta",
                  title_style=("bold", "bwhite"))


def show_home(state):
    ui.clear()
    today, rows = analyse(state)
    alerts = make_alerts(state, rows, today)
    log = storage.load_log()
    upcoming = [r for r in rows if r["days_left"] >= 0]
    right = ""
    if upcoming:
        nxt = min(upcoming, key=lambda r: r["days_left"])
        right = f"next exam {'today' if nxt['days_left'] == 0 else 'in ' + str(nxt['days_left']) + 'd'}  ▸"
    ui.say(ui.banner(fmt_date(today), right), indent=2)
    print()
    if not state["subjects"]:
        ui.say(ui.box("WELCOME", ["No subjects yet. Two ways to start:",
                                  "  • option 9  - add your subjects and exam dates",
                                  "  • option 13 - load demo data to explore"], color="byellow"))
    else:
        ui.say(report.glance_lines(state, rows, alerts, log, today))
    print()
    ui.say(menu_lines(sum(1 for a in alerts if a["level"] != "info")))
    print()


# ====================================================================== analyse screens

def screen_ranking(state):
    while True:
        ui.clear()
        today, rows = analyse(state)
        ui.say(ui.heading("Risk ranking", "Most in danger first. Risk = remaining topics + low confidence + closeness + credits"))
        ui.say(report.ranking_lines(rows))
        if not rows:
            return ui.pause()
        print()
        raw = ui.ask_text("Rank no. = why  ·  ? = how risk works  ·  Enter or b = back", allow_empty=True)
        if not raw:
            return
        if raw == "?":
            print()
            ui.say(report.method_lines())
            ui.pause()
        elif raw.isdigit() and 1 <= int(raw) <= len(rows):
            print()
            ui.say(report.breakdown_lines(rows[int(raw) - 1]))
            ui.pause()
        else:
            print(ui.err("Pick a rank from the table."))
            ui.pause()


def build_today_plan(state):
    today, rows = analyse(state)
    log = storage.load_log()
    last_done = max([e["date"] for e in log], default=None)
    plan = build_plan(state, rows, storage.load_plan_log(), last_done, today)
    return today, rows, plan, make_alerts(state, rows, today)


def save_plan_files(state, today, rows, plan, alerts):
    plan_path = report.save_report(f"daily_plan_{today.isoformat()}.txt", report.plan_lines(plan, alerts))
    storage.record_plan(today, plan["total_hours"])
    return plan_path


def screen_plan(state):
    ui.clear()
    if not state["subjects"]:
        print(ui.warn("Add subjects first (option 9)."))
        return ui.pause()
    today, rows, plan, alerts = build_today_plan(state)
    ui.say(report.plan_lines(plan, alerts))
    print()
    raw = ui.ask_text("[S] save printable plan  ·  [Q] QR for your phone  ·  Enter or b = back", allow_empty=True)
    if raw and raw.lower() in ("s", "save"):
        path = save_plan_files(state, today, rows, plan, alerts)
        print(ui.ok(f"Saved to {path}"))
        ui.pause()
    elif raw and raw.lower() in ("q", "qr"):
        show_qr(f"Today's plan - {fmt_date(today)}", qr_tools.plan_text(plan), f"plan_qr_{today.isoformat()}.png",
                "Scan it with your phone camera: the plan appears as plain text.", empty=not plan["rows"])


def screen_alerts(state):
    ui.clear()
    today, rows = analyse(state)
    alerts = make_alerts(state, rows, today)
    ui.say(ui.heading("Alerts & warnings", "Early warnings so no paper is left to the last minute"))
    ui.say(report.alert_lines(alerts))
    ui.pause()


def screen_timetable(state):
    ui.clear()
    today, rows = analyse(state)
    ui.say(ui.heading("Exam timetable & gaps", "Short gaps between papers are flagged and get extra risk"))
    ui.say(report.timetable_lines(rows, today))
    ui.pause()


def screen_weak(state):
    ui.clear()
    today, rows = analyse(state)
    ui.say(ui.heading("Weak topics", "Topics you rated 1-2 and have not finished"))
    ui.say(report.weak_lines(state, rows))
    ui.pause()


# ====================================================================== track screens

def screen_mark(state):
    while True:
        ui.clear()
        ui.say(ui.heading("Mark topics done", "Tick off what you finished - tomorrow's plan adapts automatically"))
        if any(not topics_of(state, s["name"]) for s in state["subjects"]):
            print(ui.info("Subjects without topics are updated under option 9 > Rate subjects."))
        sub = pick_subject(state, "Which subject did you study?", need_topics=True)
        if not sub:
            return
        while True:
            ui.clear()
            ts = topics_of(state, sub["name"])
            ui.say(ui.heading(sub["name"], f"{sum(t['done'] for t in ts)}/{len(ts)} done"))
            for i, t in enumerate(ts, start=1):
                box_ = ui.paint("✔", "bgreen") if t["done"] else ui.paint("☐", "grey")
                text = ui.paint(t["topic"], "grey") if t["done"] else t["topic"]
                print("   " + ui.paint(f"{i:>2}", "bcyan") + f"  {box_}  " + ui.pad(ui.short(text, 32), 32) + ui.dots(t["confidence"]))
            print()
            raw = ui.ask_text("Numbers to toggle (1,3 / 2-4 / all)  ·  Enter or b = finish", allow_empty=True)
            if not raw:
                break
            picked = ui.parse_selection(raw, len(ts))
            if picked is None:
                print(ui.err("Use numbers from the list, e.g. 1,3 or 2-4."))
                ui.pause()
                continue
            today = get_today()
            for n in picked:
                t = ts[n - 1]
                t["done"] = not t["done"]
                if t["done"]:
                    storage.append_log(today, t["subject"], t["topic"])
                else:
                    storage.remove_last_log(t["subject"], t["topic"])
            if save(state):
                done = sum(t["done"] for t in ts)
                print(ui.ok(f"Updated {len(picked)} topic(s). {sub['name']} is now {done}/{len(ts)} done."))
                if done == len(ts):
                    print(ui.ok(ui.paint(f"{sub['name']} is fully covered - spend spare time on revision!", "bgreen")))
            ui.pause()


def screen_progress(state):
    ui.clear()
    today, rows = analyse(state)
    ui.say(ui.heading("Progress, readiness & confidence", "How prepared and how confident you are in each subject"))
    ui.say(report.progress_lines(state, rows, storage.load_log(), today))
    ui.pause()


# ---------------------------------------------------------------------- what-if lab

def screen_whatif(state):
    while True:
        ui.clear()
        ui.say(ui.heading("What-if lab", "Try a change and see the plan react. Nothing is saved unless you say so."))
        choice = ui.choose("What do you want to test?", [
            "Change a topic's confidence", "Change my daily study hours",
            "Move an exam date", "Pretend I finish some topics",
            "Rate a subject overall (confidence / % covered)"])
        if choice is None:
            return
        change = None
        if choice == 0:
            sub = pick_subject(state, "Which subject?", need_topics=True)
            topic = pick_topic(state, sub["name"], "Which topic?") if sub else None
            new = ui.ask_int("New confidence", 1, 5) if topic else None
            if new is not None:
                def change(s, real, sub=sub["name"], topic=topic["topic"], new=new):
                    for t in s["topics"]:
                        if t["subject"] == sub and t["topic"] == topic:
                            t["confidence"] = new
                label = f"{topic['topic']} confidence -> {new}"
        elif choice == 1:
            hours = ui.ask_float("Daily study hours", 0.5, 16, state["settings"]["daily_hours"])
            if hours is not None:
                def change(s, real, hours=hours):
                    s["settings"]["daily_hours"] = hours
                label = f"daily hours -> {hours:g}"
        elif choice == 2:
            sub = pick_subject(state, "Which exam moves?")
            new = ui.ask_date("New exam date", sub["exam_date"], get_today()) if sub else None
            if new:
                def change(s, real, name=sub["name"], new=new):
                    subject_by_name(s, name)["exam_date"] = new
                label = f"{sub['name']} exam -> {fmt_short(new)}"
        elif choice == 4:
            sub = pick_subject(state, "Which subject (only those without topics)?", no_topics=True)
            conf = ui.ask_int("Overall confidence", 1, 5, sub["confidence"]) if sub else None
            covered = ui.ask_int("Syllabus covered (%)", 0, 100, sub["covered"]) if conf else None
            if covered is not None:
                def change(s, real, name=sub["name"], conf=conf, covered=covered):
                    x = subject_by_name(s, name)
                    x["confidence"], x["covered"] = conf, covered
                label = f"{sub['name']}: confidence {conf}/5, {covered}% covered"
        else:
            sub = pick_subject(state, "Which subject?", need_pending=True)
            if sub:
                pend = [t for t in topics_of(state, sub["name"]) if not t["done"]]
                n = ui.ask_int("How many pending topics will you finish", 1, len(pend))
                if n:
                    names = [t["topic"] for t in sorted(pend, key=lambda t: t["confidence"])[:n]]

                    def change(s, real, name=sub["name"], names=names):
                        for t in s["topics"]:
                            if t["subject"] == name and t["topic"] in names and not t["done"]:
                                t["done"] = True
                                if real:
                                    storage.append_log(get_today(), name, t["topic"])
                    label = f"finish {n} topic(s) of {sub['name']} (weakest first)"
        if change is None:
            continue

        sim = copy.deepcopy(state)
        change(sim, False)
        show_comparison(state, sim, label)
        print()
        if ui.confirm("Make this change real and save it?"):
            change(state, True)
            if save(state):
                print(ui.ok("Applied and saved."))
        else:
            print(ui.info("Nothing was changed."))
        ui.pause()


def show_comparison(before, after, label):
    today, rows_b = analyse(before)
    _, rows_a = analyse(after)
    plan_log = storage.load_plan_log()
    plan_b = build_plan(before, rows_b, plan_log, None, today)
    plan_a = build_plan(after, rows_a, plan_log, None, today)
    hours_b = {p["name"]: p["hours"] for p in plan_b["rows"]}
    hours_a = {p["name"]: p["hours"] for p in plan_a["rows"]}
    after_by = {r["name"]: r for r in rows_a}

    data = []
    for rb in rows_b:
        ra = after_by[rb["name"]]
        diff = ra["risk"] - rb["risk"]
        if abs(diff) < 0.0005:
            arrow = ui.paint("  =", "grey")
        elif diff > 0:
            arrow = ui.paint(" ▲", "bred")
        else:
            arrow = ui.paint(" ▼", "bgreen")
        hb, ha = hours_b.get(rb["name"], 0), hours_a.get(rb["name"], 0)
        hcell = f"{hb:g} → {ha:g} h"
        if ha != hb:
            hcell = ui.paint(hcell, "bgreen" if ha < hb else "byellow")
        data.append([ui.short(rb["name"], 22), f"{rb['risk'] * 100:3.0f}% → {ra['risk'] * 100:3.0f}%{arrow}",
                     f"#{rb['rank']} → #{ra['rank']}", hcell])
    print()
    ui.say(ui.box("SCENARIO", [ui.paint(label, "bold")], color="bmagenta"))
    ui.say(ui.table(["Subject", "Risk", "Rank", "Hours today"], data, ["left", "left", "left", "right"], "bmagenta"))


# ====================================================================== manage: subjects

def menu_subjects(state):
    while True:
        ui.clear()
        today, rows = analyse(state)
        ui.say(ui.heading("Subjects & deadlines"))
        if state["subjects"]:
            data = [[ui.short(r["name"], 22), f"{fmt_date(r['exam_date'])}", exam_plain(r), r["credits"],
                     ui.dots(max(1, round(r["conf"]))),
                     f"{r['done']}/{r['total']}" if r["mode"] == "topics" else f"{r['covered']}%"]
                    for r in sorted(rows, key=lambda r: r["exam_date"])]
            ui.say(ui.table(["Subject", "Exam date", "In", "Cr.", "Conf", "Progress"], data,
                            ["left", "left", "left", "right", "left", "right"]))
            print(ui.paint("  Conf/Progress come from topics if a subject has them, else from your overall rating.", "grey"))
        else:
            print(ui.info("No subjects yet."))
        print()
        choice = ui.choose("What would you like to do?", [
            "Add a subject", "Edit name / deadline / credits / ratings", "Delete a subject",
            "Rate subjects without topics (confidence & % covered)"])
        if choice is None:
            return
        {0: add_subject, 1: edit_subject, 2: delete_subject, 3: rate_subjects}[choice](state)


def exam_plain(r):
    dl = r["days_left"]
    return "over" if dl < 0 else "today" if dl == 0 else f"{dl}d"


def add_subject(state):
    print()
    name = ui.ask_text("Subject name", validator=name_validator(state))
    if name is None:
        return
    exam = ui.ask_date("Exam date", today=get_today())
    if exam is None:
        return
    credits = ui.ask_int("Credits", 1, 10, 3)
    if credits is None:
        return
    print(ui.info("Rate the whole subject. It is used when you do not add topics."))
    conf = ui.ask_int("Overall confidence (1 = lost, 5 = confident)", 1, 5, 3)
    if conf is None:
        return
    covered = ui.ask_int("Syllabus covered so far (%)", 0, 100, 0)
    if covered is None:
        return
    state["subjects"].append({"name": name, "exam_date": exam, "credits": credits,
                              "confidence": conf, "covered": covered})
    if save(state):
        print(ui.ok(f"Added {name} - exam on {fmt_date(exam)}."))
    if ui.confirm("Add its topics now? (optional - skip to track this subject as a whole)", default=False):
        add_topics(state, name)
    else:
        ui.pause()


def edit_subject(state):
    sub = pick_subject(state, "Which subject?")
    if not sub:
        return
    what = ui.choose("What to change?", ["Name", "Exam date", "Credits", "Overall confidence", "Syllabus covered (%)"])
    if what is None:
        return
    if what == 0:
        new = ui.ask_text("New name", sub["name"], validator=name_validator(state, sub["name"]))
        if new and new != sub["name"]:
            storage.rename_subject(state, sub["name"], new)
    elif what == 1:
        new = ui.ask_date("New exam date", sub["exam_date"], get_today())
        if new:
            sub["exam_date"] = new
    elif what == 2:
        new = ui.ask_int("New credits", 1, 10, sub["credits"])
        if new:
            sub["credits"] = new
    elif what == 3:
        new = ui.ask_int("Overall confidence", 1, 5, sub["confidence"])
        if new:
            sub["confidence"] = new
    else:
        new = ui.ask_int("Syllabus covered (%)", 0, 100, sub["covered"])
        if new is not None:
            sub["covered"] = new
    if what >= 3 and topics_of(state, sub["name"]):
        print(ui.info("This subject has topics, so its risk uses the topic ratings. This rating applies if you remove them."))
    if save(state):
        print(ui.ok("Subject updated."))
    ui.pause()


def rate_subjects(state):
    """Quick-rate every subject that has no topics (the 'overall confidence' mode)."""
    subs = [s for s in sorted(state["subjects"], key=lambda s: s["exam_date"]) if not topics_of(state, s["name"])]
    if not subs:
        print(ui.info("Every subject already has topics. Subjects without topics are rated here."))
        return ui.pause()
    print(ui.info("Enter keeps the current value. 'b' stops."))
    for s in subs:
        print("\n  " + ui.paint(s["name"], "bold") + ui.paint(f"  (exam {fmt_short(s['exam_date'])})", "grey"))
        conf = ui.ask_int("  Overall confidence", 1, 5, s["confidence"])
        if conf is None:
            break
        covered = ui.ask_int("  Syllabus covered (%)", 0, 100, s["covered"])
        if covered is None:
            break
        s["confidence"], s["covered"] = conf, covered
    if save(state):
        print(ui.ok("Ratings saved."))
    ui.pause()


def delete_subject(state):
    sub = pick_subject(state, "Which subject to delete?")
    if not sub:
        return
    n = len(topics_of(state, sub["name"]))
    if ui.confirm(f"Delete {sub['name']} and its {n} topic(s)? This cannot be undone."):
        storage.delete_subject(state, sub["name"])
        if save(state):
            print(ui.ok("Deleted."))
    ui.pause()


# ====================================================================== manage: topics

def menu_topics(state):
    while True:
        ui.clear()
        ui.say(ui.heading("Topics & confidence", "Rate each topic 1 (lost) to 5 (confident)"))
        sub = pick_subject(state, "Which subject?")
        if not sub:
            return
        topics_screen(state, sub["name"])


def topics_screen(state, name):
    while True:
        ui.clear()
        ts = topics_of(state, name)
        ui.say(ui.heading(name))
        if ts:
            data = [[i, ui.short(t["topic"], 32), ui.dots(t["confidence"]),
                     ui.paint("✔ done", "bgreen") if t["done"] else ui.paint("pending", "byellow")]
                    for i, t in enumerate(ts, start=1)]
            ui.say(ui.table(["#", "Topic", "Confidence", "Status"], data, ["right", "left", "left", "left"]))
        else:
            print(ui.info("No topics yet - this subject is tracked by its overall rating until you add some."))
        print()
        choice = ui.choose("Action", ["Add topics (type several, separated by commas)",
                                      "Quick-rate pending topics one by one",
                                      "Change confidence of chosen topics", "Rename a topic", "Delete a topic"])
        if choice is None:
            return
        if choice == 0:
            add_topics(state, name)
        elif choice == 1:
            quick_rate(state, name)
        elif choice == 2:
            rate_chosen(state, name, ts)
        elif choice == 3:
            rename_topic(state, name)
        else:
            delete_topic(state, name)


def add_topics(state, name):
    raw = ui.ask_text("Topics (comma separated)")
    if raw is None:
        return
    conf = ui.ask_int("Starting confidence for these", 1, 5, 3)
    if conf is None:
        return
    have = {t["topic"].lower() for t in topics_of(state, name)}
    added = 0
    for item in [x.strip() for x in raw.split(",") if x.strip()]:
        if item.lower() in have:
            print(ui.warn(f"'{item}' already exists - skipped."))
            continue
        state["topics"].append({"subject": name, "topic": item[:40], "confidence": conf, "done": False})
        have.add(item.lower())
        added += 1
    if save(state):
        print(ui.ok(f"Added {added} topic(s) to {name}."))
    ui.pause()


def quick_rate(state, name):
    pending = [t for t in topics_of(state, name) if not t["done"]]
    if not pending:
        print(ui.info("No pending topics to rate."))
        return ui.pause()
    print(ui.info("Enter keeps the current rating. 'b' stops."))
    for t in pending:
        new = ui.ask_int(ui.short(t["topic"], 30), 1, 5, t["confidence"])
        if new is None:
            break
        t["confidence"] = new
    if save(state):
        print(ui.ok("Ratings saved."))
    ui.pause()


def rate_chosen(state, name, ts):
    if not ts:
        return
    raw = ui.ask_text("Which topics (1,3 / 2-4 / all)")
    picked = ui.parse_selection(raw, len(ts)) if raw else None
    if not picked:
        if raw:
            print(ui.err("Use numbers from the table."))
            ui.pause()
        return
    new = ui.ask_int("New confidence", 1, 5)
    if new is None:
        return
    for n in picked:
        ts[n - 1]["confidence"] = new
    if save(state):
        print(ui.ok(f"Updated {len(picked)} topic(s)."))
    ui.pause()


def rename_topic(state, name):
    t = pick_topic(state, name, "Which topic?")
    if not t:
        return
    new = ui.ask_text("New name", t["topic"])
    if new and new != t["topic"]:
        storage.rename_topic(state, name, t["topic"], new[:40])
        if save(state):
            print(ui.ok("Renamed."))
        ui.pause()


def delete_topic(state, name):
    t = pick_topic(state, name, "Which topic to delete?")
    if t and ui.confirm(f"Delete '{t['topic']}'?"):
        storage.delete_topic(state, name, t["topic"])
        if save(state):
            print(ui.ok("Deleted."))
        ui.pause()


# ====================================================================== QR codes

def show_qr(title, text, png_name, hint, empty=False):
    """Draw a QR in the terminal and save it as a PNG. Never crashes if the qrcode package is missing."""
    ui.clear()
    ui.say(ui.heading(title, hint))
    if empty:
        print(ui.info("There is nothing to put in a QR code yet (no plan for today)."))
        return ui.pause()
    ui.say(ui.box("WHAT THE QR CONTAINS", text.split("\n"), color="bmagenta"))
    print()
    try:
        matrix = qr_tools.make_matrix(text)
    except qr_tools.QRUnavailable as e:
        print(ui.warn(str(e)))
        print(ui.info("Everything else still works - the text above is what the QR would hold."))
        return ui.pause()
    except Exception as e:                      # e.g. text too long for any QR code
        print(ui.err(f"Could not build the QR code ({e})."))
        return ui.pause()
    for line in qr_tools.terminal_lines(matrix, ui.USE_COLOR):
        print(line)
    print()
    if not ui.USE_COLOR:
        print(ui.info("Colours are off, so the QR assumes a dark terminal."))
    try:
        path = qr_tools.save_png(matrix, f"{storage.REPORT_DIR}/{png_name}")
        print(ui.ok(f"Printable PNG saved to {path}"))
    except OSError as e:
        print(ui.err(f"Could not save the PNG ({e.strerror or e})."))
    print(ui.info("If it will not scan, zoom the terminal out a little or open the PNG."))
    ui.pause()


def screen_qr(state):
    while True:
        ui.clear()
        ui.say(ui.heading("QR codes", "Scan with your phone camera"))
        choice = ui.choose("Which QR code?", ["Today's plan on my phone", "Project repository (GitHub)"])
        if choice is None:
            return
        if choice == 1:
            show_qr("Project repository", qr_tools.REPO_URL, "repo_qr.png", "Opens the EndSemRadar code on GitHub.")
            continue
        if not state["subjects"]:
            print(ui.warn("Add subjects first (option 9)."))
            ui.pause()
            continue
        today, rows, plan, alerts = build_today_plan(state)
        show_qr(f"Today's plan - {fmt_date(today)}", qr_tools.plan_text(plan), f"plan_qr_{today.isoformat()}.png",
                "Scan it: the plan appears as plain text on your phone.", empty=not plan["rows"])


# ====================================================================== settings / export / data

SETTING_INFO = [("daily_hours", "Daily study hours", "hours you can study each day", False),
                ("hours_per_topic", "Hours per topic", "average time one topic needs", False),
                ("max_share", "Max share per subject (%)", "burnout rule: cap on one subject per day", False)]


def screen_settings(state):
    while True:
        ui.clear()
        cfg = state["settings"]
        ui.say(ui.heading("Settings", "These drive the plan and the warnings"))
        data = [[i, label, ui.paint(f"{cfg[key]:g}", "bold"), ui.paint(note, "grey")]
                for i, (key, label, note, _) in enumerate(SETTING_INFO, start=1)]
        ui.say(ui.table(["#", "Setting", "Value", "Meaning"], data, ["right", "left", "right", "left"]))
        print()
        idx = ui.ask_int("Setting to change", 1, len(SETTING_INFO))
        if idx is None:
            return
        key, label = SETTING_INFO[idx - 1][:2]
        lo, hi = storage.SETTING_LIMITS[key]
        value = ui.ask_float(label, lo, hi, cfg[key])
        if value is not None:
            cfg[key] = value
            if save(state):
                print(ui.ok("Saved."))
            ui.pause()


def screen_export(state):
    ui.clear()
    ui.say(ui.heading("Export reports", "Printable text files saved in the reports/ folder"))
    if not state["subjects"]:
        print(ui.warn("Nothing to export yet."))
        return ui.pause()
    today, rows, plan, alerts = build_today_plan(state)
    p1 = save_plan_files(state, today, rows, plan, alerts)
    log = storage.load_log()
    lines = ui.heading(f"EndSemRadar progress report - {fmt_date(today)}") + ui.heading("Risk ranking") + \
        report.ranking_lines(rows) + ui.heading("Alerts") + report.alert_lines(alerts) + \
        ui.heading("Progress") + report.progress_lines(state, rows, log, today)
    p2 = report.save_report(f"progress_report_{today.isoformat()}.txt", lines)
    print(ui.ok("Today's plan    -> " + p1))
    print(ui.ok("Progress report -> " + p2))
    ui.pause()


def screen_data(state):
    while True:
        ui.clear()
        ui.say(ui.heading("Data tools"))
        choice = ui.choose("Choose", ["Load demo data (replaces everything)", "Reload files from disk",
                                      "Erase all data", "Where are my files?"])
        if choice is None:
            return
        if choice == 0:
            if ui.confirm("This replaces your current subjects and topics. Continue?"):
                state.update(storage.demo_state(get_today()))
                storage.save_log(storage.demo_log(state, get_today()))
                if save(state):
                    print(ui.ok("Demo data loaded - try options 1, 2 and 8."))
        elif choice == 1:
            fresh, problems = storage.load_all()
            state.update(fresh)
            print(ui.ok(f"Reloaded {len(fresh['subjects'])} subject(s), {len(fresh['topics'])} topic(s)."))
            for p in problems:
                print(ui.warn(p))
        elif choice == 2:
            if ui.ask_text("Type DELETE to erase everything (b = cancel)", allow_empty=True) == "DELETE":
                storage.clear_everything(state)
                print(ui.ok("All data erased."))
            else:
                print(ui.info("Cancelled."))
        else:
            print(ui.info("Data    : " + storage.DATA_DIR))
            print(ui.info("Reports : " + storage.REPORT_DIR))
        ui.pause()


# ====================================================================== main loop

HANDLERS = {"1": screen_ranking, "2": screen_plan, "3": screen_alerts, "4": screen_timetable, "5": screen_weak,
            "6": screen_mark, "7": screen_progress, "8": screen_whatif, "9": menu_subjects,
            "10": menu_topics, "11": screen_settings, "12": screen_export, "13": screen_data,
            "14": screen_qr}


def goodbye(state):
    today, rows = analyse(state)
    upcoming = [r for r in rows if r["days_left"] >= 0]
    print()
    msg = "Good luck for your exams!"
    if upcoming:
        nxt = min(upcoming, key=lambda r: r["days_left"])
        msg = f"{nxt['name']} is next ({exam_plain(nxt)}). Go get it!"
    ui.say(ui.box("SEE YOU", [ui.paint(msg, "bold")], color="bgreen"))
    print()


def main():
    storage.ensure_dirs()
    state, problems = storage.load_all()
    if "--fast" not in sys.argv:
        ui.boot_animation()
    if problems:
        ui.say(ui.box("DATA WARNINGS", [ui.paint(p, "byellow") for p in problems[:8]] +
                      ([f"... and {len(problems) - 8} more"] if len(problems) > 8 else []), color="byellow"))
        ui.pause()
    try:
        while True:
            show_home(state)
            choice = ui.prompt("Choose an option [0-14]  (0 = exit):").lower()
            if choice in ("0", "q", "exit", "quit"):
                break
            handler = HANDLERS.get(choice)
            if handler:
                handler(state)
            elif choice:
                print(ui.err("Please pick a number from the menu."))
                ui.pause()
    except (KeyboardInterrupt, EOFError):
        print()
    goodbye(state)


if __name__ == "__main__":
    main()
