"""
ui.py - everything visual: colours, boxes, tables, bars and safe input helpers.
Pure standard library (ANSI escape codes + box-drawing characters).
Set NO_COLOR=1 to switch colours off.
"""
import os
import re
import sys
import time

WIDTH = 78
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
BACK_WORDS = ("b", "back")


def _enable_color():
    if os.environ.get("NO_COLOR") or not sys.stdout.isatty():
        return False
    if os.name == "nt":
        os.system("")          # switches on ANSI colours in the Windows console
    return True


USE_COLOR = _enable_color()
try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, OSError):
    pass

CODES = {"bold": "1", "dim": "2", "red": "31", "green": "32", "yellow": "33", "blue": "34",
         "magenta": "35", "cyan": "36", "white": "37", "grey": "90", "bred": "91", "bgreen": "92",
         "byellow": "93", "bblue": "94", "bmagenta": "95", "bcyan": "96", "bwhite": "97"}

LEVEL_STYLE = {"CRITICAL": ("bred", "bold"), "HIGH": ("byellow", "bold"), "MEDIUM": ("bcyan",),
               "LOW": ("bgreen",), "READY": ("green",), "NO TOPICS": ("grey",), "PASSED": ("grey",),
               "EXAM TODAY": ("bred", "bold")}


# ------------------------------------------------------------------ text utilities

def paint(text, *styles):
    if not USE_COLOR or not styles:
        return str(text)
    return f"\x1b[{';'.join(CODES[s] for s in styles)}m{text}\x1b[0m"


def strip_ansi(text):
    return ANSI_RE.sub("", text)


def vlen(text):
    return len(strip_ansi(text))


