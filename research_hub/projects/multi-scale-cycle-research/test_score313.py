from score313 import *
import unittest
class Timed(unittest.TestCase):
    def test_pin(self):
        self.assertEqual(len(verify()),4)
    def test_boundary(self):
        with self.assertRaisesRegex(ValueError,"PENDING_LABELS"):mature(datetime.fromisoformat("2026-12-15T07:59:59+08:00"))
        mature(datetime.fromisoformat("2026-12-15T08:00:00+08:00"))
    def test_ny(self):
        for day,offset in [(date(2024,1,22),300),(date(2024,7,22),240)]:
            base=(day-date(1970,1,1)).days*86400000
            rows=[[base+60000*j,10,11,9,10,0,base+60000*(j+1)-1] for j in range(1440)]
            daily=[[base,10,15,9,10,0,base+86400000-1]]
            rows[offset+495][2]=12
            rows[offset+930][2]=15
            v=ranges(day,rows,daily)
            self.assertAlmostEqual(v["BLS-ADVANCE-1.1"],math.log(math.log(12/9)))
            self.assertAlmostEqual(v["MEETING-RANGE-1.0"],math.log(math.log(11/9)))
            with self.assertRaises(ValueError):ranges(day,rows[1:],daily)
            with self.assertRaises(ValueError):ranges(day,rows[1:]+rows[:1],daily)
            daily[0][4]=11
            with self.assertRaisesRegex(ValueError,"close"):ranges(day,rows,daily)
if __name__=="__main__":unittest.main()
