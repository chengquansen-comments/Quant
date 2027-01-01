import unittest
import rules as r


class Checks(unittest.TestCase):
    def test_trend(self):
        self.assertEqual(r.trend([9, 8, 7, 6, 7.55], 3, 5), (True, False))
        self.assertRaises(ValueError, r.trend, [1], 2, 3)

    def test_selection(self):
        for u in ({"x": [1, 2], "y": [2, 4]}, {"y": [2, 4], "x": [1, 2]}):
            self.assertEqual(r.rotation(u, [1, 3], 1), ({"x": 0.5, "y": 0.5}, {}))
        self.assertEqual(r.rotation({}, [1, 2], 1), ({}, {}))

    def test_entry(self):
        self.assertEqual(r.entry([4, 2, 2.5], 2, True), ("wait", "probe"))
        self.assertEqual(r.entry([4, 2, 5], 2, True), ("break", "break"))
        self.assertEqual(r.entry([4, 2, 5], 2, False), ("wait", "wait"))

    def test_risk(self):
        self.assertAlmostEqual(r.size(0.01, 0.1, 0.08, 0, 4)[1], 0.025)
        self.assertAlmostEqual(r.size(0.01, 0.1, 0.08, 1, 4)[1], 0.025)
        self.assertEqual(r.advance(2, 1, -1, 4, 2), (1, 0))
        self.assertEqual(r.advance(2, 1, 1, 4, 2), (3, 0))
        self.assertRaises(ValueError, r.size, 0.01, 0, 1, 1, 4)

    def test_stop(self):
        s, b = r.stops([10, 12, 11], 9, 2, 1)
        self.assertLess(b, s)
        self.assertAlmostEqual(r.stops([20, 24, 22], 18, 2, 1)[1], b * 2)

    def test_exit(self):
        self.assertEqual(
            r.exit_signal([10, 14, 13], 3, 10, 9, 2, False), ("hold", "trim")
        )
        self.assertEqual(
            r.exit_signal([10, 14, 13], 3, 10, 9, 2, True), ("hold", "hold")
        )
        self.assertEqual(
            r.exit_signal([10, 14, 8], 3, 10, 9, 2, False), ("exit", "exit")
        )

    def test_recovery(self):
        for x, failed, answer in [
            ([1, 2, 2], False, True),
            ([1, 2, 2], True, False),
            ([2] * 5, True, False),
            ([1, 2, 2, 2, 2], True, True),
        ]:
            self.assertEqual(r.reentry(x, 1, 2, failed, False), (answer, False))

    def test_cycle(self):
        self.assertEqual(
            r.stress([10, 10, 9, 7], [1, 1, 2, 3], 2, 2, 2, 0.8, 0.05, 2), (False, True)
        )
        self.assertEqual(
            r.stress([10, 10, 10, 12], [1] * 4, 2, 2, 2, 0.8, 0.05, 2), (True, False)
        )


if __name__ == "__main__":
    unittest.main()
