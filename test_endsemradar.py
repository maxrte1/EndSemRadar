"""Run with:  python -m unittest test_endsemradar -v"""
import unittest
from datetime import date, timedelta

from helpers import days_left, format_alert, readiness_percent, parse_date
from risk import calculate_risks
from scheduler import build_plan, make_alerts, split_hours, is_light_day
import os, tempfile
import qr_tools

TODAY = date(2026, 11, 29)


def state_with(subjects, topics, hours=6):
    # subjects: (name, days_to_exam, credits[, (confidence, covered)]) - extra is used when a subject has no topics
    return {"subjects": [{"name": n, "exam_date": TODAY + timedelta(days=d), "credits": c,
                          "confidence": extra[0][0] if extra else 3, "covered": extra[0][1] if extra else 0}
                         for n, d, c, *extra in subjects],
            "topics": [{"subject": s, "topic": t, "confidence": c, "done": dn} for s, t, c, dn in topics],
            "settings": {"daily_hours": hours, "hours_per_topic": 1.5, "max_share": 50.0}}


class TeammateFunctions(unittest.TestCase):
    def test_days_left(self):
        self.assertEqual(days_left(TODAY + timedelta(days=3), TODAY), 3)

    def test_format_alert(self):
        self.assertEqual(format_alert("Physics", 2), "Physics has only 2 days of prep.")
        self.assertEqual(format_alert("Physics", 1), "Physics has only 1 day of prep.")
        self.assertEqual(format_alert("Paper 3", 1.5), "Paper 3 has only 1.5 days of prep.")

    def test_readiness(self):
        self.assertEqual(readiness_percent(3, 4), 75.0)
        self.assertEqual(readiness_percent(0, 0), 0.0)


class Dates(unittest.TestCase):
    def test_formats(self):
        for text in ("05-12-2026", "05/12/2026", "2026-12-05", "05.12.2026"):
            self.assertEqual(parse_date(text), date(2026, 12, 5))

    def test_bad_dates(self):
        for text in ("", "32-13-2026", "hello", "2026-02-30"):
            self.assertIsNone(parse_date(text))


class Risk(unittest.TestCase):
    def test_closer_and_weaker_is_riskier(self):
        st = state_with([("A", 2, 3), ("B", 20, 3)],
                        [("A", "a1", 1, False), ("A", "a2", 1, False), ("B", "b1", 5, False), ("B", "b2", 5, False)])
        rows = calculate_risks(st["subjects"], st["topics"], TODAY)
        self.assertEqual(rows[0]["name"], "A")
        self.assertGreater(rows[0]["risk"], rows[1]["risk"])

    def test_all_topics_done_is_ready(self):
        st = state_with([("A", 5, 3)], [("A", "a1", 3, True)])
        r = calculate_risks(st["subjects"], st["topics"], TODAY)[0]
        self.assertEqual((r["risk"], r["label"]), (0.0, "READY"))

    def test_passed_exam(self):
        st = state_with([("A", 5, 3), ("B", -2, 3)], [("A", "a1", 3, False), ("B", "b1", 3, False)])
        labels = {r["name"]: r["label"] for r in calculate_risks(st["subjects"], st["topics"], TODAY)}
        self.assertEqual(labels["B"], "PASSED")

    def test_subject_level_mode_without_topics(self):
        st = state_with([("Weak", 5, 3, (1, 10)), ("Strong", 5, 3, (5, 90))], [])
        rows = {r["name"]: r for r in calculate_risks(st["subjects"], st["topics"], TODAY)}
        self.assertEqual(rows["Weak"]["mode"], "subject")
        self.assertGreater(rows["Weak"]["risk"], rows["Strong"]["risk"])
        self.assertEqual(rows["Weak"]["readiness"], 10.0)
        self.assertEqual(rows["Strong"]["conf"], 5.0)

    def test_subject_level_100_percent_is_ready(self):
        st = state_with([("A", 5, 3, (3, 100))], [])
        r = calculate_risks(st["subjects"], st["topics"], TODAY)[0]
        self.assertEqual(r["label"], "READY")

    def test_clash_boost(self):
        topics = [("A", "a", 2, False), ("B", "b", 2, False)]
        near = calculate_risks(*[state_with([("A", 5, 3), ("B", 6, 3)], topics)[k] for k in ("subjects", "topics")], TODAY)
        far = calculate_risks(*[state_with([("A", 5, 3), ("B", 12, 3)], topics)[k] for k in ("subjects", "topics")], TODAY)
        a_near = next(r for r in near if r["name"] == "A")
        a_far = next(r for r in far if r["name"] == "A")
        self.assertTrue(a_near["clash"])
        self.assertFalse(a_far["clash"])

    def test_risk_between_0_and_1(self):
        st = state_with([("A", 1, 10), ("B", 1, 10)], [("A", "a", 1, False), ("B", "b", 1, False)])
        for r in calculate_risks(st["subjects"], st["topics"], TODAY):
            self.assertTrue(0 <= r["risk"] <= 1)


