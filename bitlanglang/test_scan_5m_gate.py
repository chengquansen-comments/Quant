#!/usr/bin/env python3
"""Regression: old daily scanner cannot fetch ANY 5m unless an alt passes
spring/summer plus three closed daily leader gates. No network is used."""
import datetime as dt
import time
import unittest
from unittest import mock

import scan

DAY_MS=86400000
FIVE_MS=300000
DAY=int(time.time()*1000)//DAY_MS*DAY_MS

def binance_bar(ts):
    return [ts,"100","102","98","100","10",ts+DAY_MS-1,
            "1000",100,"5","5","0"]
def okx_bar(ts):
    return [str(ts),"100","102","98","100","10","100","100","1"]

def flat_daily(symbol,count=100,okx=False):
    bars=[DAY-(count-i)*DAY_MS for i in range(count)]
    return [okx_bar(t) if okx else binance_bar(t) for t in reversed(bars) if okx] if okx else [binance_bar(t) for t in bars]

class DailyGateBefore5MTests(unittest.TestCase):
    def test_binance_daily_top10_never_requests_five_minutes_while_screening(self):
        requested=[]
        syms=[f"ALT{i}USDT" for i in range(10)]
        def fake_req(base,path,**p):
            requested.append((path,p))
            if path=="/api/v3/exchangeInfo":
                return {"symbols":[{"symbol":sym,"quoteAsset":"USDT",
                                    "status":"TRADING","isSpotTradingAllowed":True}
                                   for sym in ["BTCUSDT","ETHUSDT"]+syms]}
            if path=="/api/v3/ticker/24hr":
                return [{"symbol":sym,"priceChangePercent":str(10-i)}
                        for i,sym in enumerate(syms)]
            if path=="/api/v3/klines":
                assert p["interval"]=="1d","UNAUTHORIZED_FIVE_MINUTE_REQUEST"
                return flat_daily(p["symbol"])
            raise AssertionError("unexpected endpoint "+path)
        with mock.patch.object(scan,"req",side_effect=fake_req):
            source,top,coins,select=scan.run_binance()
            self.assertEqual(len(top),10)
            daily={x:coins[x]["1d"] for x in select["original_top10"]}
            gate=scan.eligible_daily_for_five(source,coins,select,daily,int(time.time()*1000))
            self.assertFalse(gate["season"]["new_long_permission"])
            self.assertEqual(gate["qualified_symbols"],[])
            result=scan.fetch_only_qualified_five(source,gate["qualified_symbols"],coins)
        self.assertEqual(result["five_minute_api_requests"],0)
        self.assertFalse(any(p.get("interval")=="5m" or p.get("bar")=="5m"
                             for _,p in requested))
        self.assertTrue(all(not v["5m"] for v in coins.values()))

    def test_okx_daily_top10_never_requests_five_minutes_while_screening(self):
        requested=[]
        syms=[f"ALT{i}-USDT" for i in range(10)]
        def fake_req(base,path,**p):
            requested.append((path,p))
            if path=="/api/v5/market/tickers":
                return {"code":"0","data":[{"instId":sym,"last":"110",
                        "open24h":str(100+i)} for i,sym in enumerate(syms)]}
            if path=="/api/v5/market/history-candles":
                assert p["bar"]=="1Dutc","UNAUTHORIZED_FIVE_MINUTE_REQUEST"
                return {"code":"0","data":flat_daily(p["instId"],okx=True)}
            raise AssertionError("unexpected endpoint "+path)
        with mock.patch.object(scan,"req",side_effect=fake_req):
            source,top,coins,select=scan.run_okx()
            self.assertEqual(len(top),10)
            daily={x:coins[x]["1d"] for x in select["original_top10"]}
            gate=scan.eligible_daily_for_five(source,coins,select,daily,int(time.time()*1000))
            self.assertFalse(gate["season"]["new_long_permission"])
            self.assertEqual(gate["qualified_symbols"],[])
            result=scan.fetch_only_qualified_five(source,gate["qualified_symbols"],coins)
        self.assertEqual(result["five_minute_api_requests"],0)
        self.assertFalse(any(p.get("interval")=="5m" or p.get("bar")=="5m"
                             for _,p in requested))
        self.assertTrue(all(not v["5m"] for v in coins.values()))

    def test_season_and_all_three_daily_gates_must_both_pass(self):
        import original_md_diagnostics as diagnostics
        symbols=["ALT0USDT","ALT1USDT"]
        coins={"BTCUSDT":{"1d":[]},"ETHUSDT":{"1d":[]}}
        coins.update({s:{"1d":[]} for s in symbols})
        selection={"original_top10":symbols}
        evidence={s:[] for s in symbols}
        def hard(sym,*args):
            return {"three_hard_gates_individually_pass":sym=="ALT1USDT"}
        with mock.patch.object(diagnostics,"bars_of",return_value=[]),mock.patch.object(
                diagnostics,"hard_gates_original_ten",side_effect=hard),mock.patch.object(
                diagnostics,"market_season",return_value={"new_long_permission":False}):
            denied=scan.eligible_daily_for_five(
                "binance",coins,selection,evidence,int(time.time()*1000))
        self.assertEqual(denied["qualified_symbols"],[])
        self.assertEqual(denied["status"],"SKIP_5M")
        with mock.patch.object(diagnostics,"bars_of",return_value=[]),mock.patch.object(
                diagnostics,"hard_gates_original_ten",side_effect=hard),mock.patch.object(
                diagnostics,"market_season",return_value={"new_long_permission":True}):
            allowed=scan.eligible_daily_for_five(
                "binance",coins,selection,evidence,int(time.time()*1000))
        self.assertEqual(allowed["qualified_symbols"],["ALT1USDT"])
        self.assertEqual(allowed["status"],"GATE_READY")

    def test_one_qualified_coin_only_fetches_its_own_five_not_btc_or_others(self):
        requested=[]
        time_base=int(time.time()*1000)//FIVE_MS*FIVE_MS
        def fake_req(base,path,**p):
            requested.append((path,p))
            if path!="/api/v3/klines" or p.get("interval")!="5m":
                raise AssertionError("ONLY_QUALIFIED_FIVE_MINUTE_ALLOWED")
            return [[time_base-(100-i)*FIVE_MS,"10","12","9","11","10",
                     time_base-(100-i)*FIVE_MS+FIVE_MS-1] for i in range(100)]
        coins={sym:{"1d":[],"5m":[]} for sym in
               ("BTCUSDT","ETHUSDT","ALT0USDT","ALT1USDT")}
        with mock.patch.object(scan,"req",side_effect=fake_req):
            result=scan.fetch_only_qualified_five("binance",["ALT1USDT"],coins)
        self.assertEqual(result["five_minute_api_requests"],1)
        self.assertEqual(result["symbols_fetched"],["ALT1USDT"])
        self.assertEqual(len(coins["ALT1USDT"]["5m"]),100)
        self.assertEqual(coins["BTCUSDT"]["5m"],[])
        self.assertEqual(coins["ETHUSDT"]["5m"],[])
        self.assertEqual(coins["ALT0USDT"]["5m"],[])
        self.assertEqual([r[1]["symbol"] for r in requested],["ALT1USDT"])

    def test_no_eligible_does_not_even_request_optional_contract_mark(self):
        with mock.patch.object(scan,"req",side_effect=AssertionError("NO_HTTP_ALLOWED")):
            out=scan.fetch_only_qualified_five("okx",[],{"BTC-USDT":{"5m":[]}})
        self.assertEqual(out["five_minute_api_requests"],0)
        self.assertEqual(out["reason"],"NO_ELIGIBLE_ALT_SKIP_5M")

if __name__=="__main__":
    unittest.main()
