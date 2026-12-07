import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from occurdata.cli import main, synth  # noqa: E402
from occurdata.core import Record, check, percentile, read_rows, summarise, wilson  # noqa: E402

HEAD = "sample_id,category,analyte,result_ppb,lod_ppb,detected,collection_date,method,state\n"


def load(text):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "x.csv")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        rows, fields = read_rows(path)
    return check(rows, fields)


class Check(unittest.TestCase):
    def test_clean_file(self):
        records, problems = load(HEAD + "S1,puree,Pb,4.2,1,yes,2026-03-01,ICP-MS,TX\nS1,puree,Cd,,0.5,no,2026-03-01,ICP-MS,TX\n")
        self.assertEqual(problems, [])
        self.assertEqual(len(records), 2)
        self.assertIsNone(records[1].result)

    def test_missing_column(self):
        records, problems = load("sample_id,category,analyte\nS1,puree,Pb\n")
        self.assertEqual(records, [])
        self.assertIn("missing column", problems[0].message)

    def test_each_error_is_found_with_its_row(self):
        text = HEAD + ("S1,puree,Pb,4.2,1,yes,2026-13-40,ICP-MS,TX\n"      # row 2: bad date
                       "S2,puree,Pb,abc,1,yes,2026-03-01,ICP-MS,TX\n"      # row 3: not a number
                       "S3,puree,Zn,4.2,1,yes,2026-03-01,ICP-MS,TX\n"      # row 4: unknown analyte
                       "S4,puree,Pb,6.0,1,no,2026-03-01,ICP-MS,TX\n"       # row 5: non-detect above LOD
                       "S5,puree,Pb,4.2,1,yes,2026-03-01,ICP-MS,ZZ\n"      # row 6: bad state
                       "S6,puree,Pb,4.2,0,yes,2026-03-01,ICP-MS,TX\n"      # row 7: bad LOD
                       "S7,puree,Pb,,1,yes,2026-03-01,ICP-MS,TX\n"         # row 8: detected without a result
                       "S8,puree,Pb,4.2,1,maybe,2026-03-01,ICP-MS,TX\n"    # row 9: bad flag
                       "S9,puree,Pb,4.2,1,yes,2026-03-01,ICP-MS,TX\n"      # row 10: fine
                       "S9,puree,Pb,4.4,1,yes,2026-03-01,ICP-MS,TX\n")     # row 11: duplicate
        records, problems = load(text)
        by_row = {p.row: p.message for p in problems if p.level == "error"}
        self.assertEqual(sorted(by_row), [2, 3, 4, 5, 6, 7, 8, 9, 11])
        self.assertIn("YYYY-MM-DD", by_row[2])
        self.assertIn("not a number", by_row[3])
        self.assertIn("Zn", by_row[4])
        self.assertIn("above the LOD", by_row[5])
        self.assertIn("state", by_row[6])
        self.assertIn("lod_ppb", by_row[7])
        self.assertIn("empty", by_row[8])
        self.assertIn("yes or no", by_row[9])
        self.assertIn("duplicate of row 10", by_row[11])
        self.assertEqual([r.sample_id for r in records], ["S9"])

    def test_detected_below_lod_is_a_warning_only(self):
        records, problems = load(HEAD + "S1,puree,Pb,0.4,1,yes,2026-03-01,ICP-MS,TX\n")
        self.assertEqual([p.level for p in problems], ["warning"])
        self.assertEqual(len(records), 1)


def rec(result, lod=1.0, category="puree", analyte="Pb"):
    return Record("s", category, analyte, result, lod, result is not None, "2026-01-01", "ICP-MS")


class Summarise(unittest.TestCase):
    def test_bounds_by_hand(self):
        records = [rec(4.0), rec(8.0), rec(None, 2.0), rec(None, 2.0)]
        s = [x for x in summarise(records) if x.category == "puree"][0]
        self.assertEqual((s.n, s.detected), (4, 2))
        self.assertAlmostEqual(s.detection_rate, 50.0)
        self.assertAlmostEqual(s.mean_lb, 3.0)      # (4 + 8 + 0 + 0) / 4
        self.assertAlmostEqual(s.mean_mb, 3.5)      # (4 + 8 + 1 + 1) / 4
        self.assertAlmostEqual(s.mean_ub, 4.0)      # (4 + 8 + 2 + 2) / 4
        self.assertAlmostEqual(s.median_mb, 2.5)    # 1, 1, 4, 8
        self.assertEqual(s.maximum, 8.0)

    def test_action_level_counts_and_interval(self):
        records = [rec(float(v)) for v in (2, 4, 6, 8, 12, 15, 3, 5, 7, 9)] + [rec(None, 20.0)]
        s = [x for x in summarise(records, {("Pb", "*"): 10.0}) if x.category == "puree"][0]
        self.assertEqual(s.above, 2)
        self.assertAlmostEqual(s.above_rate, 100.0 * 2 / 11)
        lo, hi = wilson(2, 11)
        self.assertAlmostEqual(s.above_ci[0], 100 * lo)
        self.assertAlmostEqual(s.above_ci[1], 100 * hi)
        self.assertEqual(s.lod_above_level, 1)
        self.assertTrue(any("cannot show compliance" in n for n in s.notes))

    def test_category_level_overrides_general_level(self):
        records = [rec(15.0, category="juice"), rec(15.0, category="puree")]
        out = {x.category: x for x in summarise(records, {("Pb", "*"): 10.0, ("Pb", "juice"): 20.0})}
        self.assertEqual(out["juice"].above, 0)
        self.assertEqual(out["puree"].above, 1)
        self.assertIsNone(out["(all categories)"].action_level)

    def test_percentile_and_wilson(self):
        self.assertAlmostEqual(percentile([1, 2, 3, 4], 50), 2.5)
        self.assertAlmostEqual(percentile([1, 2, 3, 4, 5], 90), 4.6)
        self.assertAlmostEqual(percentile([7], 90), 7)
        lo, hi = wilson(0, 20)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 0.1611, places=3)
        with self.assertRaises(ValueError):
            wilson(3, 2)


class CommandLine(unittest.TestCase):
    def test_check_and_summarize(self):
        with tempfile.TemporaryDirectory() as d:
            good, bad, levels = (os.path.join(d, n) for n in ("good.csv", "bad.csv", "levels.csv"))
            for path, errs in ((good, False), (bad, True)):
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(synth(40, 5, errs))
            with open(levels, "w", encoding="utf-8") as fh:
                fh.write("analyte,category,level_ppb\nPb,*,10\nPb,apple juice,10\nCd,*,10\n")
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main(["check", good]), 0)
                self.assertEqual(main(["check", bad]), 1)
                self.assertEqual(main(["summarize", good, "--levels", levels]), 0)
                self.assertEqual(main(["summarize", bad]), 2)
                self.assertEqual(main(["summarize", bad, "--allow-errors"]), 0)
            self.assertIn("Errors: 6", out.getvalue())      # five faulty rows; one of them has two errors
            self.assertIn("Above % (95% CI)", out.getvalue())
            self.assertIn("run `occurdata check` first", err.getvalue())


if __name__ == "__main__":
    unittest.main()
