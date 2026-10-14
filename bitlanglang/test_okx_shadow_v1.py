#!/usr/bin/env python3
"""Offline OKX native Spot -> frozen P2 research -> native SWAP Mark/Funding."""
import datetime as dt,urllib.parse,unittest
from unittest import mock
import okx_shadow_v1 as okx

DAY_MS=okx.DAY_MS
FIVE_MS=okx.FIVE_MS
UTC=dt.timezone.utc
NOW=int(dt.datetime(2026,10,13,4,5,tzinfo=UTC).timestamp()*1000)
DAY=NOW//DAY_MS*DAY_MS-DAY_MS
SYMBOLS=["BTCUSDT","ETHUSDT"]+[f"X{i:03d}USDT" for i in range(110)]

def time_bars(sym,limit,bar):
    date=NOW//DAY_MS*DAY_MS
    interval=DAY_MS if bar=="1Dutc" else FIVE_MS
    now_floor=NOW//interval*interval
    count=min(int(limit),121)
    rows=[]
    for i in range(count):
        t=now_floor-i*interval
        age=(t-(date-DAY_MS))//DAY_MS
        rank=SYMBOLS.index(sym)
        close=100.
        if bar=="1Dutc" and t==date-DAY_MS and rank>=2:close+=rank
        o,h,l=100.,max(140.,close+2.),90.
        flag="0" if i==0 else "1"
        rows.append([str(t),str(o),str(h),str(l),str(close),"10","1000","1000",flag])
    return rows

def native_test_fetch(url):
    parts=urllib.parse.urlsplit(url)
    q=urllib.parse.parse_qs(parts.query)
    p=parts.path
    if p=="/api/v5/public/time":
        return {"code":"0","data":[{"ts":str(NOW)}]}
    if p=="/api/v5/public/instruments":
        typ=q["instType"][0]
        if typ=="SPOT":
            entries=[{"instId":s[:-4]+"-USDT","instType":"SPOT",
                      "quoteCcy":"USDT","baseCcy":s[:-4],"state":"live",
                      "listTime":str(DAY-365*DAY_MS)} for s in SYMBOLS]
        else:
            entries=[{"instId":s[:-4]+"-USDT-SWAP","instType":"SWAP",
                      "settleCcy":"USDT","state":"live"} for s in SYMBOLS]
        return {"code":"0","data":entries}
    if p=="/api/v5/market/candles":
        sym=q["instId"][0].split("-")[0]+"USDT"
        return {"code":"0","data":time_bars(sym,q["limit"][0],q["bar"][0])}
    if p=="/api/v5/market/mark-price-candles":
        inst=q["instId"][0]
        sym=inst.split("-")[0]+"USDT"
        data=time_bars(sym,q["limit"][0],"5m")
        return {"code":"0","data":[x[:5]+[x[8]] for x in data]}
    if p=="/api/v5/public/funding-rate-history":
        return {"code":"0","data":[{"fundingTime":str(NOW-8*3600000),
                                    "realizedRate":"0.0001"}]}
    raise AssertionError("unexpected URL "+url)

