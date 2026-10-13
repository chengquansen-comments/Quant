#!/usr/bin/env python3
import csv,datetime as dt,hashlib,io,unittest,urllib.error,zipfile
import binance_archive_audit as archive
import binance_pit_leaders_90d as leader

DAY="2026-10-10"
SYMS=["BTCUSDT"]+[f"ALT{i:03d}USDT" for i in range(10)]
STAMP=dt.datetime(2026,10,10,tzinfo=dt.timezone.utc)

def zip_of(days,symbol):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",compression=zipfile.ZIP_DEFLATED) as z:
        stream=io.StringIO();writer=csv.writer(stream)
        for date in days:
            stamp=int(dt.datetime.combine(date,dt.time(),dt.timezone.utc).timestamp()*1000000)
            close=100.0
            if date==STAMP.date() and symbol!="BTCUSDT":
                close=110.0-SYMS.index(symbol)
            writer.writerow((stamp,100,120,90,close,25,0,0,0,0,0,0))
        z.writestr("bars.csv",stream.getvalue())
    return b.getvalue()

def month_days(year,month):
    first=dt.date(year,month,1)
    last=(first.replace(day=28)+dt.timedelta(days=4)).replace(day=1)
    return [first+dt.timedelta(days=i) for i in range((last-first).days)]

def store():
    cache={}
    for sym in SYMS:
        for year,month in [(2026,7),(2026,8),(2026,9)]:
            name=f"{sym}-1d-{year}-{month:02d}.zip"
            url=(archive.BASE+"data/spot/monthly/klines/"+sym+"/1d/"+name)
            raw=zip_of(month_days(year,month),sym)
            cache[url]=raw
            cache[url+".CHECKSUM"]=(hashlib.sha256(raw).hexdigest()+"  "+name).encode()
        for i in range(1,11):
            day=f"2026-10-{i:02d}"
            path,name=archive.path_for("spot","spot","klines","1d",sym,day)
            url=archive.BASE+path
            raw=zip_of([dt.date.fromisoformat(day)],sym)
            cache[url]=raw
            cache[url+".CHECKSUM"]=(hashlib.sha256(raw).hexdigest()+"  "+name).encode()
    return cache

def downloader(store):
    def request(url):
        if url in store:return store[url]
        raise urllib.error.HTTPError(url,404,"Missing",{},None)
    return request

def merged():
    return {"status":"HISTORICAL_RANK_OBSERVATIONAL_ONLY",
            "original_P2_full_market_rank_certified":False,
            "asof_day_utc":DAY,"historical_archived_symbols_checked":760,
            "unexpected_data_errors":0,"roster_sha256":"abc",
            "ranked_count":504,"observed_market_top10_symbols":SYMS[1:]}

class OriginalGates90dTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.assets=store()
    def test_months_and_exact_90d(self):
        xs=list(leader.months(dt.date(2026,7,13),dt.date(2026,10,10)))
        self.assertEqual(xs,[(2026,7),(2026,8),(2026,9),(2026,10)])
        candles,obs=leader.history("BTCUSDT",DAY,downloader(self.assets))
        self.assertEqual(obs["status"],"PASS_90D")
        self.assertEqual(obs["verified_bars"],90)
        self.assertEqual(obs["missing_days"],[])
        self.assertEqual(len(obs["sources"]),13)
        self.assertEqual(len(candles),90)
    def test_full_original_gates_reproduce_original_ten_without_buy_signal(self):
        out=leader.verify_leaders(merged(),download=downloader(self.assets),
                                  now=dt.datetime(2026,10,13,tzinfo=dt.timezone.utc))
        self.assertEqual(out["status"],"PIT_90D_LEADER_GATES_OBSERVED_NOT_TRADABLE")
        self.assertEqual([x["symbol"] for x in out["leaders"]],SYMS[1:])
        self.assertTrue(out["btc_90d_verified"])
        self.assertTrue(all(x["history_status"]=="PASS_90D" for x in out["leaders"]))
        self.assertTrue(all("hard1_good_daily_structure" in x["gate"]
                            and "hard2_first_wave_volume" in x["gate"]
                            and "hard3_relative_strength" in x["gate"] for x in out["leaders"]))
        self.assertFalse(out["original_P2_full_market_rank_certified"])
        self.assertFalse(out["eligible_for_live_paper_entries"])
        self.assertFalse(out["watchlist_30d_warmup_reconstructed"])
    def test_recent_listing_missing_month_not_replaced(self):
        cache=self.assets.copy()
        sym=SYMS[-1]
        url=archive.BASE+"data/spot/monthly/klines/"+sym+"/1d/"+sym+"-1d-2026-07.zip"
        del cache[url];del cache[url+".CHECKSUM"]
        obs=leader.verify_leaders(merged(),download=downloader(cache),
                                  now=dt.datetime(2026,10,13,tzinfo=dt.timezone.utc))
        row=next(x for x in obs["leaders"] if x["symbol"]==sym)
        self.assertEqual(row["history_status"],"INSUFFICIENT_90D")
        self.assertLess(row["history_verified_days"],90)
        self.assertFalse(row["gate"]["qualified_research_proxy"])
    def test_funding_or_bad_source_cannot_change_ranking(self):
        changed=merged()
        changed["observed_market_top10_symbols"]=list(reversed(SYMS[1:]))
        with self.assertRaisesRegex(ValueError,"RANK_ORDER_PARITY"):
            leader.verify_leaders(changed,download=downloader(self.assets),
                                  now=dt.datetime(2026,10,13,tzinfo=dt.timezone.utc))
        changed=merged();changed["historical_archived_symbols_checked"]=15
        with self.assertRaisesRegex(ValueError,"UNVERIFIED_FULL"):
            leader.verify_leaders(changed,download=downloader(self.assets),
                                  now=dt.datetime(2026,10,13,tzinfo=dt.timezone.utc))

if __name__=="__main__":unittest.main()
