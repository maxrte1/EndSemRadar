
# EndSemRadar

A terminal-based exam risk analyser and study planner written in Python. It ranks upcoming exams by preparation level, confidence, exam proximity and credits, then allocates daily study hours accordingly.

![Python](https://img.shields.io/badge/Python-3-blue)
![Tests](https://img.shields.io/badge/tests-31%20passing-brightgreen)
![Storage](https://img.shields.io/badge/storage-CSV-lightgrey)

Course project for **2026CSAE100 — Computational Thinking and Programming**, Bennett University.

## Features

- Risk-based subject ranking with individual score breakdowns.
- Daily study plans with proportional time allocation.
- Exam clash detection and preparation warnings.
- Revision buffer days and workload limits.
- What-if analysis for changes in confidence, study hours and exam dates.
- Topic-wise progress tracking, readiness and study streaks.
- Syllabus import from text files.
- Printable reports and optional QR code export.
- Persistent CSV storage.

The scheduling and risk calculations are entirely rule-based, with no AI/ML models or external APIs.

## Preview

```text
┌───┬────────────────────────┬──────┬──────┬──────────┐
│ # │ Subject                │ Left │ Risk │ Level    │
├───┼────────────────────────┼──────┼──────┼──────────┤
│ 1 │ Computational Thinking │  4/6 │  99% │ CRITICAL │
│ 2 │ Mathematics            │  4/5 │  96% │ CRITICAL │
│ 3 │ Design Thinking        │  4/4 │  63% │ HIGH     │
│ 4 │ Communication Skills   │  70% │  57% │ HIGH     │
│ 5 │ Physics                │  3/5 │  54% │ MEDIUM   │
│ 6 │ Environmental Studies  │  3/4 │  49% │ MEDIUM   │
└───┴────────────────────────┴──────┴──────┴──────────┘
```

## Getting Started

```bash
git clone https://github.com/maxrte1/EndSemRadar.git
cd EndSemRadar
python main.py
```

Requires Python 3. The core application uses only the Python standard library.

On first launch, select option `13` to load demo data or option `9` to configure your subjects.

### Optional Configuration

| Option | Command |
|---|---|
| Skip startup animation | `python main.py --fast` |
| Enable QR generation | `pip install qrcode` |
| Disable colours | `NO_COLOR=1 python main.py` |
| Simulate a date | `ENDSEMRADAR_TODAY=2026-11-29 python main.py` |

Environment variable examples use Unix shell syntax.

## Implementation

### Risk Calculation

Each subject is assigned a risk score using four normalised factors:

| Factor | Weight |
|---|---:|
| Remaining syllabus | 30% |
| Low confidence | 30% |
| Exam proximity | 25% |
| Subject credits | 15% |

```text
Risk = 0.30L + 0.30W + 0.25U + 0.15C
```

Where:

- `L` — proportion of unfinished syllabus.
- `W` — confidence deficit of unfinished topics.
- `U` — normalised exam proximity.
- `C` — relative credit weight.

Exams within one day of another exam receive a 1.2× risk multiplier. Scores are capped at 1.0.

| Risk score | Classification |
|---|---|
| 75–100% | Critical |
| 55–<75% | High |
| 35–<55% | Medium |
| Below 35% | Low |

### Scheduling

Study hours are distributed in proportion to the square of each subject's risk score.

The scheduler also applies the following constraints:

- A maximum daily allocation per subject (50% by default).
- Half-hour study blocks.
- Weakest topics prioritised first.
- Revision-only scheduling on the day before an exam.
- Reduced workload after three consecutive heavy study days.

Plans are recalculated using the remaining syllabus and available preparation time.

### Architecture

```mermaid
flowchart LR
    A[CSV Storage] --> B[Risk Engine]
    B --> C[Scheduler]
    C --> D[Terminal UI]
    D --> E[Progress Updates]
    E --> A
    C --> F[Reports]
```

## Project Structure

```text
EndSemRadar/
├── main.py                 Application entry point
├── storage.py              CSV operations and validation
├── risk.py                 Risk calculation and ranking
├── scheduler.py            Scheduling and alerts
├── report.py               Reports and formatted output
├── ui.py                   Terminal interface
├── helpers.py              Utility functions
├── qr_tools.py             QR code generation
├── test_endsemradar.py     Unit tests
├── samples/                Example syllabus files
├── data/                   Persistent application data
└── reports/                Generated reports
```

## Data Storage

| File | Purpose |
|---|---|
| `subjects.csv` | Subjects, exam dates and credits |
| `topics.csv` | Topics, confidence and completion |
| `settings.csv` | Study hours and scheduling preferences |
| `progress_log.csv` | Completion history |
| `plan_log.csv` | Daily workload history |

Data files are created automatically on first launch. Invalid CSV rows are skipped and reported.

## Testing

```bash
python -m unittest test_endsemradar -v
```

31 unit tests cover risk calculation, scheduling constraints, exam clashes, topic imports, input edge cases and QR utilities.

## Roadmap

- Spaced revision scheduling.
- Preparation pace tracking.
- Calendar export (`.ics`).
- SQLite storage.
- Optional graphical interface.

## Contributors

| Member | Contribution |
|---|---|
| Manvendra Snehashish | Lead development, storage, risk engine, scheduler and CLI |
| Yogang Jain | Date utilities |
| Kartikeye Hirwani | Data handling and testing |
| Akshat Priyadarshi | Documentation, alerts and reporting |
| Ansh Kumar | Presentation, reporting and demonstration |

## Acknowledgements

Developed as part of the Computational Thinking and Programming course at Bennett University.

AI-assisted development and learning support are acknowledged in the accompanying project report.