class OKXShadowTests(unittest.TestCase):
    def client(self,fetch=native_test_fetch):
        return okx.OKXShadow(fetch=fetch,pace=False)
    def test_okx_native_mapping_unicode_and_swaps_do_not_mix(self):
        self.assertEqual(okx.native_symbol("BTC-USDT"),"BTCUSDT")
        self.assertEqual(okx.native_symbol("BTC-USDT-SWAP",True),"BTCUSDT")
        self.assertEqual(okx.native_symbol("币安人生-USDT"),"币安人生USDT")
        with self.assertRaisesRegex(okx.OKXSourceError,"UNSAFE"):
            okx.native_symbol("BTC/USDT-USDT")
        with self.assertRaisesRegex(okx.OKXSourceError,"UNSAFE"):
            okx.native_symbol("../-USDT")
    def test_completed_only_utc_daily_and_mark_bars(self):
        client=self.client()
        bars=client.daily("BTC-USDT",3,NOW)
        self.assertEqual(len(bars),2)
        self.assertIn(DAY,bars)
        self.assertNotIn(DAY+DAY_MS,bars)
        f=client.futures_five("BTC-USDT-SWAP",NOW)
        self.assertGreaterEqual(f["aligned_bars"],3)
        self.assertEqual(f["latest_closed_bar_ms"],NOW//FIVE_MS*FIVE_MS-FIVE_MS)
        e=client.funding("BTC-USDT-SWAP",NOW)
        self.assertEqual(e["settled_records"],1)
    def test_full_spot_universe_all_market_rank_and_90d_frozen_gates(self):
        report=okx.load_daily_snapshot(self.client(),NOW)
        self.assertEqual(report["spot_usdt_symbols"],112)
        self.assertEqual(report["swap_usdt_symbols"],112)
        self.assertEqual(report["rankable_closed_two_day_alts"],110)
        self.assertEqual(len(report["top10"]),10)
        self.assertEqual(report["top10"][0]["symbol"],"X109USDT")
        self.assertEqual(report["top10"][0]["native_usdt_swap_id"],"X109-USDT-SWAP")
        self.assertTrue(report["btc_90d_complete"])
        self.assertTrue(report["eth_90d_complete"])
        self.assertIn("new_long_permission",report["market_season_original_md"])
        self.assertEqual(len([x for x in report["top10"]
                              if "hard_gates_independent" in x]),10)
        self.assertTrue(all("hard2" in x["hard_gates_independent"]
                            for x in report["top10"]))
        self.assertTrue(all(x["hard_gates_independent"]["hard2_evidence"]["passed"]
                            == (x["hard_gates_independent"]["hard2"]=="PASS")
                            for x in report["top10"] if x["history_90d_complete"]))
        import okx_original_md_daily
        dummy={"status":"OKX_SHADOW_RESEARCH_ONLY",
               "observed_at_utc":"2026-10-13T04:00:00+00:00",
               "native_data":report,
               "btc_swap_5m_and_mark":{"aligned_bars":11},
               "btc_swap_realized_funding":{"settled_records":10}}
        md=okx_original_md_daily.render(dummy)
        for heading in ("一、看温度","二、选龙头","三、持续观察池",
                        "四、定位置","五、5分钟","六、资金三分法",
                        "七、今日行动"):
            self.assertIn(heading,md)
        self.assertIn("第一档平一半",md)
        self.assertIn("第三次不做",md)
        self.assertIn("不追涨",md)
        self.assertIn("研究代理与原文必须区分",md)
        self.assertIn("BTC合约Funding已读取",md)
        self.assertIn("NO NEW LONG",md)
        self.assertNotIn("已验证可执行买点：1",md)
        season=report["market_season"]
        self.assertIn(season["season"],("SPRING","SUMMER","AUTUMN","WINTER"))
        self.assertEqual(season["spot_alts_with_closed_2d"],110)
        self.assertEqual(season["spot_alts_with_closed_3d"],110)
        self.assertFalse(season["strategy_original_season_certified"])
        self.assertFalse(season["season_alone_is_trade_signal"])
        self.assertTrue(all(r["history_90d_complete"] for r in report["top10"]))
        self.assertTrue(all("hard1_good_daily_structure" in r["gate_research"] for r in report["top10"]))
        self.assertFalse(report["p2_native_okx_shadow_tradable"])
        self.assertFalse(report["historical_30d_watchlist_warmup_complete"])
        five=report["five_minute_preconditions"]
        self.assertEqual(five["date_utc"],report["date_utc"])
        self.assertEqual(five["market_season_permission"],
                         report["market_season_original_md"]["new_long_permission"])
        self.assertEqual(five["eligible_symbol_count"],len(five["eligible_symbols"]))
        self.assertEqual(len(five["independent_three_hard_gates_on_latest_closed_day"]),
                         len(report["active_spot_watchlist_30d"]["latest_watchlist"]))
        for item in report["active_spot_watchlist_30d"]["latest_watchlist"]:
            gates=item["latest_three_hard_gates"]
            self.assertEqual(item["latest_three_hard_gates_day_utc"],report["date_utc"])
            self.assertEqual(gates["all_three"],
                             all(gates[f"hard{i}"]=="PASS" for i in (1,2,3)))
            self.assertEqual(item["symbol"] in five["eligible_symbols"],
                             gates["all_three"] and five["market_season_permission"])
        replay=report["active_spot_watchlist_30d"]
        self.assertTrue(replay["complete"])
        self.assertEqual(replay["replayed_utc_days"],31)
        self.assertEqual(len(replay["daily_replay"]),31)
        self.assertEqual(replay["daily_replay"][-1]["original_top10"],
                         [x["symbol"] for x in report["top10"]])
        self.assertTrue(replay["current_live_spot_survivorship_bias"])
        self.assertFalse(replay["historical_full_universe_pit_certified"])
        self.assertFalse(replay["eligible_to_auto_trade"])
    def test_no_qualified_alt_skips_both_daily_btc_5m_api_paths(self):
        # This is the regression for the unconditional BTC 5m fetch formerly
        # present in snapshot() even when the alt 5m eligibility list was empty.
        class RecordingClient:
            def __init__(self):
                self.ms=int(dt.datetime.now(UTC).timestamp()*1000)
                self.five_calls=[]
                self.funding_calls=[]
            def server_ms(self):
                return self.ms
            def instruments(self):
                return {},{},{"BTCUSDT":"BTC-USDT-SWAP"}
            def futures_five(self,inst,ts):
                self.five_calls.append((inst,ts))
                return {"aligned_bars":7}
            def funding(self,inst,ts):
                self.funding_calls.append((inst,ts))
                return {"settled_records":1}
        fake=RecordingClient()
        daily={"five_minute_preconditions":{
            "status":"SKIP_5M","eligible_symbols":[],"eligible_symbol_count":0}}
        with mock.patch.object(okx,"load_daily_snapshot",return_value=daily):
            result=okx.snapshot(fake)
        self.assertEqual(fake.five_calls,[])
        self.assertEqual(result["daily_snapshot_5m_market_api_requests"],0)
        self.assertFalse(result["five_minute_fetch_started"])
        self.assertEqual(result["btc_swap_5m_and_mark"]["aligned_bars"],0)
        self.assertEqual(result["btc_swap_5m_and_mark"]["status"],
                         "SKIPPED_NO_ELIGIBLE_ALT")
        self.assertEqual(result["btc_swap_5m_and_mark"]["exchange_api_requests_during_5m_fetch"],0)
        self.assertEqual(len(fake.funding_calls),1)

    def test_even_qualified_daily_does_not_fetch_5m_delegates_to_separate_observer(self):
        class RecordingClient:
            def __init__(self):
                self.ms=int(dt.datetime.now(UTC).timestamp()*1000)
                self.five_calls=0
            def server_ms(self):
                return self.ms
            def instruments(self):
                return {},{},{"BTCUSDT":"BTC-USDT-SWAP"}
            def futures_five(self,inst,ts):
                self.five_calls+=1
                return {"aligned_bars":7}
            def funding(self,inst,ts):
                return {"settled_records":1}
        fake=RecordingClient()
        daily={"five_minute_preconditions":{
            "status":"GATE_READY","eligible_symbols":["ALPHAUSDT"],"eligible_symbol_count":1}}
        with mock.patch.object(okx,"load_daily_snapshot",return_value=daily):
            result=okx.snapshot(fake)
        self.assertEqual(fake.five_calls,0)
        self.assertEqual(result["daily_snapshot_5m_market_api_requests"],0)
        self.assertFalse(result["five_minute_fetch_started"])
        self.assertEqual(result["btc_swap_5m_and_mark"]["status"],
                         "DELEGATED_TO_QUALIFIED_ALT_5M_OBSERVER")
        self.assertEqual(result["btc_swap_5m_and_mark"]["eligible_symbols"],
                         ["ALPHAUSDT"])

    def test_no_candidate_daily_report_discloses_5m_api_zero(self):
        import okx_original_md_daily as report
        daily=okx.load_daily_snapshot(self.client(),NOW)
        dummy={"status":"OKX_SHADOW_RESEARCH_ONLY",
               "observed_at_utc":"2026-10-13T04:05:00+00:00",
               "native_data":daily,
               "btc_swap_5m_and_mark":{"status":"SKIPPED_NO_ELIGIBLE_ALT","aligned_bars":0},
               "btc_swap_realized_funding":{"settled_records":1}}
        rendered=report.render(dummy)
        self.assertIn("未发起任何5分钟成交K线或Mark API请求（0次）",rendered)

    def test_season_fails_closed_if_market_breadth_is_missing(self):
        b=[{"t":DAY-(89-i)*DAY_MS,"o":100,"h":102,"l":98,
            "c":100,"v":10} for i in range(90)]
        with self.assertRaisesRegex(okx.OKXSourceError,"SEASON_BREADTH_INCOMPLETE"):
            okx.classify_market_season(b,{"BTCUSDT":{}},dt.datetime.fromtimestamp(DAY/1000,UTC).date())
    def test_incomplete_daily_symbol_fails_closed_not_silently_ranked(self):
        def broken(url):
            if "/api/v5/market/candles" in url and "X031-USDT" in url:
                raise OSError("simulated connectivity failure")
            return native_test_fetch(url)
        with self.assertRaisesRegex(okx.OKXSourceError,"FULL_SPOT_DAILY_INCOMPLETE"):
            okx.load_daily_snapshot(self.client(broken),NOW)
    def test_five_minute_mark_gap_is_not_substituted_by_trade(self):
        def broken(url):
            data=native_test_fetch(url)
            if "/api/v5/market/mark-price-candles" in url:
                data["data"]=data["data"][3:]
            return data
        with self.assertRaisesRegex(okx.OKXSourceError,"5M_TRADE_MARK_GAP"):
            self.client(broken).futures_five("BTC-USDT-SWAP",NOW)
    def test_replay_is_insufficient_without_120_closed_btc_days(self):
        btc={DAY-i*DAY_MS:{"t":DAY-i*DAY_MS,"o":1,"h":2,"l":0.5,"c":1,"v":1}
             for i in range(100)}
        r=okx.replay_active_spot_watchlist({"BTCUSDT":btc},dt.datetime.fromtimestamp(
            DAY/1000,UTC).date())
        self.assertFalse(r["complete"])
        self.assertEqual(r["status"],"INSUFFICIENT_HISTORY")
        self.assertEqual(r["latest_watchlist"],[])
        self.assertFalse(r["eligible_to_auto_trade"])

    def test_missing_90d_is_marked_not_replaced(self):
        def short(url):
            data=native_test_fetch(url)
            if "instId=X109-USDT" in url and "limit=121" in url:
                data["data"]=data["data"][:12]
            return data
        report=okx.load_daily_snapshot(self.client(short),NOW)
        leaders=report["top10"]
        self.assertEqual(leaders[0]["symbol"],"X109USDT")
        self.assertFalse(leaders[0]["history_90d_complete"])
        self.assertFalse(leaders[0]["gate_research"]["qualified_research_proxy"])

if __name__=="__main__":unittest.main()
