#!/usr/bin/env python3
import csv,datetime as dt,hashlib,io,unittest,urllib.error,zipfile
import binance_spot_universe_probe as u
import binance_archive_audit as a

DAY="2026-10-10"
NOW=dt.datetime(2026,10,13,tzinfo=dt.timezone.utc)

def universe():
    symbols=["BTCUSDT","ETHUSDT"]+[f"SYM{i:03d}USDT" for i in range(90)]
    return {"symbols":[{"symbol":s,"status":"TRADING","quoteAsset":"USDT",
                        "isSpotTradingAllowed":True} for s in symbols]+
           [{"symbol":"BTCFDUSD","status":"TRADING","quoteAsset":"FDUSD"},
            {"symbol":"BADUSDT","status":"BREAK","quoteAsset":"USDT"}]}

def zipped(day,close=100.0):
    t=int(dt.datetime.fromisoformat(day).replace(tzinfo=dt.timezone.utc).timestamp()*1000000)
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",compression=zipfile.ZIP_DEFLATED) as z:
        f=io.StringIO();csv.writer(f).writerow([t,99,105,98,close,50,0,0,0,0,0,0])
        z.writestr("data.csv",f.getvalue())
    return b.getvalue()

def objects_for(symbols):
    data={}
    for sym in symbols:
        for day in ["2026-10-09",DAY]:
            path,name=a.path_for("spot","spot","klines","1d",sym,day)
            blob=zipped(day,100 if day.endswith("09") else 102)
            data[a.BASE+path]=blob
            data[a.BASE+path+".CHECKSUM"]=(hashlib.sha256(blob).hexdigest()+"  "+name).encode()
    return data

class SpotArchiveUniverseTests(unittest.TestCase):
    def test_single_letter_base_symbol_is_valid_and_not_silently_dropped(self):
        info=universe()
        info["symbols"].append({"symbol":"TUSDT","status":"TRADING","quoteAsset":"USDT",
                                "isSpotTradingAllowed":True})
        info["symbols"].append({"symbol":"币安人生USDT","status":"TRADING","quoteAsset":"USDT",
                                "isSpotTradingAllowed":True})
        selected=u.current_spot_universe(info)
        self.assertIn("TUSDT",selected)
        self.assertIn("币安人生USDT",selected)
        self.assertEqual(len(selected),94)
        self.assertEqual(a.path_for("spot","spot","klines","1d","TUSDT",DAY)[1],
                         "TUSDT-1d-"+DAY+".zip")

    def test_current_universe_filters_and_never_claims_pit(self):
        names=u.current_spot_universe(universe())
        self.assertEqual(len(names),92)
        self.assertNotIn("BADUSDT",names)
        self.assertNotIn("BTCFDUSD",names)
        assets=objects_for(names[:3])
        out=u.probe(DAY,0,3,info_get=lambda _:universe(),
                    download=lambda url:assets[url],now=NOW)
        self.assertEqual(out["status"],"PILOT_PASS")
        self.assertEqual(out["batch_pass"],3)
        self.assertEqual(out["records"][0]["close_to_close_return_pct"],2)
        self.assertFalse(out["original_P2_full_market_rank_certified"])
        self.assertFalse(out["historical_point_in_time_universe_certified"])
        self.assertFalse(out["eligible_for_live_paper_entries"])
        self.assertEqual(len(out["universe_sha256"]),64)
        self.assertIn("not",out["universe_source"].lower())
    def test_404_only_marks_missing_and_never_invents_close(self):
        names=u.current_spot_universe(universe())
        assets=objects_for(names[:3])
        bad_url=next(x for x in assets if x.endswith(".zip") and "BTCUSDT" in x)
        assets.pop(bad_url)
        def fetch(url):
            if url not in assets:raise urllib.error.HTTPError(url,404,"missing",{},None)
            return assets[url]
        out=u.probe(DAY,0,3,info_get=lambda _:universe(),download=fetch,now=NOW)
        self.assertEqual(out["status"],"PILOT_INCOMPLETE")
        fails=[x for x in out["records"] if x["status"]=="FAIL"]
        self.assertEqual(len(fails),1)
        self.assertEqual(fails[0]["error_category"],"ARCHIVE_NOT_PUBLISHED_OR_MISSING_HTTP404")
        self.assertNotIn("close_to_close_return_pct",fails[0])
    def test_historical_date_and_batch_guardrails(self):
        with self.assertRaises(ValueError):
            u.probe("2026-10-12",info_get=lambda _:universe(),now=NOW)
        with self.assertRaises(ValueError):
            u.probe(DAY,batch_size=1000,info_get=lambda _:universe(),now=NOW)
        with self.assertRaises(ValueError):
            u.probe(DAY,batch_index=100,info_get=lambda _:universe(),now=NOW)
        with self.assertRaises(ValueError):
            u.current_spot_universe({"symbols":[{"symbol":"BTCUSDT","quoteAsset":"USDT","status":"TRADING"}]})
    def test_corrupt_checksum_fails_closed(self):
        names=u.current_spot_universe(universe())
        assets=objects_for(names[:1])
        digest=next(x for x in assets if x.endswith(".CHECKSUM"))
        assets[digest]=("0"*64+"  bad.zip").encode()
        out=u.probe(DAY,0,1,info_get=lambda _:universe(),
                    download=lambda k:assets[k],now=NOW)
        self.assertEqual(out["status"],"PILOT_INCOMPLETE")
        self.assertNotIn("close_to_close_return_pct",out["records"][0])

if __name__=="__main__":unittest.main()
