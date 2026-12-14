from score274 import *
import unittest
class Clock(unittest.TestCase):
    def test_pin(self):
        self.assertEqual(set(verify()),{"q","z"})
    def test_timezone(self):
        for t in ("2026-12-14T00:00:00Z","2026-12-16T07:59:59+08:00","2026-12-16T12:00:00"):
            with self.assertRaisesRegex(ValueError,"PENDING"):mature(datetime.fromisoformat(t))
        mature(datetime.fromisoformat("2026-12-16T08:00:00+08:00"))
    def test_bars(self):
        rows=[f"{i*60000},5,8,1,{2+i%5},{1},{i*60000+59999}" for i in range(1440)]
        def sample(a):
            b=io.BytesIO()
            with zipfile.ZipFile(b,"w") as f:f.writestr("a.csv","\n".join(a))
            return path(b.getvalue(),"a.csv",date(1970,1,1))
        self.assertEqual(len(sample(rows)),288)
        for bad in [rows[:-1],rows[1:]+rows[:1],[rows[0].replace(",5,",",nan,")]+rows[1:]]:
            with self.assertRaises(ValueError):sample(bad)
    def test_pair(self):
        x=[1.,0.]*144
        y=[0.,1.]*144
        self.assertAlmostEqual(actual(x,y)["z"],0)
        self.assertAlmostEqual(actual(x,y)["q"],.5*math.log(288))
        with self.assertRaises(ValueError):actual(x,x)
if __name__=="__main__":unittest.main()
