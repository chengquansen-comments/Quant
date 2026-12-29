import unittest
from .z8_window import first_close, rebase


class ScoringWindow(unittest.TestCase):
    def test_session(self):
        self.assertEqual(first_close(["2021-04-30", "2021-05-01"]), "2021-05-01")
        self.assertEqual(first_close(["2021-04-30", "2021-05-03"]), "2021-05-03")

    def test_v7_exception_is_explicit(self):
        days = ["2017-01-03", "2021-04-30", "2021-05-03"]
        self.assertEqual(first_close(days, v7_standalone=True, ten_year_start=days[0]), days[0])
        self.assertEqual(first_close(days), days[-1])
        with self.assertRaises(ValueError):
            first_close(days, ten_year_start=days[0])
        with self.assertRaises(ValueError):
            first_close(days, v7_standalone=True)

    def test_april_peak_excluded(self):
        dates = ["2021-04-30", "2021-05-03", "2021-05-04"]
        values = [500, 80, 72]
        self.assertEqual(rebase(dates, values, dates[1], dates[2]), [1, .9])
        self.assertEqual(values[0], 500)

    def test_missing_start_fails(self):
        with self.assertRaises(ValueError):
            rebase(["2021-05-04", "2021-05-05"], [1, 2], "2021-05-03", "2021-05-05")
        with self.assertRaises(ValueError):
            first_close(["2021-05-01", "2021-05-01"])
