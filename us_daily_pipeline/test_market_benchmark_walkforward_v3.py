"""Market vs parameter baseline: SPY/QQQ aligned next-open fifth-close guards."""
import datetime as dt
import pathlib
import sys
import unittest

import exchange_calendars as xc

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import market_benchmark_walkforward_v3 as mb
import threshold_walkforward_v1 as wf

DAY="2026-10-12"
PAIRS=wf.date_pairs(DAY)

def bars(symbol,missing=None):
    dates=xc.get_calendar("XNYS").sessions_in_range("2026-06-01",DAY).strftime("%Y-%m-%d").tolist()
    price=100.0 if symbol=="SPY" else 200.0
    result=[]
    for date in dates:
        if date==missing:continue
        result.append([date,price,price+2,price-2,price,300000])
    return result

def snapshot():
    return {"market_session":DAY,"provider":"alpaca","feed":"sip",
        "adjustment":"split","scope":"NYSE_COMPLETED_HISTORICAL_SESSIONS",
        "requested_symbols":["SPY","QQQ"],
        "bars":{k:bars(k) for k in ("SPY","QQQ")}}

def event(side="LONG",pair=None,sid="01_sepa",net=0.047):
    pair=pair or PAIRS[-1]
    fee=.003
    return {"asset_id":"asset-1","symbol":"STOCK","strategy_id":sid,
        "week":pair["week"],"signal":pair["signal"],"entry":pair["required"][0],
        "exit":pair["exit"],"direction":side,"price":50.0,"adv20_proxy":60000000.0,
        "gross":net+fee,"net":net}

def miniature_study():
    ids=["01_sepa","02_price_action","03_turtle","04_ema","05_wyckoff",
         "06_macd_divergence","07_bollinger_squeeze","08_fibonacci",
         "09_macd_rsi","10_mean_reversion"]
    return {"status":"PASS_PURGED_CHRONOLOGICAL_PRICE_ADV_RESEARCH",
        "market_session":DAY,
        "signal_range":[PAIRS[0]["signal"],PAIRS[-1]["signal"]],
        "maturity_range":[PAIRS[0]["exit"],PAIRS[-1]["exit"]],
        "input_shards":64,"signal_sessions":60,
        "historical_market_cap_pit_available":False,
        "independent_forward_oos":False,"selected_thresholds_not_activated":True,
        "raw_events":1,
        "source_partition_sha256":{f"events_{i:02d}.json.gz":"abc" for i in range(16)},
        "cohort_sha256":"testing-digest","version":"price_turnover_overlay_purged_wf_v1.0",
        "strategies":{sid:{"strategy_name":sid} for sid in ids}}

class IndexMarketBaselineTests(unittest.TestCase):
    def test_same_dates_and_costs_for_long_and_short(self):
        snap=snapshot()
        pair=PAIRS[-1]
        for tick in ("SPY","QQQ"):
            arr=snap["bars"][tick]
            for row in arr:
                if row[0]==pair["exit"]:row[4]=row[1]*1.1
        x=mb.annotate([event("LONG")],PAIRS,snap)[0]
        self.assertAlmostEqual(x["spy_benchmark_direction_matched_net"],.097,places=7)
        self.assertAlmostEqual(x["spy_excess_direction_matched"],.047-.097,places=7)
        self.assertAlmostEqual(x["qqq_excess_vs_passive_long"],.047-.097,places=7)
        y=mb.annotate([event("SHORT")],PAIRS,snap)[0]
        self.assertAlmostEqual(y["spy_benchmark_direction_matched_net"],-.103,places=7)
        self.assertAlmostEqual(y["spy_excess_direction_matched"],.15,places=7)
        # Short directional benchmark vs long SPY opportunity cost are distinct.
        self.assertAlmostEqual(y["spy_excess_vs_passive_long"],-.05,places=7)

    def test_no_forward_fill_for_missing_index_entry_or_exit(self):
        snap=snapshot()
        required=PAIRS[-1]["required"][0]
        snap["bars"]["SPY"]=[x for x in snap["bars"]["SPY"] if x[0]!=required]
        with self.assertRaisesRegex(ValueError,"missing exact"):
            mb.annotate([event()],PAIRS,snap)

    def test_source_is_sip_split_adjusted_not_unknown_or_future(self):
        snap=snapshot()
        snap["feed"]="iex"
        with self.assertRaisesRegex(ValueError,"audited"):
            mb.annotate([event()],PAIRS,snap)
        snap=snapshot()
        snap["bars"]["QQQ"].append(["2026-10-13",200,202,198,200,300000])
        with self.assertRaisesRegex(ValueError,"future benchmark"):
            mb.annotate([event()],PAIRS,snap)

    def test_event_provenance_and_costs_enforced(self):
        wrong=event()
        wrong["net"]=.07
        with self.assertRaisesRegex(ValueError,"costs disagree"):
            mb.annotate([wrong],PAIRS,snapshot())
        wrong=event()
        wrong["entry"]="2026-10-02"
        with self.assertRaisesRegex(ValueError,"wrong historical horizon"):
            mb.annotate([wrong],PAIRS,snapshot())

    def test_train_only_ranking_stability_rules(self):
        def sample(count,avg,tail=-.04,positive=4):
            vals={"n":count,"mean":avg,"median":.001,"tail10":tail,
                  "weeks_positive":positive,"n_weeks":5}
            return {"n":count,"indices":{ticker:{
                "matched_direction_excess":vals} for ticker in mb.MARKETS}}
        original=sample(150,.001)
        challenger=sample(130,.005)
        self.assertTrue(mb._train_gate(challenger,original))
        candidate=sample(130,.005,positive=1)
        self.assertFalse(mb._train_gate(candidate,original))
        worse_tail=sample(130,.005,tail=-.09)
        self.assertFalse(mb._train_gate(worse_tail,original))

    def test_12week_research_rejects_wrong_count_and_leaky_source(self):
        s=miniature_study()
        for key,value in [("historical_market_cap_pit_available",True),
                          ("independent_forward_oos",True),
                          ("input_shards",63)]:
            with self.subTest(key=key):
                t=dict(s,**{key:value})
                with self.assertRaisesRegex(ValueError,"unsafe"):
                    mb.decide([event()],t,snapshot())

    def test_empty_strategy_keeps_raw_baseline_no_alpha_fabrication(self):
        # One strategy can have no events; do not infer a mean.
        s=miniature_study()
        r=mb.decide([event()],s,snapshot())
        self.assertEqual(r["promoted_to_daily_filter"],0)
        self.assertEqual(r["sample_events"],1)
        self.assertTrue(r["param_comparison_is_distinct_from_market_baseline"])
        self.assertIsNone(r["strategies"]["03_turtle"]["holdout"]["indices"]["SPY"]["matched_direction_excess"]["mean"])
        self.assertFalse(r["strategies"]["03_turtle"]["holdout_safety_pass"])

if __name__=="__main__":
    unittest.main()