def pad(text, width, align="left"):
    gap = max(width - vlen(text), 0)
    if align == "right":
        return " " * gap + text
    if align == "center":
        return " " * (gap // 2) + text + " " * (gap - gap // 2)
    return text + " " * gap


def fit(text, width):
    if vlen(text) <= width:
        return text
    return strip_ansi(text)[:max(width - 1, 0)] + "…"


def short(text, width):
    return text if len(text) <= width else text[:width - 1] + "…"


# ------------------------------------------------------------------ small visual pieces

def bar(fraction, width=16, color="bcyan"):
    fraction = min(max(fraction, 0.0), 1.0)
    filled = int(round(fraction * width))
    return paint("█" * filled, color) + paint("░" * (width - filled), "grey")


def level_color(label):
    return LEVEL_STYLE.get(label, ("white",))[0]


def level_tag(label):
    return paint("● " + label, *LEVEL_STYLE.get(label, ("white",)))


def dots(conf):
    color = "bred" if conf <= 2 else "byellow" if conf == 3 else "bgreen"
    return paint("●" * conf, color) + paint("○" * (5 - conf), "grey")


def ok(msg):
    return "  " + paint("✔ ", "bgreen") + msg


def warn(msg):
    return "  " + paint("⚠ ", "byellow") + msg


def err(msg):
    return "  " + paint("✖ ", "bred") + msg


def info(msg):
    return "  " + paint("ℹ ", "bcyan") + msg


def heading(title, subtitle=""):
    lines = ["", "  " + paint("━━ ", "bcyan") + paint(title.upper(), "bold", "bwhite") + " " +
             paint("━" * max(WIDTH - 8 - len(title), 4), "bcyan")]
    if subtitle:
        lines.append("  " + paint(subtitle, "grey"))
    lines.append("")
    return lines


def box(title, lines, width=WIDTH, color="cyan", title_style=("bold",)):
    inner = width - 4
    t = f" {title} "
    top = (paint("┌─", color) + paint(t, *title_style) + paint("─" * max(width - 3 - vlen(t), 0) + "┐", color))
    out = [top]
    edge = paint("│", color)
    for line in lines:
        out.append(edge + " " + pad(fit(line, inner), inner) + " " + edge)
    out.append(paint("└" + "─" * (width - 2) + "┘", color))
    return out


def table(headers, rows, aligns=None, color="cyan"):
    cols = len(headers)
    aligns = aligns or ["left"] * cols
    rows = [[str(c) for c in r] for r in rows]
    widths = [max([vlen(headers[i])] + [vlen(r[i]) for r in rows]) for i in range(cols)]

    def rule(left, mid, right):
        return paint(left + mid.join("─" * (w + 2) for w in widths) + right, color)

    sep = paint("│", color)

    def row(cells):
        return sep + sep.join(" " + pad(c, widths[i], aligns[i]) + " " for i, c in enumerate(cells)) + sep

    out = [rule("┌", "┬", "┐"), row([paint(h, "bold") for h in headers]), rule("├", "┼", "┤")]
    out += [row(r) for r in rows]
    out.append(rule("└", "┴", "┘"))
    return out


def banner(left_text, right_text):
    inner = WIDTH - 2
    edge = lambda ch: paint(ch, "bcyan")
    title = (paint(" ◉  ", "bgreen") + paint("E N D S E M   R A D A R", "bold", "bwhite"))
    sub = paint("    Exam-clash & revision-risk planner  ·  2026CSAE100", "grey")
    mid = pad(" " + left_text, inner - vlen(right_text) - 1) + right_text + " "
    return [edge("╔" + "═" * inner + "╗"),
            edge("║") + pad(title, inner) + edge("║"),
            edge("║") + pad(sub, inner) + edge("║"),
            edge("╠" + "═" * inner + "╣"),
            edge("║") + mid + edge("║"),
            edge("╚" + "═" * inner + "╝")]


def say(lines, indent=2):
    if isinstance(lines, str):
        lines = [lines]
    for line in lines:
        print(" " * indent + line if indent and not line.startswith("  ") else line)


def clear():
    if sys.stdout.isatty():
        os.system("cls" if os.name == "nt" else "clear")


def boot_animation():
    if not USE_COLOR:
        return
    for step in ("Loading subjects & topics", "Scanning exam timetable", "Scoring risk", "Warming up the radar"):
        print("  " + paint("▸ ", "bcyan") + step + " ...", end="", flush=True)
        time.sleep(0.22)
        print(paint(" done", "bgreen"))
    time.sleep(0.25)


# ------------------------------------------------------------------ input helpers
# Every ask_* returns None when the user types 'b' / 'back'.

def prompt(text):
    return input("  " + paint("▸ ", "bcyan") + text + " ").strip()


def pause():
    input("\n  " + paint("Press Enter to continue ", "grey"))


def ask_text(text, default=None, allow_empty=False, validator=None):
    hint = paint(f" [{default}]", "grey") if default is not None else ""
    while True:
        raw = prompt(text + hint + paint("  (b = back)", "grey") if not allow_empty else text + hint)
        if raw.lower() in BACK_WORDS:
            return None
        if raw == "":
            if default is not None:
                return default
            if allow_empty:
                return ""
            print(err("Please type something (or 'b' to go back)."))
            continue
        if validator:
            problem = validator(raw)
            if problem:
                print(err(problem))
                continue
        return raw


def ask_number(text, lo, hi, default=None, integer=True, show_back=True):
    hint = paint(f" [{default:g}]" if default is not None else "", "grey")
    back = paint("  b = back", "grey") if show_back else ""
    while True:
        raw = prompt(f"{text} ({lo:g}-{hi:g}){hint}{back}")
        if raw.lower() in BACK_WORDS:
            return None
        if raw == "" and default is not None:
            return default
        try:
            value = int(raw) if integer else float(raw)
        except ValueError:
            print(err("Please enter a number."))
            continue
        if not lo <= value <= hi:
            print(err(f"Value must be between {lo:g} and {hi:g}."))
            continue
        return value


def ask_int(text, lo, hi, default=None, show_back=True):
    return ask_number(text, lo, hi, default, integer=True, show_back=show_back)


def ask_float(text, lo, hi, default=None):
    return ask_number(text, lo, hi, default, integer=False)


def ask_date(text, default=None, today=None):
    from helpers import parse_date, fmt_date
    hint = paint(f" [{default.strftime('%d-%m-%Y')}]", "grey") if default else ""
    while True:
        raw = prompt(f"{text}{hint} {paint('(DD-MM-YYYY, b = back)', 'grey')}")
        if raw.lower() in BACK_WORDS:
            return None
        if raw == "" and default:
            return default
        value = parse_date(raw)
        if value is None:
            print(err("Could not read that date. Try 05-12-2026 or 2026-12-05."))
            continue
        if today and value < today:
            print(warn(f"{fmt_date(value)} is in the past."))
            if not confirm("Use it anyway?"):
                continue
        return value


def confirm(text, default=False):
    hint = "[Y/n]" if default else "[y/N]"
    raw = prompt(f"{text} {paint(hint, 'grey')}").lower()
    if raw == "":
        return default
    return raw in ("y", "yes")


def choose(text, labels, start=1):
    """Show a numbered list and return the chosen index (0-based) or None."""
    for i, label in enumerate(labels, start=start):
        print("   " + paint(f"{i:>2}", "bcyan") + "  " + label)
    print("   " + paint(" b", "bcyan") + "  " + paint("Back", "grey"))
    print()
    value = ask_int(text, start, start + len(labels) - 1, show_back=False)
    return None if value is None else value - start


def parse_selection(text, n):
    """'1,3' / '2-4' / 'all' -> sorted list of 1-based numbers, or None if invalid."""
    text = text.replace(" ", "").lower()
    if text == "all":
        return list(range(1, n + 1))
    chosen = set()
    try:
        for part in text.split(","):
            if "-" in part:
                a, b = part.split("-")
                chosen.update(range(int(a), int(b) + 1))
            elif part:
                chosen.add(int(part))
    except ValueError:
        return None
    if not chosen or min(chosen) < 1 or max(chosen) > n:
        return None
    return sorted(chosen)
