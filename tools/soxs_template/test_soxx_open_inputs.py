"""Offline tests for the disclosure clock, unpriced symbols and split treatment."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from . import soxx_open_inputs as inputs


class TestOpenInputs(unittest.TestCase):
    def test_disclosure_is_delayed_and_future_reports_preserve_prefix(self):
        days = ("2021-04-16", "2021-04-19", "2021-04-20", "2021-04-21")
        symbols = ("SOXX", "OLD", "NEW")
        reports = [
            dict(as_of="2020-12-31", filed=days[0], accepted=days[0], accession="a", weights={"OLD": 1}),
            dict(as_of="2021-03-31", filed=days[2], accepted=days[2], accession="b", weights={"NEW": 1}),
        ]
        members, audit = inputs._membership(days, symbols, reports)
        np.testing.assert_array_equal(members, [[0, 0, 0], [0, 1, 0], [0, 1, 0], [0, 0, 1]])
        prefix, _ = inputs._membership(days[:3], symbols, reports[:1])
        np.testing.assert_array_equal(prefix, members[:3])
        self.assertEqual([r["effective"] for r in audit], [days[1], days[3]])

    def test_missing_member_not_filled_and_split_is_continuous(self):
        days = ("2026-11-04", "2026-11-05")
        bars = {"SOXX": [dict(t=days[0], o=300, c=300), dict(t=days[1], o=100, c=101)],
                "OLD": [dict(t=days[0], o=19, c=20)]}
        history = {"OLD": {days[0]: [20, "a"]}}
        with TemporaryDirectory() as folder:
            path = Path(folder) / "raw.json"
            path.write_text(json.dumps(dict(bars=bars, next_page_token=None)), encoding="utf8")
            op, cl = inputs._prices(days, ("SOXX", "OLD"), history, [path])
            np.testing.assert_array_equal(op[:, 0], [300, 300])
            np.testing.assert_array_equal(cl[:, 0], [300, 303])
            self.assertTrue(np.isnan(op[1, 1]) and np.isnan(cl[1, 1]))
            history["OLD"][days[0]][0] = 21
            with self.assertRaisesRegex(ValueError, "PRICE_CONFLICT:OLD"):
                inputs._prices(days, ("SOXX", "OLD"), history, [path])

    def test_identity_break_rejected(self):
        history = {"OLD": {"2021-04-19": [20, "a"], "2021-04-20": [21, "b"]}}
        with self.assertRaisesRegex(ValueError, "IDENTITY_CHANGE:OLD"):
            inputs._prices(("2021-04-19", "2021-04-20"), ("SOXX", "OLD"), history, [])


if __name__ == "__main__":
    unittest.main()
