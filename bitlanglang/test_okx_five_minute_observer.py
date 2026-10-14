#!/usr/bin/env python3
"""Deterministic, offline, no-exchange-keys tests for OKX five-minute observer."""
import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

import okx_five_minute_observer as five
import okx_shadow_v1 as okx

UTC = dt.timezone.utc
NOW = int(dt.datetime(2026, 10, 13, 4, 6, tzinfo=UTC).timestamp() * 1000)
LAST = (NOW // okx.FIVE_MS) * okx.FIVE_MS - okx.FIVE_MS

def snapshot(now=NOW):
    return {
        "status": "OKX_SHADOW_RESEARCH_ONLY",
        "observed_at_utc": five.utc_iso(now - 3600000),
        "native_data": {
            "market": "OKX_NATIVE_ONLY",
            "date_utc": "2026-10-12",
            "market_season_original_md": {"new_long_permission": True},
            "five_minute_preconditions": {
                "date_utc": "2026-10-12",
                "market_season_permission": True,
                "eligible_symbols": ["ALPHAUSDT"],
                "eligible_symbol_count": 1},
            "active_spot_watchlist_30d": {
                "complete": True, "replayed_utc_days": 31,
                "latest_watchlist": [{
                    "symbol": "ALPHAUSDT", "admission_day": "2026-10-02",
                    "rank_at_admission": 1,
                    "latest_three_hard_gates_day_utc": "2026-10-12",
                    "latest_three_hard_gates": {
                        "hard1": "PASS", "hard2": "PASS", "hard3": "PASS",
                        "all_three": True}
                }]
            }
        }
    }

def inject_daily_research_candidate(snap, symbol="ALPHAUSDT"):
    states = [{"buy_point":kind, "state":"RESEARCH_CANDIDATE" if i==0 else "WAITING",
               "reason":"synthetic_fixture", "confirmed_original_md":False,
               "eligible_for_trade":False}
              for i,kind in enumerate(("BUY1_LAUNCH_RETEST",
                                        "BUY2_FIRST_SECOND_PULLBACK",
                                        "BUY3_SECOND_WAVE_BOX"))]
    snap["native_data"]["three_buy_points_research"]={
        symbol:{"version":"okx-buy-point-states-v1.0","symbol":symbol,
                "day_utc":snap["native_data"]["date_utc"],
                "confirmed_original_md_buy_point":False,
                "eligible_for_order":False,
                "states":states,
                "research_candidate_types":["BUY1_LAUNCH_RETEST"]}}
    return snap

class FakeOKX:
    def __init__(self, now=NOW, missing_mark=False, no_swap=False):
        self.now = now
        self.missing_mark = missing_mark
        self.no_swap = no_swap
        self.calls = []

    def server_ms(self):
        return self.now

    def instruments(self):
        return {}, {}, {} if self.no_swap else {"ALPHAUSDT": "ALPHA-USDT-SWAP"}

    def get(self, path, **params):
        self.calls.append((path, params))
        assert params["instId"] == "ALPHA-USDT-SWAP"
        assert params["bar"] == "5m"
        assert params["limit"] == 12
        # Ordered oldest to newest: local low at index 2; 3 closed bars
        # index 3,4,5 do not break it; final candle index 6 breaks above 5.
        candles = [
            (10, 12, 9, 11),
            (10, 12, 9, 11),
            (9, 10, 8, 9),
            (9, 11, 8.1, 10),
            (10, 11, 8.5, 10),
            (10, 11, 9, 10),
            (10, 12, 9, 11.5),
        ]
        is_mark = "mark-price" in path
        rows = []
        rows.append([
            str(LAST + okx.FIVE_MS), "11", "12", "10", "11", *(
                ["0"] if is_mark else ["1", "1", "1", "0"]
            )
        ])
        # P3 scans eight completed candles (one prior and the original seven),
        # while P2 still evaluates the final seven only.
        candles=[(10,12,9,11)]+candles
        for i, (o,h,l,c) in reversed(list(enumerate(candles))):
            if is_mark and self.missing_mark and i == 7:
                continue
            # x[5] = spot volume for trade, x[8] = confirm
            base = [str(LAST - (7 - i) * okx.FIVE_MS),
                    str(o), str(h), str(l), str(c)]
            rows.append(base + (["1"] if is_mark else ["10", "10", "10", "1"]))
        return {"code": "0", "data": rows}

class FakeP3RiskOKX(FakeOKX):
    """P2 confirmation happened one complete bar ago; P3 now uses actual
    closed successor swap trade/mark open and same-contract 90 daily bars."""
    def get(self,path,**params):
        self.calls.append((path,params))
        assert params["instId"]=="ALPHA-USDT-SWAP"
        if params["bar"]=="1Dutc":
            assert params["limit"]==100
            day=int(dt.datetime(2026,10,12,tzinfo=UTC).timestamp()*1000)
            rows=[]
            for i in range(90):
                h=12. if i==25 else (14. if i==48 else 10.5)
                t=day-(89-i)*okx.DAY_MS
                rows.append([str(t),"10",str(h),"9","10","100","100","100","1"])
            # Provide a still-open candle; decoder is required to ignore it.
            rows.append([str(day+okx.DAY_MS),"10","30","9","10","0","0","0","0"])
            return {"code":"0","data":list(reversed(rows))}
        assert params["bar"]=="5m"
        assert params["limit"]==12
        trades=[
            (10.2,10.5,10.0,10.3),
            (10.2,10.5,9.8,10.3),
            (9.8,10.2,9.5,9.9),
            (9.9,10.3,9.6,10.1),
            (10.1,10.4,9.7,10.2),
            (10.2,10.5,9.8,10.3),
            (10.4,11.6,10.0,11.5),
            (10.,10.7,9.8,10.3),
        ]
        mark="mark-price" in path
        out=[]
        out.append([str(LAST+okx.FIVE_MS),"10","11","9","10"]+
                   (["0"] if mark else ["0","0","0","0"]))
        for i,(o,h,l,close) in reversed(list(enumerate(trades))):
            if mark and i==7:
                o=10.01
            out.append([str(LAST-(7-i)*okx.FIVE_MS),str(o),str(h),
                        str(l),str(close)]+
                       (["1"] if mark else ["10","10","10","1"]))
        return {"code":"0","data":out}

class FiveMinuteObserverTests(unittest.TestCase):
    def test_gate_only_ready_emits_parseable_json_without_exchange(self):
        snap = snapshot()
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            (root / "daily.json").write_text(json.dumps(snap), encoding="utf8")
            argv = ["okx_five_minute_observer.py", "--gate-only",
                    "--snapshot", str(root/"daily.json"),
                    "--out-dir", str(root/"reports")]
            with mock.patch.object(sys, "argv", argv), mock.patch.object(
                    five.time, "time", return_value=NOW/1000):
                five.main()
            gate = json.loads((root/"reports"/"gate.json").read_text(encoding="utf8"))
            self.assertEqual(gate["status"], "GATE_READY")
            self.assertEqual(gate["eligible_symbols"], ["ALPHAUSDT"])
            self.assertFalse((root/"reports"/"five_minute.json").exists())

    def test_midnight_new_daily_not_ready_skips_not_old_day_scan(self):
        day_rollover=int(dt.datetime(2026,10,14,0,6,tzinfo=UTC).timestamp()*1000)
        snap=snapshot(now=day_rollover)
        with tempfile.TemporaryDirectory() as directory:
            root=pathlib.Path(directory)
            (root/"daily.json").write_text(json.dumps(snap),encoding="utf8")
            argv=["okx_five_minute_observer.py","--gate-only",
                  "--snapshot",str(root/"daily.json"),"--out-dir",str(root/"out")]
            with mock.patch.object(sys,"argv",argv), mock.patch.object(
                    five.time,"time",return_value=day_rollover/1000):
                with self.assertRaises(SystemExit) as exit_:
                    five.main()
            self.assertEqual(exit_.exception.code,0)
            result=json.loads((root/"out"/"five_minute.json").read_text(encoding="utf8"))
            self.assertEqual(result["status"],"SKIPPED_DATA_NOT_READY")
            self.assertEqual(result["skip_reason"],"DAILY_SNAPSHOT_NOT_LATEST_CLOSED_UTC_DAY")
            self.assertEqual(result["exchange_api_requests_during_5m_scan"],0)
            self.assertFalse((root/"out"/"gate.json").exists())

    def test_gate_only_blocked_writes_explicit_skip_not_scan(self):
        snap = snapshot()
        snap["native_data"]["market_season_original_md"]["new_long_permission"] = False
        snap["native_data"]["five_minute_preconditions"]["market_season_permission"] = False
        snap["native_data"]["five_minute_preconditions"]["eligible_symbols"] = []
        snap["native_data"]["five_minute_preconditions"]["eligible_symbol_count"] = 0
        with tempfile.TemporaryDirectory() as directory:
            root=pathlib.Path(directory)
            (root/"daily.json").write_text(json.dumps(snap),encoding="utf8")
            argv=["okx_five_minute_observer.py","--gate-only",
                  "--snapshot",str(root/"daily.json"),
                  "--out-dir",str(root/"reports")]
            with mock.patch.object(sys,"argv",argv), mock.patch.object(
                    five.time,"time",return_value=NOW/1000):
                with self.assertRaises(SystemExit) as raised:
                    five.main()
            self.assertEqual(raised.exception.code,0)
            report=json.loads((root/"reports"/"five_minute.json").read_text(encoding="utf8"))
            self.assertEqual(report["status"],"SKIPPED_PRECONDITIONS")
            self.assertEqual(report["exchange_api_requests_during_5m_scan"],0)
            self.assertFalse((root/"reports"/"gate.json").exists())

    def test_only_latest_day_triple_pass_member_calls_5m_api(self):
        snap = snapshot()
        native = snap["native_data"]
        other = {"symbol":"BETAUSDT","admission_day":"2026-10-01",
                 "rank_at_admission":2,
                 "latest_three_hard_gates_day_utc":native["date_utc"],
                 "latest_three_hard_gates":{
                     "hard1":"PASS","hard2":"FAIL","hard3":"PASS","all_three":False}}
        native["active_spot_watchlist_30d"]["latest_watchlist"].append(other)
        native["five_minute_preconditions"]["independent_three_hard_gates_on_latest_closed_day"] = []
        client = FakeOKX()
        r = five.scan(client,snap,now_ms=NOW)
        self.assertEqual(r["watchlist_size"],2)
        self.assertEqual(r["five_minute_qualified_symbol_count"],1)
        self.assertEqual([x["symbol"] for x in r["candidates"]],["ALPHAUSDT"])
        self.assertEqual(len(client.calls),2)
        self.assertTrue(all(x[1]["instId"]=="ALPHA-USDT-SWAP" for x in client.calls))

    def test_stale_daily_utc_closed_day_rejects_entire_5m_scan(self):
        # Report was recently generated but its source daily bars belong
        # to the previous-previous UTC day after midnight rollover.
        next_utc_midnight = int(dt.datetime(2026,10,14,0,10,tzinfo=UTC).timestamp()*1000)
        snap=snapshot(now=next_utc_midnight)
        with self.assertRaisesRegex(five.FiveMinuteError,"NOT_LATEST_CLOSED_UTC_DAY"):
            five.scan(FakeOKX(now=next_utc_midnight),snap,now_ms=next_utc_midnight)

    def test_P3_only_after_complete_successor_and_P1_candidate(self):
        snap=inject_daily_research_candidate(snapshot())
        client=FakeP3RiskOKX()
        r=five.scan(client,snap,now_ms=NOW)
        self.assertEqual(r["status"],"OKX_5M_RESEARCH_ONLY")
        self.assertEqual(r["p3_retrospective_risk_geometry_pass_observations"],
                         ["ALPHAUSDT"])
        self.assertEqual(r["candidates"][0]["p3_closed_bar_risk_audit"]["status"],
                         "HISTORICAL_RISK_GEOMETRY_PASS_NOT_EXECUTABLE")
        self.assertEqual(len(client.calls),3)
        self.assertEqual(client.calls[-1][1]["bar"],"1Dutc")
        self.assertEqual(r["trade_signal_count"],0)
        self.assertFalse(r["eligible_for_order"])
        self.assertFalse(r["next_bar_execution_open_verified"])

    def test_P3_never_requests_swap_daily_without_P1_buy_point(self):
        client=FakeP3RiskOKX()
        r=five.scan(client,snapshot(),now_ms=NOW)
        self.assertEqual(r["p3_retrospective_risk_geometry_pass_observations"],[])
        self.assertEqual(len(client.calls),2)
        self.assertEqual(r["trade_signal_count"],0)

    def test_p1_and_closed_5m_confluence_remains_research_only(self):
        snap=inject_daily_research_candidate(snapshot())
        r=five.scan(FakeOKX(),snap,now_ms=NOW)
        self.assertEqual(r["combined_daily_5m_research_observations"],["ALPHAUSDT"])
        self.assertTrue(r["candidates"][0]["combined_daily_5m_research_observation"])
        self.assertEqual(r["candidates"][0]["daily_buy_point"]["research_candidate_types"],
                         ["BUY1_LAUNCH_RETEST"])
        self.assertFalse(r["daily_three_setups_certified"])
        self.assertEqual(r["trade_signal_count"],0)
        self.assertFalse(r["eligible_for_order"])

    def test_missing_P1_still_collects_but_never_combines_research_state(self):
        r=five.scan(FakeOKX(),snapshot(),now_ms=NOW)
        self.assertEqual(r["five_minute_turn_observations"],["ALPHAUSDT"])
        self.assertEqual(r["combined_daily_5m_research_observations"],[])
        self.assertEqual(r["candidates"][0]["daily_buy_point"]["status"],
                         "P1_BUY_POINT_NOT_AVAILABLE")

    def test_stale_or_forged_P1_cannot_create_joint_observation(self):
        snap=inject_daily_research_candidate(snapshot())
        snap["native_data"]["three_buy_points_research"]["ALPHAUSDT"]["day_utc"]="2026-10-11"
        bad=five.scan(FakeOKX(),snap,now_ms=NOW)
        self.assertEqual(bad["status"],"FAIL_CLOSED_PARTIAL_5M_DATA")
        self.assertEqual(bad["combined_daily_5m_research_observations"],[])
        snap=inject_daily_research_candidate(snapshot())
        snap["native_data"]["three_buy_points_research"]["ALPHAUSDT"]["states"][0]["eligible_for_trade"]=True
        bad=five.scan(FakeOKX(),snap,now_ms=NOW)
        self.assertEqual(bad["status"],"FAIL_CLOSED_PARTIAL_5M_DATA")
        self.assertEqual(bad["combined_daily_5m_research_observations"],[])

    def test_late_5m_confluence_is_never_fresh(self):
        snap=inject_daily_research_candidate(snapshot())
        delayed = LAST+okx.FIVE_MS+five.MAX_BAR_SIGNAL_LAG_MS+1
        r=five.scan(FakeOKX(now=delayed),snap,now_ms=delayed)
        self.assertFalse(r["on_time_for_new_signal"])
        self.assertEqual(r["combined_daily_5m_research_observations"],[])

    def test_strict_turn_7_bars_last_confirmed(self):
        client = FakeOKX()
        trade, mark = five.decode_aligned_pair(client, "ALPHA-USDT-SWAP", NOW)
        signal = five.confirmed_turn(trade)
        self.assertEqual(signal["turn_low"], 8)
        self.assertEqual(signal["confirmation_trade_close"], 11.5)
        self.assertTrue(signal["requires_next_bar_open_for_execution_model"])
        self.assertEqual(len(mark), 7)
        self.assertEqual(trade[-1]["t"], LAST)

    def test_confirmation_is_not_trade_permission(self):
        client = FakeOKX()
        result = five.scan(client, snapshot(), now_ms=NOW)
        self.assertEqual(result["status"], "OKX_5M_RESEARCH_ONLY")
        self.assertEqual(result["five_minute_turn_observations"], ["ALPHAUSDT"])
        self.assertEqual(result["latest_closed_bar_ms"], LAST)
        self.assertTrue(result["on_time_for_new_signal"])
        self.assertFalse(result["eligible_for_order"])
        self.assertEqual(result["trade_signal_count"], 0)
        self.assertEqual(result["shadow_trade_count"], 0)
        self.assertFalse(result["binance_paper_ledger_touched"])
        self.assertEqual(len(client.calls), 2)
        self.assertIn("NO TRADE", five.render(result))

    def test_outdated_snapshot_fails_closed(self):
        snap = snapshot(now=NOW - 40 * 3600000)
        with self.assertRaisesRegex(five.FiveMinuteError, "STALE"):
            five.scan(FakeOKX(), snap, now_ms=NOW)

    def test_market_no_permission_skips_all_exchange_apis(self):
        snap = snapshot()
        snap["native_data"]["market_season_original_md"]["new_long_permission"] = False
        snap["native_data"]["five_minute_preconditions"]["market_season_permission"] = False
        snap["native_data"]["five_minute_preconditions"]["eligible_symbols"] = []
        snap["native_data"]["five_minute_preconditions"]["eligible_symbol_count"] = 0
        client = FakeOKX()
        res = five.scan(client, snap, now_ms=NOW)
        self.assertEqual(res["status"], "SKIPPED_PRECONDITIONS")
        self.assertFalse(res["market_spring_summer_research_permission"])
        self.assertFalse(res["five_minute_scan_started"])
        self.assertEqual(client.calls, [])
        self.assertEqual(res["trade_signal_count"], 0)

    def test_any_independent_hard_gate_failed_skips_all_5m_apis(self):
        for failing in ("hard1","hard2","hard3"):
            with self.subTest(gate=failing):
                snap = snapshot()
                gates = snap["native_data"]["active_spot_watchlist_30d"]["latest_watchlist"][0]["latest_three_hard_gates"]
                gates[failing] = "FAIL"
                gates["all_three"] = False
                snap["native_data"]["five_minute_preconditions"]["eligible_symbols"] = []
                snap["native_data"]["five_minute_preconditions"]["eligible_symbol_count"] = 0
                client = FakeOKX()
                res = five.scan(client, snap, now_ms=NOW)
                self.assertEqual(res["status"],"SKIPPED_PRECONDITIONS")
                self.assertEqual(res["skip_reason"],"NO_WATCHLIST_SYMBOL_PASSED_ALL_THREE")
                self.assertEqual(client.calls, [])

    def test_missing_latest_day_gate_never_inherits_old_admission(self):
        snap = snapshot()
        del snap["native_data"]["active_spot_watchlist_30d"]["latest_watchlist"][0]["latest_three_hard_gates_day_utc"]
        with self.assertRaisesRegex(five.FiveMinuteError,"CURRENT_DAY_THREE_HARD_GATE_MISSING"):
            five.scan(FakeOKX(), snap, now_ms=NOW)

    def test_mismatched_preflight_eligible_list_fails_closed(self):
        snap = snapshot()
        snap["native_data"]["five_minute_preconditions"]["eligible_symbols"] = []
        with self.assertRaisesRegex(five.FiveMinuteError,"ELIGIBLE_LIST_MISMATCH"):
            five.load_snapshot(snap,NOW)

    def test_duplicate_watchlist_symbol_fails_closed(self):
        snap=snapshot()
        dup=snap["native_data"]["active_spot_watchlist_30d"]["latest_watchlist"]
        dup.append(dict(dup[0]))
        with self.assertRaisesRegex(five.FiveMinuteError,"DUPLICATE"):
            five.load_snapshot(snap,NOW)

    def test_mark_missing_for_candidate_fails_closed(self):
        res = five.scan(FakeOKX(missing_mark=True), snapshot(), now_ms=NOW)
        self.assertEqual(res["status"], "FAIL_CLOSED_PARTIAL_5M_DATA")
        self.assertEqual(len(res["failures"]), 1)
        self.assertFalse(res["eligible_for_order"])
        self.assertEqual(res["five_minute_turn_observations"], [])

    def test_no_active_swap_never_substitutes_spot(self):
        res = five.scan(FakeOKX(no_swap=True), snapshot(), now_ms=NOW)
        self.assertEqual(res["candidates"][0]["status"], "NO_ACTIVE_USDT_SWAP")
        self.assertEqual(res["trade_signal_count"], 0)

    def test_repeat_and_missed_interval_recorded(self):
        a = five.scan(FakeOKX(), snapshot(), now_ms=NOW,
                      previous={"latest_closed_bar_ms": LAST})
        self.assertTrue(a["repeated_bar"])
        self.assertFalse(a["on_time_for_new_signal"])
        b = five.scan(FakeOKX(), snapshot(), now_ms=NOW,
                      previous={"latest_closed_bar_ms": LAST - 3 * okx.FIVE_MS})
        self.assertEqual(b["missed_5m_intervals_since_previous"], 2)

    def test_clock_late_is_not_fresh_signal(self):
        delayed = LAST + okx.FIVE_MS + five.MAX_BAR_SIGNAL_LAG_MS + 1
        # Client data has close at LAST; the delayed time remains same 5m interval.
        res = five.scan(FakeOKX(now=delayed), snapshot(), now_ms=delayed)
        self.assertFalse(res["on_time_for_new_signal"])

if __name__ == "__main__":
    unittest.main()
