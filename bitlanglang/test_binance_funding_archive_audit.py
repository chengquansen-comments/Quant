#!/usr/bin/env python3
import csv,datetime as dt,hashlib,io,unittest,urllib.error,zipfile
import binance_funding_archive_audit as f
import binance_archive_audit as a

MONTH="2026-09"

def zipped(rows,header=("calc_time","funding_interval_hours","last_funding_rate")):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",compression=zipfile.ZIP_DEFLATED) as z:
        t=io.StringIO();w=csv.writer(t);w.writerow(header);w.writerows(rows)
        z.writestr("funding.csv",t.getvalue())
    return b.getvalue()

class FundingHistoryTests(unittest.TestCase):
    def test_official_path_and_variable_intervals(self):
        p,name=f.month_path("BTCUSDT",MONTH)
        self.assertEqual(p,"data/futures/um/monthly/fundingRate/BTCUSDT/"+name)
        start=int(dt.datetime(2026,9,1,tzinfo=dt.timezone.utc).timestamp()*1000)
        evidence=f.parse_month(zipped([[start,8,"0.0001"],[start+4*3600000,4,"-0.0002"]]),MONTH)
        self.assertEqual(evidence["rows"],2)
        self.assertEqual(evidence["reported_interval_hours"],[4.0,8.0])
    def test_malformed_and_duplicate_fail_closed(self):
        start=int(dt.datetime(2026,9,1,tzinfo=dt.timezone.utc).timestamp()*1000)
        with self.assertRaisesRegex(ValueError,"DUPLICATE"):
            f.parse_month(zipped([[start,8,0.01],[start,8,0.03]]),MONTH)
        with self.assertRaisesRegex(ValueError,"UNKNOWN_FUNDING_SCHEMA"):
            f.parse_month(zipped([[start,8,0.001]],header=("x","y","z")),MONTH)
        with self.assertRaisesRegex(ValueError,"INVALID_FUNDING_RATE"):
            f.parse_month(zipped([[start,8,1.0]]),MONTH)
    def test_realistic_offline_checksum_and_no_live_authorization(self):
        t=int(dt.datetime(2026,9,1,tzinfo=dt.timezone.utc).timestamp()*1000)
        cache={}
        for sym in f.SYMBOLS:
            p,n=f.month_path(sym,MONTH)
            raw=zipped([[t,8,.0001],[t+8*3600000,8,.0003]])
            cache[a.BASE+p]=raw
            cache[a.BASE+p+".CHECKSUM"]=(hashlib.sha256(raw).hexdigest()+"  "+n).encode()
        result=f.audit(MONTH,download=lambda u:cache[u])
        self.assertEqual(result["status"],"PASS_HISTORICAL_FUNDING_ONLY")
        self.assertFalse(result["eligible_for_live_paper_execution"])
        cache[next(x for x in cache if x.endswith(".zip.CHECKSUM"))]=b"0"*64+b"  wrong.zip"
        bad=f.audit(MONTH,download=lambda u:cache[u])
        self.assertEqual(bad["status"],"INCOMPLETE")

if __name__=="__main__":unittest.main()
