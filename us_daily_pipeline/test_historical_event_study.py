"""Regression: exploratory event study must remain non-executable and time-safe."""
import csv
import datetime as dt
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import daily_report
import historical_event_study as study

ROOT=pathlib.Path(__file__).resolve().parent

def sample_rows(n=240):
    result=[]
    for i in range(n):
        day=(dt.date(2025,1,1)+dt.timedelta(days=i)).isoformat()
        result.append({"date":day,"open":100.0,"high":101.0,"low":99.0,
                       "close":100.0,"volume":10000.0})
    # Signal at index 220. A breakout of both 20 and 55 is knowable on day 220
    # and a forward return must use index 221 OPEN (never 220 close).
    if n>221:
        result[220].update({"open":101.0,"high":120.0,"low":100.0,"close":115.0,"volume":30000})
        result[221].update({"open":111.0,"high":116.0,"low":108.0,"close":115.0,"volume":10000})
    return result

class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry=daily_report.read_json(ROOT/"strategy_registry.json")
        cls.config=daily_report.read_json(ROOT/"supplemental_assumptions_v1.json")
    def test_trade_follows_next_open_not_same_day_close(self):
        rows=sample_rows()
        events,excluded=study.study_symbol("AAPL",rows,self.registry,self.config)
        t=[x for x in events if x["strategy_id"]=="03_turtle" and x["signal_index"]==220]
        self.assertEqual(len(t),1)
        event=t[0]
        self.assertEqual(event["hypothetical_entry_open"],111.0)
        self.assertEqual(event["entry_date"],rows[221]["date"])
        self.assertFalse(event["actual_trade"])
        expected=round((115/111-1)-2*15/10000,8)
        self.assertEqual(event["horizons"]["1"]["net_return"],expected)
    def test_horizon_censor_no_future_exit(self):
        bars=sample_rows(224)
        events,_=study.study_symbol("AAPL",bars,self.registry,self.config)
        ts=[x for x in events if x["signal_index"]==220 and x["strategy_id"]=="03_turtle"]
        self.assertEqual(len(ts),1)
        self.assertIn("1",ts[0]["horizons"])
        self.assertNotIn("5",ts[0]["horizons"])
        self.assertNotIn("20",ts[0]["horizons"])
    def test_returns_depend_on_future_but_signals_do_not(self):
        a=sample_rows()
        b=sample_rows()
        b[221]["open"]=90.0
        b[221]["low"]=88.0
        b[221]["close"]=89.0
        ev1,_=study.study_symbol("AAPL",a,self.registry,self.config)
        ev2,_=study.study_symbol("AAPL",b,self.registry,self.config)
        x=next(x for x in ev1 if x["strategy_id"]=="03_turtle" and x["signal_index"]==220)
        y=next(y for y in ev2 if y["strategy_id"]=="03_turtle" and y["signal_index"]==220)
        self.assertEqual(x["signal_date"],y["signal_date"])
        self.assertEqual(x["status"],y["status"])
        self.assertNotEqual(x["horizons"]["1"]["net_return"],y["horizons"]["1"]["net_return"])
    def test_overlapping_events_not_counted_as_independent(self):
        item={"strategy_id":"03_turtle","symbol":"AAPL","signal_date":"2025-04-01",
              "signal_index":230,"horizons":{"5":{"net_return":0.1}}}
        items=[item,dict(item,signal_index=231,signal_date="2025-04-02"),
                     dict(item,signal_index=237,signal_date="2025-04-08")]
        summary=study._summary(items,5)
        self.assertEqual(summary["event_count"],3)
        self.assertEqual(summary["nonoverlap_event_count"],2)
    def test_incomplete_history_no_events(self):
        events,_=study.study_symbol("AAPL",sample_rows(100),self.registry,self.config)
        self.assertEqual(events,[])
    def test_study_keeps_research_account_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            (root/"source").mkdir()
            (root/"output").mkdir()
            for name in ["strategy_registry.json","supplemental_assumptions_v1.json"]:
                shutil.copy(ROOT/name,root/name)
            shutil.copy(ROOT/"source"/"top_10_trading_systems.md",
                        root/"source"/"top_10_trading_systems.md")
            rows=sample_rows()
            with (root/"output"/"AAPL.csv").open("w",newline="") as f:
                writer=csv.writer(f)
                writer.writerow(["date","open","high","low","close","volume"])
                writer.writerows([[r[k] for k in ("date","open","high","low","close","volume")] for r in rows])
            (root/"output"/"alpaca_audit.json").write_text(json.dumps({
                "status":"PASS","provider":"alpaca","feed":"sip",
                "symbols":[{"symbol":"AAPL","bars":len(rows),
                            "date":rows[-1]["date"],"close":rows[-1]["close"]}]
            }))
            result=study.run(root)
            self.assertEqual(result["status"],"PASS_RESEARCH_ONLY")
            self.assertEqual(result["actual_trade_count"],0)
            self.assertFalse(result["orders_enabled"])
            self.assertFalse(result["holdout_independent"])
            self.assertTrue((root/"output"/"historical_event_study_events.json").is_file())
            self.assertNotIn("CAGR",result["strategies"]["03_turtle"])
if __name__=="__main__":
    unittest.main()
