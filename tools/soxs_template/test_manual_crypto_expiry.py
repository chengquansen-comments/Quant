import unittest
from datetime import datetime
from .manual_crypto_expiry import crypto_expiry, due_yesterday


def stamp(text):
    return int(datetime.fromisoformat(text).timestamp()*1000)


class ManualExpiryTests(unittest.TestCase):
    def test_morning_orders_and_replacements(self):
        now = stamp("2027-01-02T08:00:00+08:00")
        for hour in ("00:00:00", "07:54:00", "07:59:59", "08:00:00", "22:30:00"):
            created = stamp("2027-01-02T"+hour+"+08:00")
            self.assertFalse(due_yesterday(created,now))
            self.assertTrue(due_yesterday(created,now+86400000))
            self.assertFalse(due_yesterday(created,now+2*86400000))

    def test_midnight_and_new_year(self):
        now = stamp("2027-01-01T00:00:00+00:00")
        old = stamp("2026-12-31T15:59:59.999+00:00")
        self.assertFalse(due_yesterday(old,now-1))
        self.assertTrue(due_yesterday(old,now))
        self.assertFalse(due_yesterday(old+1,now))
        self.assertEqual(crypto_expiry(old).isoformat(),"2027-01-01T08:00:00+08:00")

    def test_time_must_be_known(self):
        for invalid in (None, 0, -1, "unknown"):
            with self.assertRaises(ValueError):
                crypto_expiry(invalid)

    def test_crypto_preview_and_unchanged_v7(self):
        from .z8_ms275e_preview import preview_expiry
        ts = stamp("2027-01-02T07:54:00+08:00")
        self.assertEqual(preview_expiry("crypto", ts, "2027-01-02T08:00+08:00"),
                         "2027-01-03T08:00+08:00")
        self.assertEqual(preview_expiry("V7", ts, "2027-01-05T05:00+08:00"),
                         "2027-01-05T05:00+08:00")
