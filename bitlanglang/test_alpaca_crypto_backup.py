#!/usr/bin/env python3
"""Offline contract tests: Alpaca is observation-only and never makes P2 trades."""
import datetime as dt
import unittest
import urllib.parse
import alpaca_crypto_backup as b

NOW=dt.datetime(2026,10,13,12,tzinfo=dt.timezone.utc)
LAST_UTC_DAY_MS=int(dt.datetime(2026,10,12,tzinfo=dt.timezone.utc).timestamp()*1000)
def daily(ts,price):
    return {"t":b.iso(ts),"o":price,"h":price*1.02,"l":price*.98,
            "c":price,"v":100}

class AlpacaBackupTests(unittest.TestCase):
    def test_90_day_complete_reporting_but_never_tradable(self):
        last=int(dt.datetime(2026,10,12,tzinfo=dt.timezone.utc).timestamp()*1000)
        series=[daily(last-(89-i)*b.DAY_MS,100+i) for i in range(90)]
        z=b.closed_utc_bars(series,int(NOW.timestamp()*1000),b.DAY_MS)
        r=b.summarize({"BTC/USD":z,"ETH/USD":z},now=NOW)
        self.assertEqual(r["status"],"PASS_MONITORING_ONLY")
        self.assertFalse(r["eligible_for_original_P2_paper_entry"])
        self.assertFalse(r["eligible_for_original_P2_ranking"])
        self.assertTrue(r["symbols"]["BTC/USD"]["has_90_contiguous_closed_utc_days"])
        self.assertIn("NO TRADE",b.markdown(r))
    def test_today_unclosed_dropped_and_gaps_fail_closed(self):
        last=int(dt.datetime(2026,10,12,tzinfo=dt.timezone.utc).timestamp()*1000)
        rows=[daily(last-b.DAY_MS,100),daily(last,101),
              daily(last+b.DAY_MS,999)]
        z=b.closed_utc_bars(rows,int(NOW.timestamp()*1000),b.DAY_MS)
        self.assertEqual(len(z),2)
        r=b.summarize({"BTC/USD":z,"ETH/USD":z},now=NOW)
        self.assertEqual(r["status"],"INCOMPLETE_NO_TRADE")
        self.assertEqual(r["symbols"]["BTC/USD"]["latest_utc_close"],101)
    def test_fetch_paginates_and_retains_only_requested_location(self):
        calls=[]
        def req(url,headers=None):
            calls.append(url)
            q=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
            self.assertTrue(url.startswith(b.BASE+"/us/bars?"))
            self.assertEqual(q["timeframe"],["1Day"])
            if "page_token" not in q:
                return {"bars":{"BTC/USD":[daily(LAST_UTC_DAY_MS,100)]},
                        "next_page_token":"next"}
            return {"bars":{"ETH/USD":[daily(LAST_UTC_DAY_MS,50)]},
                    "next_page_token":None}
        got=b.fetch(loc="us",now=NOW,request=req)
        self.assertEqual(len(calls),2)
        self.assertEqual(len(got["BTC/USD"]),1)
        self.assertEqual(len(got["ETH/USD"]),1)
    def test_pagination_duplicate_across_pages_rejected(self):
        calls=[]
        def req(url,headers=None):
            calls.append(url)
            if len(calls)==1:
                return {"bars":{"BTC/USD":[daily(LAST_UTC_DAY_MS,100)]},
                        "next_page_token":"next"}
            return {"bars":{"BTC/USD":[daily(LAST_UTC_DAY_MS,100)]},
                    "next_page_token":None}
        with self.assertRaisesRegex(RuntimeError,"DUPLICATE"):
            b.fetch(loc="us",now=NOW,request=req)
        self.assertEqual(len(calls),2)

    def test_unaligned_daily_timestamp_fails_closed(self):
        bad=daily(LAST_UTC_DAY_MS+12*60*60*1000,100)
        with self.assertRaisesRegex(RuntimeError,"UNALIGNED"):
            b.closed_utc_bars([bad],int(NOW.timestamp()*1000),b.DAY_MS)

    def test_malformed_and_duplicate_bar_rejected(self):
        # 1Day bars must start at UTC 00:00; NOW-24h was 12:00
        # and silently skipped by the previous fixture before duplicate check.
        t=LAST_UTC_DAY_MS
        with self.assertRaisesRegex(RuntimeError,"DUPLICATE"):
            b.closed_utc_bars([daily(t,1),daily(t,1)],int(NOW.timestamp()*1000),b.DAY_MS)
        with self.assertRaisesRegex(ValueError,"LOCATION"):
            b.fetch(loc="other",now=NOW)

if __name__=="__main__":unittest.main()
