#!/usr/bin/env python3
"""Offline contract tests for 760-name Binance archive PIT shards; no network."""
import csv,datetime as dt,hashlib,io,json,pathlib,unittest,urllib.error,zipfile
import binance_archive_audit as archive
import binance_full_pit_archive as full

DAY="2026-10-10"
NOW=dt.datetime(2026,10,13,tzinfo=dt.timezone.utc)
ROSTER=sorted(["BTCUSDT","ETHUSDT","币安人生USDT","TUSDT"]+
              [f"T{i:03d}USDT" for i in range(306)])

def catalog():
    return {"status":"PASS_OFFICIAL_ARCHIVE_CATALOG_ONLY",
            "source_prefix":"data/spot/daily/klines/",
            "archived_usdt_symbols":ROSTER,
            "archived_usdt_total_count":len(ROSTER)}

def zipday(day,close):
    date=dt.date.fromisoformat(day)
    ts=int(dt.datetime.combine(date,dt.time(),dt.timezone.utc).timestamp()*1e6)
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",compression=zipfile.ZIP_DEFLATED) as z:
        f=io.StringIO()
        csv.writer(f).writerow([ts,100,max(101,close+1),min(99,close-1),close,15,0,0,0,0,0,0])
        z.writestr("klines.csv",f.getvalue())
    return b.getvalue()

def storage(symbols):
    out={}
    for i,sym in enumerate(symbols):
        for day in ("2026-10-09",DAY):
            close=100 if day!="2026-10-10" else 100+i%30
            path,name=archive.path_for("spot","spot","klines","1d",sym,day)
            raw=zipday(day,close)
            out[archive.BASE+path]=raw
            out[archive.BASE+path+".CHECKSUM"]=(hashlib.sha256(raw).hexdigest()+"  "+name).encode()
    return out

def downloader(store):
    def request(url):
        if url in store:return store[url]
        raise urllib.error.HTTPError(url,404,"Not Found",{},None)
    return request

class PITCoverageContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets=storage(ROSTER)
        cls.symbols,cls.signature=full.catalog_roster(catalog())
    def test_roster_current_symbols_are_not_used(self):
        self.assertEqual(self.symbols,ROSTER)
        self.assertIn("币安人生USDT",self.symbols)
        self.assertEqual(len(self.signature),64)
        with self.assertRaisesRegex(ValueError,"INVALID_OR_INCOMPLETE"):
            full.catalog_roster({"status":"PASS_OFFICIAL_ARCHIVE_CATALOG_ONLY",
                                 "source_prefix":"data/spot/daily/klines/",
                                 "archived_usdt_symbols":["BTCUSDT"]*350,
                                 "archived_usdt_total_count":350})
    def test_complete_merge_reuses_frozen_PIT_rank_and_stays_research_only(self):
        count=(len(self.symbols)+99)//100
        pieces=[full.shard(DAY,self.symbols,self.signature,i,downloader(self.assets),
                           workers=4,now=NOW) for i in range(count)]
        self.assertTrue(all(x["status"]=="PASS_WITH_OBSERVED_ARCHIVE_ABSENCES" for x in pieces))
        merged=full.merge(DAY,self.symbols,self.signature,pieces)
        self.assertEqual(merged["status"],"HISTORICAL_RANK_OBSERVATIONAL_ONLY")
        self.assertEqual(merged["historical_archived_symbols_checked"],len(ROSTER))
        self.assertEqual(merged["two_day_verified_rankable_symbols"],len(ROSTER))
        self.assertEqual(len(merged["observed_market_top10"]),10)
        self.assertEqual(merged["ranking_function"],"historical_pit_universe_v1.reconstruct")
        self.assertFalse(merged["original_P2_full_market_rank_certified"])
        self.assertFalse(merged["leader_90d_gate_history_complete"])
        self.assertFalse(merged["eligible_for_live_paper_entries"])
        with self.assertRaisesRegex(ValueError,"SHARD_COUNT_INCOMPLETE"):
            full.merge(DAY,self.symbols,self.signature,pieces[:-1])
        pieces[0]["roster_sha256"]="bad"
        with self.assertRaisesRegex(ValueError,"SHARD_DATE_ROSTER"):
            full.merge(DAY,self.symbols,self.signature,pieces)
    def test_double_404_proven_absent_but_one_sided_404_is_not_absence(self):
        sym="BTCUSDT"
        previous=(dt.date.fromisoformat(DAY)-dt.timedelta(days=1)).isoformat()
        path,_=archive.path_for("spot","spot","klines","1d",sym,previous)
        copy=self.assets.copy()
        copy.pop(archive.BASE+path)
        copy.pop(archive.BASE+path+".CHECKSUM")
        item=full.scan_symbol(sym,previous,DAY,downloader(copy))
        self.assertEqual(item["status"],"OFFICIAL_ARCHIVE_DAY_ABSENT")
        self.assertEqual(item["missing_archive_days"],[previous])
        copy=self.assets.copy();copy.pop(archive.BASE+path+".CHECKSUM")
        broken=full.scan_symbol(sym,previous,DAY,downloader(copy))
        self.assertEqual(broken["status"],"ERROR")
        self.assertIn("CHECKSUM_404_BUT_ARCHIVE_EXISTS",broken["error"])
    def test_bad_zip_sha_and_http451_fail_closed(self):
        sym="BTCUSDT"
        previous="2026-10-09"
        path,_=archive.path_for("spot","spot","klines","1d",sym,DAY)
        copy=self.assets.copy();copy[archive.BASE+path]=b"corrupt ZIP"
        bad=full.scan_symbol(sym,previous,DAY,downloader(copy))
        self.assertEqual(bad["status"],"ERROR")
        self.assertEqual(bad["error_category"],"ARCHIVE_SHA256_MISMATCH")
        def blocked(url):
            raise urllib.error.HTTPError(url,451,"blocked",{},None)
        fail=full.shard(DAY,self.symbols,self.signature,0,blocked,workers=2,now=NOW)
        self.assertEqual(fail["status"],"SOURCE_OR_INTEGRITY_ERRORS")
        self.assertEqual(fail["errors"],100)
        self.assertTrue(all(x["error_category"]=="LEGAL_RESTRICTION_HTTP451"
                            for x in fail["records"]))

if __name__=="__main__":unittest.main()