class Scheduler(unittest.TestCase):
    def test_split_keeps_total(self):
        for weights in ([1, 1, 1], [5, 1, 1, 1], [0.9, 0.05, 0.05]):
            self.assertAlmostEqual(sum(split_hours(weights, 6, 0.5)), 6)

    def test_max_share_cap(self):
        hours = split_hours([100, 1, 1], 6, 0.5)
        self.assertLessEqual(max(hours), 3.5)

    def test_plan_total_matches_budget(self):
        st = state_with([("A", 3, 3), ("B", 9, 3), ("C", 14, 2)],
                        [(s, f"{s}{i}", i % 5 + 1, False) for s in "ABC" for i in range(4)])
        plan = build_plan(st, calculate_risks(st["subjects"], st["topics"], TODAY), {}, None, TODAY)
        self.assertAlmostEqual(plan["total_hours"], 6)

    def test_buffer_day_is_revision_only(self):
        st = state_with([("A", 1, 3)], [("A", "done1", 2, True), ("A", "new1", 1, False)])
        plan = build_plan(st, calculate_risks(st["subjects"], st["topics"], TODAY), {}, None, TODAY)
        row = plan["rows"][0]
        self.assertTrue(row["buffer"])
        self.assertTrue(all(t["done"] for t in row["topics"]))

    def test_subject_level_subject_is_planned(self):
        st = state_with([("A", 5, 3, (2, 20))], [])
        plan = build_plan(st, calculate_risks(st["subjects"], st["topics"], TODAY), {}, None, TODAY)
        self.assertTrue(plan["rows"][0]["subject_mode"])
        self.assertAlmostEqual(plan["total_hours"], 6)

    def test_zero_study_hours_yields_empty_plan(self):
        st = state_with([("A", 5, 3)], [("A", "a", 1, False)], hours=0)
        plan = build_plan(st, calculate_risks(st["subjects"], st["topics"], TODAY), {}, None, TODAY)
        self.assertEqual(plan["rows"], [])

    def test_light_day_after_heavy_streak(self):
        log = {TODAY - timedelta(days=i): 8 for i in (1, 2, 3)}
        self.assertTrue(is_light_day(log, TODAY, {}))
        log[TODAY - timedelta(days=2)] = 4
        self.assertFalse(is_light_day(log, TODAY, {}))

    def test_same_day_exams_alert(self):
        st = state_with([("A", 5, 3), ("B", 5, 3)], [("A", "a", 3, False), ("B", "b", 3, False)])
        alerts = make_alerts(st, calculate_risks(st["subjects"], st["topics"], TODAY), TODAY)
        self.assertTrue(any("CLASH" in a["text"] for a in alerts))

    def test_low_prep_alert(self):
        st = state_with([("A", 2, 3)], [("A", "a", 3, False)])
        alerts = make_alerts(st, calculate_risks(st["subjects"], st["topics"], TODAY), TODAY)
        self.assertTrue(any("only 2 days" in a["text"] for a in alerts))


class QRTools(unittest.TestCase):
    MATRIX = [[False] * 6, [False, True, True, False, True, False], [False, True, False, False, False, False],
              [False] * 6]

    def test_plan_text_fits_limit(self):
        plan = {"date": TODAY, "total_hours": 6.0, "rows": [
            {"name": f"Subject number {i}", "hours": 1.0, "subject_mode": False,
             "topics": [{"topic": "A very long topic name here"}, {"topic": "Another long topic"}]} for i in range(9)]}
        self.assertLessEqual(len(qr_tools.plan_text(plan).encode("utf-8")), qr_tools.PLAN_TEXT_LIMIT)

    def test_terminal_lines_halve_the_rows(self):
        self.assertEqual(len(qr_tools.terminal_lines(self.MATRIX, True)), 2)
        self.assertEqual(len(qr_tools.terminal_lines(self.MATRIX, False)), 4)

    def test_png_is_valid(self):
        path = qr_tools.save_png(self.MATRIX, os.path.join(tempfile.mkdtemp(), "q.png"), scale=3)
        data = open(path, "rb").read()
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(int.from_bytes(data[16:20], "big"), 18)        # width = 6 modules x 3

    def test_missing_library_is_a_clean_error(self):
        try:
            import qrcode  # noqa: F401
            self.skipTest("qrcode is installed")
        except ImportError:
            with self.assertRaises(qr_tools.QRUnavailable):
                qr_tools.make_matrix("hello")


if __name__ == "__main__":
    unittest.main()
