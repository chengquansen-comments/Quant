"""No unsupported capitalization assumptions enter screened research."""
import datetime as dt
import pathlib
import sys
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import size_liquidity_filter as flt

DAY="2026-10-12"
ROWS=[]
for i in range(22):
    ROWS.append([(dt.date(2026,9,15)+dt.timedelta(days=i)).isoformat(),
                 50.0,52.0,49.0,50.0,500000.0])
ROWS[-1][0]=DAY
SEC={"security_type":"COMMON_STOCK"}
def cap(amount,asof=DAY,observed="2026-10-12T20:30:00+00:00"):
    return {"market_cap_usd":amount,"asof_date":asof,
            "observed_at_utc":observed,"source":"verified_snapshot"}

class SizeGateTests(unittest.TestCase):
    def test_primary_and_robustness_thresholds(self):
        for amount,b,c in [(299999999,False,False),(500000000,False,False),
                           (999999999,False,False),(1000000000,True,False),
                           (1999999999,True,False),(2000000000,True,True)]:
            with self.subTest(cap=amount):
                v=flt.assess("X",DAY,ROWS,SEC,cap(amount))
                self.assertEqual((v["pass_b"],v["pass_c"]),(b,c))
    def test_missing_data_and_fund_etf_fail_closed(self):
        for sec,valuation in [(None,cap(3e9)),({"security_type":"ETF"},cap(3e9)),
                              (SEC,None),(SEC,{}),(SEC,cap(3e9,asof="2026-01-05")),
                              (SEC,cap(3e9,asof="2026-10-14")),
                              (SEC,cap(3e9,observed="2026-10-14T15:00:00+00:00"))]:
            self.assertFalse(flt.assess("X",DAY,ROWS,sec,valuation)["pass_b"])
    def test_volume_and_price_mandatory(self):
        slow=[r.copy() for r in ROWS]
        for x in slow:x[5]=100
        self.assertEqual(flt.assess("X",DAY,slow,SEC,cap(3e9))["status"],"ADV20_LT_10M")
        low=[r.copy() for r in ROWS]
        low[-1][4]=4.95
        self.assertEqual(flt.assess("X",DAY,low,SEC,cap(3e9))["status"],"PRICE_LT_5")
    def test_not_future_session(self):
        self.assertEqual(flt.assess("X","2026-10-13",ROWS,SEC,cap(3e9))["status"],"NO_CURRENT_BAR")

if __name__=="__main__":unittest.main()
