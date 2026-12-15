import unittest
from datetime import datetime
import score274,score321,score375
class Boundaries(unittest.TestCase):
    def test_pins(self):
        for m in (score274,score321,score375):self.assertEqual(len(m.verify()),2)
    def test_separate_clocks(self):
        for mod,d in [(score274,16),(score321,16),(score375,17)]:
            for ts in [f"2026-12-{d}T07:59:59+08:00",f"2026-12-{d}T08:00:00"]:
                with self.assertRaisesRegex(ValueError,"PENDING_LABELS"):mod.mature(datetime.fromisoformat(ts))
            mod.mature(datetime.fromisoformat(f"2026-12-{d}T08:00:00+08:00"))
if __name__=="__main__":unittest.main()
