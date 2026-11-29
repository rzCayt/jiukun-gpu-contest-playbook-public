from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import unittest

from run_speed import print_summary, summarize


SAMPLE = Path(__file__).with_name("sample.log").read_text(encoding="utf-8")


class RunSpeedTest(unittest.TestCase):
    def test_paired_summary(self):
        with redirect_stdout(StringIO()) as output:
            print_summary(*summarize(SAMPLE, ["4096"], 4, 2, 2))
        self.assertIn("4096\t1\t10.000\t+0.150\t+0.100\t+0.200\t4/4", output.getvalue())

    def test_multiple_cases_require_exact_declared_coverage(self):
        lines = SAMPLE.splitlines()
        second_case = "\n".join(lines[1:-1]).replace("4096", "8192")
        combined = "\n".join([*lines[:-1], second_case, lines[-1]])
        _, reports = summarize(combined, ["4096", "8192"], 4, 2, 2)
        self.assertEqual(list(reports), ["4096", "8192"])
        with self.assertRaises(ValueError):
            summarize(SAMPLE, ["4096", "8192"], 4, 2, 2)

    def test_invalid_or_incomplete_logs_fail(self):
        variations = {
            "failed check": SAMPLE.replace("failure=0", "failure=1", 1),
            "missing scenario": SAMPLE.replace("H20_CHECK case=4096 scenario=1 mode=1 failure=0 max_abs=0\n", ""),
            "nonfinite time": SAMPLE.replace("ms=0.010200", "ms=nan", 1),
            "out of order": SAMPLE.replace("rep=1 mode=1", "rep=1 mode=0", 1),
            "truncated log": SAMPLE.replace("H20_COMPLETE", ""),
            "two logs": SAMPLE + "\n" + SAMPLE,
            "CUDA failure": "H20_ERROR operation=elapsed cuda=unknown error",
        }
        for reason, log in variations.items():
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                summarize(log, ["4096"], 4, 2, 2)


if __name__ == "__main__":
    unittest.main()
