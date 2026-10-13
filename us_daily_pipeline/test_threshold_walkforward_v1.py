"""Safety gates of research-only purged chronological threshold study."""
import datetime as dt
import pathlib
import sys
import unittest
import exchange_calendars as xc

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import threshold_walkforward_v1 as wf
import daily_report

ROOT=pathlib.Path(__file__).resolve().parent
REG=daily_report.read_json(ROOT/"strategy_registry.json")
CFG={"metadata":{"cost_bps_each_side":15}}
DAY="2026-10-12"

class ThresholdWFTests(unittest.TestCase):
    def test_12_cohorts_purged_no_forward_outcome_for_signal(self):
        pairs=wf.date_pairs(DAY)
        self.assertEqual(len(pairs),60)
        self.assertEqual(set(p["week"] for p in pairs),set(range(12)))
        self.assertEqual(pairs[-1]["exit"],DAY)
        self.assertTrue(all(p["signal"]<p["required"][0]<=p["exit"] for p in pairs))
        self.assertFalse(set(wf.TRAINING_WEEKS)&set(wf.VALIDATION_WEEKS))
        self.assertFalse(set(wf.PURGE_WEEKS)&set(wf.HOLDOUT_WEEKS))
        self.assertTrue(max(wf.TRAINING_WEEKS)+1<min(wf.VALIDATION_WEEKS))
        self.assertTrue(max(wf.VALIDATION_WEEKS)+1<min(wf.HOLDOUT_WEEKS))

    def test_signal_bar_features_only_and_next_open_cost(self):
        days=xc.get_calendar("XNYS").sessions_in_range("2025-01-01",DAY).strftime("%Y-%m-%d").tolist()
        rows=[[d,100.0,101.0,99.0,100.0,300000.0] for d in days]
        pair=wf.date_pairs(DAY)[-1]
        selected={p["signal"] for p in wf.date_pairs(DAY)}
        bydate={d:i for i,d in enumerate(days)}
        # only mutate outcome after signal: future close may affect net but
        # cannot appear in bars fed to the evaluator.
        rows[bydate[pair["required"][0]]][1]=110.0
        rows[bydate[pair["required"][0]]][2]=111.0
        rows[bydate[pair["exit"]]][2]=116.0
        rows[bydate[pair["exit"]]][4]=115.0
        state={0:{"selection":[{"asset_id":"a1","symbol":"MOCK"}],
                  "data":{"MOCK":rows}}}
        seen=[]
        def mock(reg,bars,config):
            signal=bars[-1]["date"]
            seen.append(signal)
            self.assertIn(signal,selected)
            self.assertEqual(len(bars),bydate[signal]+1)
            return [{"strategy_id":s["id"],"direction":"LONG",
                     "research_candidate":s["id"]=="01_sepa" and signal==pair["signal"],
                     "orders_enabled":False,"confirmed_trade_signal":False}
                    for s in reg["strategies"]]
        events,stats=wf.collect_events(state,wf.date_pairs(DAY),REG,CFG,part=0,parts=1,evaluator=mock)
        self.assertEqual(len(seen),60)
        self.assertEqual(len(events),1)
        self.assertEqual(events[0]["net"],round(115/110-1-.003,9))
        self.assertEqual(stats["eligible"],1)
        self.assertEqual(events[0]["week"],11)

    def test_failed_guard_cannot_overwrite_original_event_or_use_future(self):
        raw=[
            {"asset_id":"a1","strategy_id":"01_sepa","week":1,"signal":"2026-08-01",
             "price":6,"adv20_proxy":10_000_000,"net":-.1},
            {"asset_id":"a1","strategy_id":"01_sepa","week":1,"signal":"2026-08-02",
             "price":20,"adv20_proxy":50_000_000,"net":.1},
            {"asset_id":"a2","strategy_id":"01_sepa","week":8,"signal":"2026-08-09",
             "price":20,"adv20_proxy":50_000_000,"net":.9},
        ]
        selected=wf.gate_events(raw,"01_sepa",wf.TRAINING_WEEKS,
              {"id":"x","price_min":10,"adv20_min":20_000_000})
        self.assertEqual(len(selected),1)
        self.assertEqual(selected[0]["net"],.1)

    def test_sparse_strategies_stay_baseline_and_no_alpha_claims(self):
        pairs=wf.date_pairs(DAY)
        events=[]
        for p in pairs:
            events.append({"asset_id":"x","strategy_id":"03_turtle",
              "week":p["week"],"signal":p["signal"],"entry":p["required"][0],
              "exit":p["exit"],"direction":"LONG","price":12,
              "adv20_proxy":20_000_000,"net":.01})
        r=wf.aggregate(events,REG,pairs)
        self.assertTrue(r["selected_thresholds_not_activated"])
        self.assertFalse(r["historical_market_cap_pit_available"])
        self.assertFalse(r["alpha_verified"])
        self.assertEqual(r["strategies"]["01_sepa"]["recommended"]["id"],"P5_ADV10M")
        self.assertEqual(r["strategies"]["03_turtle"]["recommended"]["id"],"P5_ADV10M")
        self.assertEqual(r["strategies"]["03_turtle"]["chosen_training"]["n"],1)

if __name__=="__main__":unittest.main()
