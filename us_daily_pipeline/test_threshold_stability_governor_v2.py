"""Stability governance safety, no alpha fabrication, source PIT and cost guards."""
import copy
import pathlib
import sys
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import threshold_stability_governor_v2 as gov

IDS=("01_sepa","02_price_action","03_turtle","04_ema",
     "05_wyckoff","06_macd_divergence","07_bollinger_squeeze",
     "08_fibonacci","09_macd_rsi","10_mean_reversion")
def sample(n=140,mean=-.012,median=-.008,win=.3,tail=-.08,weeks=3,positive=0):
    return {"n":n,"mean":mean if n else None,
            "median":median if n else None,
            "win":win if n else None,
            "tail10":tail if n else None,
            "stress_mean_30bps_each_side":round(mean-.003,8) if n else None,
            "n_weeks":weeks if n else 0,
            "weeks_positive":positive if n else 0,"weekly_means":{}}

def report():
    s={}
    for sid in IDS:
        s[sid]={"strategy_name":sid,"recommended":{
                   "price_min":5.0,"adv20_min":10000000,"id":"P5_ADV10M"},
                "training_baseline":sample(),"validation_baseline":sample(),
                "holdout_baseline":sample(),"chosen_training":sample(),
                "chosen_validation":sample(),"chosen_holdout":sample(),
                "explored_hypotheses":9,
                "selection_status":"NO_STABLE_VALIDATION_IMPROVEMENT_USE_FROZEN_BASELINE"}
    return {"status":"PASS_PURGED_CHRONOLOGICAL_PRICE_ADV_RESEARCH",
            "input_shards":64,"market_session":"2026-10-12",
            "signal_sessions":60,"weeks":12,"hypotheses_per_strategy":9,
            "source_partition_sha256":{f"events_{i:02d}.json.gz":str(i) for i in range(16)},
            "training_weeks":list(range(5)),"purge_weeks":[5,8],
            "validation_weeks":[6,7],"holdout_weeks":[9,10,11],
            "historical_market_cap_pit_available":False,
            "cap_threshold_1b_or_2b_backtest":False,
            "selected_thresholds_not_activated":True,"independent_forward_oos":False,
            "orders_enabled":False,"alpha_verified":False,
            "version":"price_turnover_overlay_purged_wf_v1.0","strategies":s}

class StabilityGovernorTests(unittest.TestCase):
    def test_all_frozen_defaults_and_status(self):
        x=gov.judge(report())
        self.assertEqual(x["candidate_strategies"],10)
        self.assertEqual(x["production_parameter_promotions"],0)
        self.assertEqual(x["shadow_challengers"],0)
        self.assertEqual(x["historically_supported_challengers"],0)
        self.assertEqual(x["active_default_size_liquidity_policy"]["min_price_usd"],5.)
        self.assertEqual(x["active_default_size_liquidity_policy"]["min_adv20_usd"],10_000_000)
        self.assertFalse(x["orders_enabled"])
        self.assertFalse(x["alpha_verified"])

    def test_train_winner_negative_holdout_is_not_champion(self):
        p=report()
        s=p["strategies"]["02_price_action"]
        s["recommended"]={"price_min":5.,"adv20_min":50_000_000,"id":"P5_ADV50M"}
        s["chosen_training"]=sample(110,mean=.04,median=.01,win=.65,tail=-.04,weeks=5,positive=4)
        s["chosen_validation"]=sample(70,mean=.01,median=.002,win=.51,tail=-.05,weeks=2,positive=1)
        s["chosen_holdout"]=sample(110,mean=-.016,median=-.01,win=.30,tail=-.09,weeks=3,positive=0)
        x=gov.judge(p)
        y=x["strategies"]["02_price_action"]
        self.assertEqual(y["shadow_challenger"]["adv20_min"],50_000_000)
        self.assertFalse(y["forward_promotable"])
        self.assertFalse(y["retrospective_safety_pass"])
        self.assertIn("positive_holdout",y["failed_checks"])
        self.assertEqual(y["current_threshold"]["min_adv20_usd"],10_000_000)
        self.assertEqual(x["production_parameter_promotions"],0)

    def test_even_perfect_historical_retrospective_must_remain_shadow(self):
        p=report()
        s=p["strategies"]["01_sepa"]
        s["recommended"]={"price_min":10.,"adv20_min":20_000_000,"id":"P10_ADV20M"}
        s["chosen_training"]=sample(130,mean=.02,median=.01,win=.60,tail=-.03,weeks=5,positive=4)
        s["chosen_validation"]=sample(130,mean=.01,median=.006,win=.59,tail=-.03,weeks=2,positive=2)
        s["chosen_holdout"]=sample(130,mean=.015,median=.006,win=.55,tail=-.04,weeks=3,positive=3)
        x=gov.judge(p)
        self.assertEqual(x["historically_supported_challengers"],1)
        self.assertEqual(x["production_parameter_promotions"],0)
        self.assertFalse(x["strategies"]["01_sepa"]["forward_promotable"])
        self.assertTrue(x["selected_thresholds_not_activated"] if "selected_thresholds_not_activated" in x else x["daily_observation_policy_unmodified"])

    def test_source_claims_are_checked_against_replay(self):
        for key,value in (("historical_market_cap_pit_available",True),
                          ("orders_enabled",True),
                          ("independent_forward_oos",True),
                          ("training_weeks",[0,1,2,3,4,5]),
                          ("holdout_weeks",[8,9,10,11])):
            with self.subTest(key=key):
                p=report()
                p[key]=value
                with self.assertRaisesRegex(ValueError,"GOVERNOR_GATE"):
                    gov.judge(p)

    def test_cost_assumption_tamper_rejected(self):
        p=report()
        p["strategies"]["03_turtle"]["chosen_holdout"]["stress_mean_30bps_each_side"]=.5
        with self.assertRaisesRegex(ValueError,"incorrect cost stress"):
            gov.judge(p)

    def test_sparse_period_cannot_pretend_profitable(self):
        p=report()
        s=p["strategies"]["06_macd_divergence"]
        s["training_baseline"]=sample(0)
        s["chosen_training"]=sample(0)
        x=gov.judge(p)
        self.assertIn("LOW_SAMPLE",x["strategies"]["06_macd_divergence"]["stability_label"])
        s["chosen_training"]["mean"]=0.03
        with self.assertRaisesRegex(ValueError,"unsourced non-null"):
            gov.judge(p)

if __name__=="__main__":
    unittest.main()
