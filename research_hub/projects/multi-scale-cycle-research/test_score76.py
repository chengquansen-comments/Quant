import unittest
from score76 import predictions,mature,candle,aggregate,datetime,timezone,date,io,zipfile,math

class Boundary(unittest.TestCase):
    def test_time(self):
        for t in ["2026-12-14T12:00:00+00:00","2026-12-21T23:59:59+00:00","2026-12-22T07:59:59+08:00"]:
            with self.assertRaisesRegex(ValueError,"PENDING_LABELS"):
                mature(datetime.fromisoformat(t))
        mature(datetime(2026,12,22,tzinfo=timezone.utc))
    def test_commitment(self):
        self.assertEqual(len(predictions()),28)
    def test_synthetic_bar(self):
        def create(body):
            b=io.BytesIO()
            with zipfile.ZipFile(b,"w") as f:
                f.writestr("TEST-1d-1970-01-01.csv",body)
            return b.getvalue()
        args=("TEST",date(1970,1,1))
        bar="0,10,12,9,11,100,86399999999,0,1,2,3,4\n"
        self.assertAlmostEqual(candle(create(bar),*args),math.log(math.log(12/9)))
        for bad in [bar*2,bar.replace("86399999999","86399999"),bar.replace("12","8"),bar.replace("12","nan")]:
            with self.assertRaises(ValueError):
                candle(create(bad),*args)
    def test_empty_labels(self):
        with self.assertRaisesRegex(ValueError,"incomplete"):
            aggregate(predictions(),{})

if __name__=="__main__":
    unittest.main()
