"""Five-session recent event research: deterministic maturity and no-trade tests."""
import datetime as dt
import pathlib
import sys
import unittest

import exchange_calendars as xc

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import recent_week_event_study as week
import daily_report

ROOT=pathlib.Path(__file__).resolve().parent
REGISTRY=daily_report.read_json(ROOT/"strategy_registry.json")
CONFIG={"metadata":{"cost_bps_each_side":15}}
DAY="2026-10-12"


def fixture_rows():
    days=xc.get_calendar("XNYS").sessions_in_range(
        "2025-01-01",DAY).strftime("%Y-%m-%d").tolist()[-245:]
    return [[x,100.0,101.0,99.0,100.0,10000.0] for x in days]


def fixture_state(rows):
    return {0:{"selection":[{"asset_id":"asset-1","symbol":"MOCK"}],
               "data":{"MOCK":rows}}}


def evaluator_at(dates):
    ids=[s["id"] for s in REGISTRY["strategies"]]
    def evaluate(registry,bars,config):
        day=bars[-1]["date"]
        return [{"strategy_id":sid,"research_candidate":sid==ids[0] and day in dates,
                 "direction":"LONG" if sid==ids[0] and day in dates else None,
                 "confirmed_trade_signal":False,"orders_enabled":False} for sid in ids]
    return evaluate


class RecentWeekResearchTests(unittest.TestCase):
    def test_five_matured_sessions_not_next_unobserved_week(self):
        pairs=week.study_dates(DAY)
        self.assertEqual(len(pairs),5)
        self.assertEqual(pairs[-1][1],DAY)
        self.assertEqual(len(pairs[0][2]),5)
        self.assertTrue(pairs[-1][0]<DAY)
        self.assertTrue(all(p[0]<p[2][0]<=p[1] for p in pairs))

    def test_next_open_entry_and_fifth_close_with_costs(self):
        rows=fixture_rows()
        signal,exit_day,required=week.study_dates(DAY)[-1]
        by_day={x[0]:x for x in rows}
        by_day[required[0]][1]=110.0
        by_day[required[0]][2]=111.0
        by_day[required[0]][3]=99.0
        by_day[required[0]][4]=100.0
        by_day[exit_day][2]=116.0
        by_day[exit_day][4]=115.0
        res,events=week.evaluate_recent(fixture_state(rows),REGISTRY,CONFIG,DAY,
                                         evaluator=evaluator_at({signal}))
        self.assertEqual(len(events),1)
        event=events[0]
        self.assertEqual(event["entry_date"],required[0])
        self.assertEqual(event["entry_open"],110.0)
        self.assertEqual(event["exit_date"],exit_day)
        self.assertEqual(event["net_return"],round(115/110-1-0.003,8))
        self.assertEqual(res["per_strategy"][REGISTRY["strategies"][0]["id"]]["sample_count"],1)
        self.assertFalse(res["portfolio_backtest"])
        self.assertFalse(res["independent_forward_oos"])
        self.assertFalse(res["orders_enabled"])

    def test_signal_uses_only_history_at_signal_close(self):
        observed=[]
        rows=fixture_rows()
        signal=week.study_dates(DAY)[0][0]
        def strict(registry,bars,config):
            observed.append(bars[-1]["date"])
            self.assertIn(bars[-1]["date"],{p[0] for p in week.study_dates(DAY)})
            self.assertEqual(len(bars),sum(r[0]<=bars[-1]["date"] for r in rows))
            return evaluator_at({signal})(registry,bars,config)
        _,events=week.evaluate_recent(fixture_state(rows),REGISTRY,CONFIG,DAY,
                                       evaluator=strict)
        self.assertEqual(len(observed),5)
        self.assertEqual(len(events),1)

    def test_overlapping_same_symbol_strategy_is_not_five_independent_trades(self):
        rows=fixture_rows()
        dates={p[0] for p in week.study_dates(DAY)}
        res,events=week.evaluate_recent(fixture_state(rows),REGISTRY,CONFIG,DAY,
                                         evaluator=evaluator_at(dates))
        self.assertEqual(len(events),5)
        self.assertEqual(res["raw_events"],5)
        self.assertEqual(res["nonoverlap_events"],1)
        first=REGISTRY["strategies"][0]["id"]
        self.assertEqual(res["per_strategy"][first]["raw_overlapping_events"],5)
        self.assertEqual(res["per_strategy"][first]["sample_count"],1)

    def test_missing_next_session_bar_is_excluded_not_extended(self):
        rows=fixture_rows()
        signal,exit_day,required=week.study_dates(DAY)[-1]
        rows=[x for x in rows if x[0]!=required[2]]
        res,events=week.evaluate_recent(fixture_state(rows),REGISTRY,CONFIG,DAY,
                                         evaluator=evaluator_at({signal}))
        self.assertEqual(events,[])
        self.assertGreater(res["excluded_symbol_days"]["missing_mature_outcome"],0)

    def test_no_observations_have_null_not_fabricated_percent(self):
        rows=fixture_rows()
        res,events=week.evaluate_recent(fixture_state(rows),REGISTRY,CONFIG,DAY,
                                         evaluator=evaluator_at(set()))
        self.assertEqual(events,[])
        self.assertEqual(len(res["per_strategy"]),10)
        self.assertTrue(all(x["mean_net_return"] is None and x["sample_count"]==0
                            for x in res["per_strategy"].values()))
        self.assertIn("| — |",week.render(res))

    def test_trade_enabled_rejected(self):
        rows=fixture_rows()
        def unsafe(registry,bars,config):
            decisions=evaluator_at(set())(registry,bars,config)
            decisions[0]["orders_enabled"]=True
            return decisions
        with self.assertRaisesRegex(ValueError,"trade-enabled"):
            week.evaluate_recent(fixture_state(rows),REGISTRY,CONFIG,DAY,
                                 evaluator=unsafe)


if __name__=="__main__":
    unittest.main()
