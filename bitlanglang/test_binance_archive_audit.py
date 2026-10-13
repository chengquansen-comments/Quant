#!/usr/bin/env python3
import csv,datetime as dt,gzip,hashlib,io,pathlib,tempfile,unittest,urllib.error,zipfile
import binance_archive_audit as a

DAY="2026-10-09"
DAY_START=int(dt.datetime(2026,10,9,tzinfo=dt.timezone.utc).timestamp()*1000)

def archive(interval,micros=False,missing=None):
    interval_ms=a.DAY_MS if interval=="1d" else 300000
    raw=io.BytesIO()
    with zipfile.ZipFile(raw,"w",compression=zipfile.ZIP_DEFLATED) as z:
        f=io.StringIO()
        w=csv.writer(f)
        for i in range(a.DAY_MS//interval_ms):
            if i==missing:continue
            t=DAY_START+i*interval_ms
            if micros:t*=1000
            w.writerow([t,100,101,99,100,13,t,14,15,16,17,0])
        z.writestr("bars.csv",f.getvalue())
    return raw.getvalue()

class OfficialArchiveTests(unittest.TestCase):
    def test_unicode_symbol_url_encoded_and_checksum_uses_original_name(self):
        p,n=a.path_for("spot","spot","klines","1d","币安人生USDT",DAY)
        self.assertIn("%E5%B8%81%E5%AE%89",p)
        self.assertIn("%E5%B8%81%E5%AE%89",p.split("/")[-1])
        self.assertEqual(n,"币安人生USDT-1d-"+DAY+".zip")
        self.assertTrue(a.valid_symbol("TUSDT"))
        self.assertFalse(a.valid_symbol("../USDT"))
        self.assertFalse(a.valid_symbol("BTC/USDT"))
        self.assertFalse(a.valid_symbol("BAD\\\\USDT"))

    def test_paths_and_checksum(self):
        p,n=a.path_for("mark","futures/um","markPriceKlines","5m","BTCUSDT",DAY)
        self.assertIn("data/futures/um/daily/markPriceKlines/BTCUSDT/5m/",p)
        data=archive("5m")
        digest=hashlib.sha256(data).hexdigest()
        self.assertEqual(a.verify_checksum(data,(digest+"  "+n).encode(),n),digest)
        with self.assertRaisesRegex(ValueError,"MISMATCH"):
            a.verify_checksum(data,("0"*64+"  "+n).encode(),n)
    def test_spot_microsecond_and_mark_5m_cadence(self):
        a.parse_candles(archive("1d",micros=True),"spot",DAY,"1d")
        result=a.parse_candles(archive("5m"),"mark",DAY,"5m")
        self.assertEqual(result["bars"],288)
        with self.assertRaisesRegex(ValueError,"CANDLE_CADENCE"):
            a.parse_candles(archive("5m",missing=27),"mark",DAY,"5m")
    def test_legal_451_distinguished_from_missing_archive_and_dns(self):
        blocked=urllib.error.HTTPError("https://data.binance.vision",451,"blocked",{},None)
        missing=urllib.error.HTTPError("https://data.binance.vision",404,"missing",{},None)
        self.assertEqual(a.categorize_error(blocked),"LEGAL_RESTRICTION_HTTP451")
        self.assertEqual(a.categorize_error(missing),"ARCHIVE_NOT_PUBLISHED_OR_MISSING_HTTP404")
        self.assertEqual(a.categorize_error(urllib.error.URLError("dns")),"NETWORK_OR_DNS_FAILURE")
        result=a.inspect(DAY,symbols=("BTCUSDT",),download=lambda _: (_ for _ in ()).throw(blocked))
        self.assertEqual(result["status"],"INCOMPLETE_OR_UNAVAILABLE")
        self.assertEqual(result["failed_categories"],["LEGAL_RESTRICTION_HTTP451"])
        self.assertEqual(result["per_stream_pass_counts"],{"spot":0,"usdm":0,"mark":0})
    def test_verified_bars_export_only_after_checks_and_reproducible(self):
        payload={}
        for label,market,family,interval in a.STREAMS:
            path,name=a.path_for(label,market,family,interval,"BTCUSDT",DAY)
            raw=archive(interval,micros=label=="spot")
            payload[a.BASE+path]=raw
            payload[a.BASE+path+".CHECKSUM"]=(
                hashlib.sha256(raw).hexdigest()+"  "+name).encode()
        with tempfile.TemporaryDirectory() as root:
            directory=pathlib.Path(root)
            once=a.inspect(DAY,symbols=("BTCUSDT",),download=lambda u:payload[u],
                           verified_dir=directory)
            self.assertEqual(once["status"],"PASS_ARCHIVE_HISTORY_ONLY")
            for item in once["files"]:
                target=directory / pathlib.Path(item["verified_bars_file"]).name
                self.assertTrue(target.exists())
                self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(),
                                 item["verified_bars_sha256"])
                with gzip.open(target,mode="rt",encoding="utf-8") as f:
                    self.assertEqual(len(list(csv.reader(f))),item["evidence"]["bars"]+1)
            twice=a.inspect(DAY,symbols=("BTCUSDT",),download=lambda u:payload[u],
                            verified_dir=directory)
            self.assertEqual([x["verified_bars_sha256"] for x in once["files"]],
                             [x["verified_bars_sha256"] for x in twice["files"]])
            payload.pop(next(k for k in payload if "/markPriceKlines/" in k and k.endswith(".CHECKSUM")))
            failed=a.inspect(DAY,symbols=("BTCUSDT",),download=lambda u:payload[u],
                             verified_dir=directory/"failure")
            self.assertEqual(failed["status"],"INCOMPLETE_OR_UNAVAILABLE")
            self.assertFalse((directory/"failure"/f"BTCUSDT_mark_5m_{DAY}.csv.gz").exists())

    def test_full_six_stream_contract_without_network(self):
        assets={}
        for sym in a.SYMBOLS:
            for label,market,fam,interval in a.STREAMS:
                p,n=a.path_for(label,market,fam,interval,sym,DAY)
                raw=archive(interval,micros=label=="spot")
                digest=hashlib.sha256(raw).hexdigest()
                assets[a.BASE+p]=raw
                assets[a.BASE+p+".CHECKSUM"]=(digest+"  "+n).encode()
        result=a.inspect(DAY,download=lambda url:assets[url])
        self.assertEqual(result["status"],"PASS_ARCHIVE_HISTORY_ONLY")
        self.assertEqual(len(result["files"]),6)
        self.assertFalse(result["usable_for_realtime_paper_entry"])
        self.assertFalse(result["usable_as_complete_p2_spot_market_rank"])
        assets.pop(next(k for k in assets if "markPriceKlines/ETH" in k and k.endswith(".zip")))
        missing=a.inspect(DAY,download=lambda url:assets[url])
        self.assertEqual(missing["status"],"INCOMPLETE_OR_UNAVAILABLE")

if __name__=="__main__":unittest.main()
