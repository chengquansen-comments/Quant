"""Only synthetic executions are used here."""
import unittest
from .z8_ms157t_inventory_age import from_flat


class TestAge(unittest.TestCase):
    def test_reduce_does_not_reset(self):
        self.assertEqual(
            from_flat([(26, 3, "-4"), (16, 2, "3"), (1, 1, "3")], "2", [0, 10, 20, 30])[
                "age"
            ],
            2.5,
        )

    def test_short(self):
        self.assertEqual(
            from_flat([(25, 2, "1"), (9, 1, "-2")], "-1", [0, 10, 20, 30])["age"], 3.0
        )

    def test_missing_old_lot(self):
        with self.assertRaises(ValueError):
            from_flat([(9, 1, "-2")], "-3", [0, 10])

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            from_flat([(25, 1, "1"), (9, 1, "-2")], "-1", [0, 10, 20, 30])

    def test_reversed(self):
        with self.assertRaises(ValueError):
            from_flat([(25, 2, "3"), (9, 1, "-2")], "1", [0, 10, 20, 30])
