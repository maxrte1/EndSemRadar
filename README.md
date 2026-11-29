<div align="center">

# ◉ EndSemRadar

**An exam-risk radar and daily study planner for the terminal.**
It tells you which paper is in the most danger, what to study today, and warns you *before* a subject is left to the last minute.

![Python](https://img.shields.io/badge/python-3-blue)
![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)
![Tests](https://img.shields.io/badge/tests-31%20passing-brightgreen)
![Storage](https://img.shields.io/badge/storage-CSV-lightgrey)
![No AI/ML](https://img.shields.io/badge/AI%2FML-not%20used-orange)

*Course project for 2026CSAE100 · Computational Thinking and Programming · Bennett University*

</div>

---

## Why this exists

Before end-sems, most students plan by gut feeling: too long on subjects they already like, and a nasty surprise when one paper has only a day of preparation left. A timetable says *when* to study. **EndSemRadar answers the harder question: which subject needs attention first, and how should today's hours be shared?**

Everything is rule-based and explainable. No AI, no black boxes. Every score can be traced back to four numbers you can see on screen.

## Features

**Plan smarter**
- 🎯 **Risk ranking** with a "why is this #1?" breakdown for every subject
- 📅 **Daily study plan** that gives more hours to riskier subjects, weakest topics first
- 🛟 **Buffer day** before every paper (revision only) and **burnout rules** (per-subject cap, lighter day after a heavy streak)
- ⚡ **Clash-aware gaps**: papers with a day or less between them get extra attention
- 🔁 **Self-healing plan**: miss a day and the plan simply rebuilds from what is left

**Stay ahead**
- 🚨 **Early warnings** for low prep time, hour shortfalls, same-day clashes and back-to-back papers
- 🧪 **What-if lab**: change a rating, your study hours or an exam date and see ranks and hours change before committing
- 📈 **Progress tracking**: readiness bars, overall confidence meter, weekly history and streaks

**Easy to use**
- ➕ Add, edit and delete subjects and deadlines; rate topics, or skip topics entirely and rate a subject as a whole
- 📥 **Import topics from a `.txt` file** (one topic per line)
- 🖨️ **Printable reports** and a **QR code** of today's plan for your phone
- 🎨 Colour-coded terminal UI, with `b = back` on every screen

## See it in action

Real output from the program (demo data, 29 Nov 2026):

**Dashboard**
```text
╔════════════════════════════════════════════════════════════════════════════╗
║ ◉  E N D S E M   R A D A R                                                 ║
║    Exam-clash & revision-risk planner  ·  2026CSAE100                      ║
╠════════════════════════════════════════════════════════════════════════════╣
║ Sun 29 Nov 2026                                         next exam in 3d  ▸ ║
╚════════════════════════════════════════════════════════════════════════════╝

┌─ TODAY AT A GLANCE ────────────────────────────────────────────────────────┐
│ Next exam      Computational Thinking  in 3 days  (02 Dec)                 │
│ Readiness      █████░░░░░░░░░░░░░░░░░  25%  (avg of 6 subjects)            │
│ Confidence     ████████████░░░░░░░░░░  2.7/5                               │
│ Most at risk   Computational Thinking  ████████ 99%  ● CRITICAL            │
│ Momentum       0 topic(s) done today  ·  3-day streak                      │
│ Alerts         0 critical  ·  6 warnings   (option 3)                      │
└────────────────────────────────────────────────────────────────────────────┘
```

**Risk ranking**
```text
┌───┬────────────────────────┬───────────────┬──────┬─────────────┬──────────┐
│ # │ Subject                │ Exam          │ Left │ Risk        │ Level    │
├───┼────────────────────────┼───────────────┼──────┼─────────────┼──────────┤
│ 1 │ Computational Thinking │ 02 Dec · 3d ⚡ │  4/6 │ ██████  99% │ CRITICAL │
│ 2 │ Mathematics            │ 03 Dec · 4d ⚡ │  4/5 │ ██████  96% │ CRITICAL │
│ 3 │ Design Thinking        │ 15 Dec · 16d  │  4/4 │ ████░░  63% │ HIGH     │
│ 4 │ Communication Skills   │ 12 Dec · 13d  │  70% │ ███░░░  57% │ HIGH     │
│ 5 │ Physics                │ 07 Dec · 8d   │  3/5 │ ███░░░  54% │ MEDIUM   │
│ 6 │ Environmental Studies  │ 10 Dec · 11d  │  3/4 │ ███░░░  49% │ MEDIUM   │
└───┴────────────────────────┴───────────────┴──────┴─────────────┴──────────┘
```

**Why is it ranked #1?**
```text
┌─ WHY IS COMPUTATIONAL THINKING RANKED #1? ─────────────────────────────────┐
│ 4 of 6 topics left · avg confidence of those: 2.0/5 · 4 credits            │
└────────────────────────────────────────────────────────────────────────────┘
┌───────────────────┬─────────────────┬────────┬────────┐
│ Factor            │ Value           │ Weight │ Points │
├───────────────────┼─────────────────┼────────┼────────┤
│ Topics still left │ ███████░░░  67% │ x 0.30 │  0.200 │
│ Low confidence    │ ████████░░  75% │ x 0.30 │  0.225 │
│ Exam closeness    │ ██████████ 100% │ x 0.25 │  0.250 │
│ Credit weight     │ ██████████ 100% │ x 0.15 │  0.150 │
└───────────────────┴─────────────────┴────────┴────────┘
Sum 0.825  x 1.2 (clash boost)  =  0.990  (capped at 1.0)
```

**Today's plan** (first cards)
```text
┌─ 1. Computational Thinking ────────────────────────────────────────────────┐
│ ● CRITICAL   risk 99%   ·   exam in 3 days   ⚡ clash                       │
│ ███████░░░░░░░░░░░░░  2 h  ·  New topics + revision                        │
│ ▸ File handling                  ●○○○○  ⚠ weak                             │
│ + 3 more topic(s) queued for later days                                    │
└────────────────────────────────────────────────────────────────────────────┘
┌─ 2. Mathematics ───────────────────────────────────────────────────────────┐
│ ● CRITICAL   risk 96%   ·   exam in 4 days   ⚡ clash                       │
│ ███████░░░░░░░░░░░░░  2 h  ·  New topics + revision                        │
│ ▸ Integration                    ●○○○○  ⚠ weak                             │
│ + 3 more topic(s) queued for later days                                    │
└────────────────────────────────────────────────────────────────────────────┘
```

**What-if lab**: "what if I get confident in Differentiation?"
```text
┌────────────────────────┬────────────────┬─────────┬─────────────┐
│ Subject                │ Risk           │ Rank    │ Hours today │
├────────────────────────┼────────────────┼─────────┼─────────────┤
│ Computational Thinking │  99% →  99%  = │ #1 → #1 │     2 → 2 h │
│ Mathematics            │  96% →  90% ▼  │ #2 → #2 │   2 → 1.5 h │
│ Design Thinking        │  63% →  63%  = │ #3 → #3 │   0.5 → 1 h │
│ ...                    │                │         │             │
└────────────────────────┴────────────────┴─────────┴─────────────┘
```

**Exam timetable with gap warnings**
```text
Wed 02 Dec   Computational Thinking   in 3 days     ● CRITICAL
            │  1 day gap  ·  TIGHT
Thu 03 Dec   Mathematics              in 4 days     ● CRITICAL
            │  4 day gap
Mon 07 Dec   Physics                  in 8 days     ● MEDIUM
```

## Quick start

```bash
git clone https://github.com/maxrte1/EndSemRadar.git
cd EndSemRadar
python main.py
```

On first run pick **13 → Load demo data** to explore, or **9 → Subjects & deadlines** to add your own. Add `--fast` to skip the start-up animation.

Python 3 and its standard library are all you need. Optional extras:

| Optional | How |
|---|---|
| QR codes (menu 14) | `pip install qrcode` · on Arch Linux: `sudo pacman -S python-qrcode` |
| No colours | set `NO_COLOR=1` |
| Fake "today" for demos and screenshots | set `ENDSEMRADAR_TODAY=2026-11-29` |

### Menu at a glance

| Analyse | Track | Manage |
|---|---|---|
| 1 Risk ranking | 6 Mark topics done | 9 Subjects & deadlines |
| 2 Today's study plan | 7 Progress & readiness | 10 Topics & confidence |
| 3 Alerts & warnings | 8 What-if lab | 11 Settings |
| 4 Exam timetable & gaps | | 12 Export reports |
| 5 Weak topics | | 13 Data tools & demo |
| | | 14 QR codes (plan & repo) |

## How it works

```mermaid
flowchart LR
    A[CSV files<br/>subjects · topics · settings] --> B[storage.py<br/>load and validate]
    B --> C[risk.py<br/>score and rank]
    C --> D[scheduler.py<br/>daily plan and alerts]
    D --> E[report.py + ui.py<br/>screens and files]
    E --> F[Student marks topics done]
    F --> A
```

### The risk score

Each factor is scaled from 0 to 1, then combined:

| Factor | Meaning | Weight |
|---|---|---|
| Topics left | topics left ÷ total topics (or % of syllabus left, if no topics) | 0.30 |
| Low confidence | `(5 − average confidence of what is left) ÷ 4` | 0.30 |
| Exam closeness | `1 ÷ days left`, scaled so the nearest exam = 1 | 0.25 |
| Credit weight | credits ÷ highest credits | 0.15 |

`risk = 0.30·left + 0.30·weakness + 0.25·urgency + 0.15·credits`, multiplied by **1.2** if another exam is within a day, and capped at 1.0.
Levels: **CRITICAL ≥ 75%**, **HIGH ≥ 55%**, **MEDIUM ≥ 35%**, otherwise **LOW**. Finished subjects score 0.

### The daily plan

1. Budget = your daily study hours (60% on a light day after three heavy days in a row).
2. Each subject gets hours in proportion to **risk²**, so very risky subjects clearly get more time.
3. No subject may take more than the max share of the day (default 50%).
4. Hours are rounded to half-hour blocks; the weakest topics are planned first.
5. The day before a paper is a **buffer day**: revision only.
6. Subjects with no topics are planned as a whole syllabus using the overall confidence and % covered you entered.

## Project structure

```text
EndSemRadar/
├── main.py                 menus and user input
├── storage.py              CSV reading/writing, validation, topic import
├── risk.py                 risk score and ranking
├── scheduler.py            daily plan, burnout rules, alerts
├── report.py               formatted screens and saved reports
├── ui.py                   colours, boxes, tables, safe input helpers
├── helpers.py              days_left, format_alert, readiness_percent, date parsing
├── qr_tools.py             QR drawing, PNG saving, short plan text
├── test_endsemradar.py     31 unit tests
├── samples/                example syllabus file for the topic import
├── data/                   your CSV files (created on first run)
└── reports/                printable plans, progress reports, QR PNGs
```

### Data files

| File | Columns |
|---|---|
| `subjects.csv` | `subject, exam_date, credits, confidence, covered` |
| `topics.csv` | `subject, topic, confidence, done` |
| `settings.csv` | `key, value`: daily hours, hours per topic, max share |
| `progress_log.csv` | `date, subject, topic`: powers the weekly history and streak |
| `plan_log.csv` | `date, hours`: powers the burnout rule |

Bad rows (wrong date format, confidence outside 1-5, unknown subject) are skipped and reported, never a crash.

### Import topics from a text file

Menu 10 → pick a subject → *Import topics from a .txt file*.
One topic per line; blank lines and `#` comments are ignored; bullets and numbers (`-`, `*`, `•`, `1.`, `2)`) are stripped; repeats are skipped; you see a preview before anything is added. See [`samples/syllabus_example.txt`](samples/syllabus_example.txt).

## Tuning

Every number you might want to change is a named constant:

| Constant | File | Meaning |
|---|---|---|
| `WEIGHTS` | `risk.py` | the four risk weights |
| `LEVELS` | `risk.py` | cut-offs for CRITICAL / HIGH / MEDIUM |
| `CLASH_GAP`, `CLASH_BOOST` | `risk.py` | how close counts as a clash, and the extra risk |
| `SHARPNESS` | `scheduler.py` | how strongly risk steers the hours |
| `HEAVY_HOURS`, `HEAVY_STREAK`, `LIGHT_FACTOR` | `scheduler.py` | the burnout rule |
| `SUBJECT_FULL_HOURS` | `scheduler.py` | effort for a whole syllabus when no topics are listed |

## Testing

```bash
python -m unittest test_endsemradar -v
```

31 tests cover the risk score, clash boost, subjects without topics, buffer day, light day, zero study hours, same-day exams, the topic import, and the QR helpers.

## Roadmap

- Spaced-revision reminders for finished topics
- On-track / behind pace tracker per subject
- Calendar (`.ics`) export of exams and the daily plan
- SQLite storage and an optional GUI

## Team

| Member | Role |
|---|---|
| **Manvendra Snehashish** | Lead developer: storage, risk, scheduler, CLI, integration |
| **Yogang Jain** | Date utilities (`days_left`, date parsing) |
| **Kartikeye Hirwani** | Data and testing (`readiness_percent`, CSV data, test table) |
| **Akshat Priyadarshi** | Documentation and alerts (`format_alert`, report, flowchart) |
| **Ansh Kumar** | Presentation and reporting (weak-topic view, plan layout, demo) |

## Acknowledgements

Built for the collaborative project of **2026CSAE100 (Computational Thinking and Programming)** at Bennett University. AI assistance was used for learning and development support and is acknowledged in the project report.
