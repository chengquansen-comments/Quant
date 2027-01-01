import unittest, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import signals as s


class Seven(unittest.TestCase):
    def test_direction(self):
        row = [10, 15, 13, 13, 13, 16]
        self.assertEqual(s.compression(row, 2, 4, 2, 4, 0.5), (True, True))
        self.assertEqual(s.compression(row[:-1] + [7], 2, 4, 2, 4, 0.5), (False, True))
        self.assertFalse(s.compression([1] * 6, 2, 4, 2, 4, 0.5)[1])

    def test_breadth(self):
        x = {"a": [1, 2], "b": [2, 1]}
        self.assertEqual(s.breadth(x, [1, 1], 1, 0.5), {"a": 1})
        self.assertFalse(s.breadth(x, [1, 1], 1, 0.6))
        self.assertEqual(
            s.breadth({"b": [1, 2], "a": [2, 4]}, [1, 1], 1, 0.5), {"a": 0.5, "b": 0.5}
        )
        self.assertFalse(s.breadth({}, [1, 1], 1, 0.5))

    def test_first_touch(self):
        self.assertTrue(s.retest([12, 11], [11, 9], [5, 4], 10, 2, True))
        self.assertFalse(s.retest([12, 11, 11], [11, 9, 9], [5, 6, 4], 10, 2, True))
        self.assertFalse(s.retest([12, 9], [11, 8], [5, 4], 10, 2, True))

    def test_pending(self):
        self.assertEqual(s.capacity(1000, 0.02, 0.1, 0.3, 150, 100, 300, 0), 50)
        self.assertEqual(s.capacity(1000, 0.02, 0.1, 0.3, 150, 0, 300, 20), 0)
        self.assertEqual(s.capacity(1000, 0.02, 0.1, 0.3, 150, 0, 10, 0), 10)

    def test_buffer(self):
        a = s.buffered(100, 95, 2, 1, 0.01, 1)
        b = s.buffered(100, 95, 2, 2, 0.01, 1)
        self.assertLess(b[1], a[1])
        self.assertAlmostEqual(b[1] * (1 - b[0] / 100), 0.01)
        self.assertRaises(ValueError, s.buffered, 100, 95, 100, 1, 0.01, 1)

    def test_exit(self):
        for x, v, expected in [
            ([12, 9], 1, False),
            ([12, 9], 2, True),
            ([9, 9], 1, True),
            ([12, 8], 1, True),
        ]:
            self.assertEqual(s.volume_exit(x, [10, 10], 8, [1, 1, v], 2, 2), expected)

    def test_retry(self):
        self.assertTrue(s.retry([1, 2, 2], 1, 1, True, True, 4, 2, 10, 4))
        self.assertFalse(s.retry([1, 2], 1, 1, True, True, 4, 2, 10, 4))
        self.assertFalse(s.retry([1, 2, 2], 1, 1, True, True, 5, 2, 10, 4))

    def test_cohort(self):
        for x in ({"a": [2, 1], "b": [3, 2]}, {"a": [3, 2], "b": [2, 1]}):
            self.assertEqual(s.joint_step(x, 1, 1, 1, 2, 0, 4, 2), (1, 0, True))
        self.assertEqual(s.joint_step({"a": [2, 1]}, 1, 1, 1, 2, 1, 4, 2), (2, 0, None))
        self.assertEqual(
            s.joint_step({"a": [1, 2], "b": [2, 3]}, 1, 1, 1, 2, 1, 4, 2), (3, 0, False)
        )


if __name__ == "__main__":
    unittest.main()
