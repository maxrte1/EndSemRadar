# EndSemRadar - exam clash & revision-risk planner (CLI)

Course 2026CSAE100 · pure Python 3 standard library · data stored in CSV files · no AI/ML.

## Run
```
python main.py            # add --fast to skip the start-up animation
python -m unittest test_endsemradar -v
```
First run: choose **13 - Data tools & demo** to load sample data, or **9** to add your own subjects.
Set `NO_COLOR=1` to switch colours off. Set `ENDSEMRADAR_TODAY=2026-11-29` to fake today's date (useful for screenshots).

## Files
| File | Job |
|---|---|
| `main.py` | menus and user input only |
| `storage.py` | read/write CSV, validation, add/rename/delete operations |
| `risk.py` | risk score and ranking |
| `scheduler.py` | daily plan, burnout rules, buffer day, warnings |
| `report.py` | builds the formatted text for screens and saved reports |
| `ui.py` | colours, boxes, tables, bars, safe input helpers |
| `helpers.py` | `days_left`, `format_alert`, `readiness_percent` + date helpers |
| `test_endsemradar.py` | 18 unit tests |

`data/` holds the CSVs, `reports/` holds the printable plan and progress report.

## The risk formula (risk.py)
Each factor is scaled 0-1:
- remaining = topics left / total topics
- weakness = (5 - average confidence of topics left) / 4
- urgency = 1 / days left, scaled so the nearest exam = 1
- credits = credits / highest credits

`risk = 0.30*remaining + 0.30*weakness + 0.25*urgency + 0.15*credits`, multiplied by 1.2 if another exam is 0-1 days away (clash-aware gap), capped at 1.
Levels: CRITICAL >= 75%, HIGH >= 55%, MEDIUM >= 35%, else LOW. Weights are constants at the top of `risk.py`.

## How the plan is made (scheduler.py)
1. Budget = daily study hours (60% on a light day after 3 heavy days in a row).
2. Each subject gets hours in proportion to risk squared, so very risky subjects clearly get more.
3. No subject gets more than the max share (default 50%) of the day.
4. Hours are rounded to half-hours; weakest topics are planned first.
5. The day before an exam is a buffer day: revision only.
6. A missed day needs no repair: the plan is rebuilt from the topics still left.

## Features
Subjects/deadlines add-edit-delete · topics add/bulk-add/quick-rate/rename/delete · risk ranking with "why" breakdown ·
daily plan · alerts · exam timetable with gap warnings · weak topics · mark done/undone · readiness bars ·
weekly history and streak · what-if lab (with "apply for real") · settings · printable reports · demo data · safe CSV loading.
