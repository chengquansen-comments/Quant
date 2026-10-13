#!/usr/bin/env python3
"""Offline contract tests: 13 anonymous public endpoint probes, no real orders."""
import datetime as dt,unittest,urllib.error
import public_venue_probe as p

DAYMS=p.DAY_MS
FIVEMS=p.FIVE_MS
DAY=1791849600000 # multiple of UTC calendar day length, validation checks alignment.
DAY=(DAY//DAYMS)*DAYMS
FIVE=(DAY//FIVEMS)*FIVEMS

def okx_ohlc(ts,mark=False):
    return [str(ts),"100","103","99","102","12","1200","1200","1"] if not mark else [
        str(ts),"100","103","99","102","1"]

def sample(url):
    if "/api/v5/public/instruments?instType=SPOT" in url:
        return {"code":"0","data":[{"instId":"BTC-USDT","quoteCcy":"USDT",
                 "state":"live","instType":"SPOT"}]+[
                 {"instId":f"ASSET{i}-USDT","quoteCcy":"USDT",
                  "state":"live","instType":"SPOT"} for i in range(25)]}
    if "/api/v5/public/instruments?instType=SWAP" in url:
        return {"code":"0","data":[{"instId":"BTC-USDT-SWAP","settleCcy":"USDT",
                                    "state":"live","instType":"SWAP"}]}
    if "/api/v5/market/mark-price-candles" in url:
        return {"code":"0","data":[okx_ohlc(FIVE,True)]}
    if "/api/v5/market/candles?" in url and "bar=1Dutc" in url:
        return {"code":"0","data":[okx_ohlc(DAY)]}
    if "/api/v5/market/candles?" in url:
        return {"code":"0","data":[okx_ohlc(FIVE)]}
    if "/api/v5/public/mark-price?" in url:
        return {"code":"0","data":[{"instId":"BTC-USDT-SWAP",
                                   "markPx":"102.1","ts":str(FIVE)}]}
    if "/api/v5/public/funding-rate-history?" in url:
        return {"code":"0","data":[{"fundingTime":str(FIVE),
                                    "realizedRate":"0.0001","fundingRate":"0.0002"}]}
    if url.endswith("/0/public/AssetPairs"):
        return {"error":[],"result":{"XBTUSDT":{"quote":"USDT"},
            **{f"X{i}":{"quote":"USD"} for i in range(25)}}}
    if url.endswith("/derivatives/api/v3/instruments"):
        return {"result":"success","instruments":[{"symbol":"PF_XBTUSD"}]}
    if "/api/charts/v1/" in url:
        return {"candles":[{"time":FIVE,"open":"100","high":"103",
                            "low":"99","close":"102","volume":12}]}
    if url.endswith("/products"):
        return [{"id":"BTC-USD","quote_currency":"USD"}]+[
            {"id":f"FOO{i}-USDT","quote_currency":"USDT"} for i in range(25)]
    if "/products/BTC-USD/candles?" in url:
        return [[FIVE//1000,99,103,100,102,15]]
    raise AssertionError("unexpected outgoing URL: "+url)

class PublicVenueProbeTests(unittest.TestCase):
    def test_every_public_endpoint_valid_no_cross_venue_ledger(self):
        calls=[]
        def fetch(url):
            calls.append(url)
            return sample(url)
        report=p.run(fetch,dt.datetime(2026,10,13,tzinfo=dt.timezone.utc))
        self.assertEqual(report["status"],"OKX_FULL_PUBLIC_STACK_REACHABLE")
        self.assertEqual(len(calls),13)
        self.assertEqual(set(report["venues"]),{"okx","kraken","coinbase"})
        self.assertTrue(all(x["status"]=="PASS" for group in report["venues"].values()
                            for x in group.values()))
        self.assertFalse(report["okx_p2_p8_strategy_parity_certified"])
        self.assertFalse(report["cross_venue_spot_swap_mark_funding_mix_allowed"])
        self.assertFalse(report["live_order_or_account_access"])
        self.assertFalse(report["original_binance_paper_state_unchanged"] is False)
        self.assertNotIn("Authorization",str(report))
    def test_okx_451_separated_from_successful_other_venues(self):
        def fetch(url):
            if url.startswith("https://www.okx.com"):
                raise urllib.error.HTTPError(url,451,"Unavailable For Legal Reasons",{},None)
            return sample(url)
        report=p.run(fetch)
        self.assertFalse(report["okx_public_market_stack_reachable"])
        self.assertEqual(report["venues"]["okx"]["swap_trade_5m"]["category"],
                         "REGIONAL_OR_PROVIDER_RESTRICTION_HTTP_451")
        self.assertEqual(report["venues"]["kraken"]["spot_universe"]["status"],"PASS")
        self.assertEqual(report["venues"]["coinbase"]["spot_trade_5m"]["status"],"PASS")
        self.assertFalse(report["no_auto_fallback_or_auto_resume"] is False)
    def test_okx_provider_error_zero_only_and_not_funding_forecast(self):
        d=sample("https://www.okx.com/api/v5/public/funding-rate-history?instId=BTC-USDT-SWAP")
        self.assertEqual(p.okx_funding(d)["realized_funding_records"],1)
        d["data"][0].pop("realizedRate")
        with self.assertRaisesRegex(ValueError,"REALIZED_FUNDING"):
            p.okx_funding(d)
        with self.assertRaisesRegex(ValueError,"OKX_PROVIDER_CODE"):
            p.okx_data({"code":"50011","data":[]})
    def test_utc_close_5m_and_mark_confirm_validation(self):
        self.assertEqual(p.okx_candles({"code":"0","data":[okx_ohlc(DAY)]},DAYMS)
                         ["closed_bar_count"],1)
        incomplete=okx_ohlc(FIVE);incomplete[-1]="0"
        with self.assertRaisesRegex(ValueError,"NO_COMPLETED_BARS"):
            p.okx_candles({"code":"0","data":[incomplete]},FIVEMS)
        with self.assertRaisesRegex(ValueError,"ALIGNMENT"):
            p.okx_candles({"code":"0","data":[okx_ohlc(FIVE+20)]},FIVEMS)
        self.assertEqual(p.okx_candles({"code":"0","data":[okx_ohlc(FIVE,True)]},
                                        FIVEMS,mark=True)["closed_bar_count"],1)
    def test_coinbase_candle_schema_and_kraken_mark_schema(self):
        self.assertEqual(p.coinbase_candles(sample("https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=300"))["recent_5m_bars"],1)
        self.assertEqual(p.kraken_candles(sample("https://futures.kraken.com/api/charts/v1/mark/PF_XBTUSD/5m?count=10"))["candles_read"],1)

if __name__=="__main__":unittest.main()
