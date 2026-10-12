"""Freeze rules and prospective start: historical studies can never become OOS."""
import copy
import csv
import datetime as dt
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import prospective_oos as oos
import daily_report

ROOT=pathlib.Path(__file__).resolve().parent

def make_bars(n=290):
    bars=[]
    for i in range(n):
        day=(dt.date(2026,2,1)+dt.timedelta(days=i)).isoformat()
        bars.append({"date":day,"open":100.0,"high":101.0,"low":99.0,
                     "close":100.0,"volume":1000})
    if n>272:
        # A signal after 2026-10-14. This special bar must not influence
        # any signal generated before the bar's own close.
        bars[265].update({"open":101.0,"high":125.0,"low":100.0,"close":120.0,"volume":2000})
        bars[266].update({"open":110.0,"high":115.0,"low":99.0,"close":105.0,"volume":1000})
    return bars

class ProspectiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol=json.loads((ROOT/"prospective_oos_protocol_v1.json").read_text(encoding="utf-8"))
        cls.registry=json.loads((ROOT/"strategy_registry.json").read_text(encoding="utf-8"))
        cls.config=json.loads((ROOT/"supplemental_assumptions_v1.json").read_text(encoding="utf-8"))
    def test_original_rules_provenance_is_immutable(self):
        checks=oos.verify_lock(ROOT,self.protocol)
        self.assertEqual(len(checks),4)
    def test_registration_date_future_only(self):
        self.assertEqual(self.protocol["first_eligible_signal_session"],"2026-10-14")
        self.assertFalse(self.protocol["allow_retrospective_oos"])
        self.assertFalse(self.protocol["backfill_pre_registration"])
        self.assertFalse(self.protocol["original_pit_universe_available"])
    def test_bad_protocol_cannot_authorize_trading(self):
        protocol=copy.deepcopy(self.protocol)
        protocol["approval_rule"]="AUTO_APPROVE"
        with self.assertRaisesRegex(ValueError,"approval rule"):
            oos.verify_lock(ROOT,protocol)
    def test_modified_rules_fail_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)
            for item in self.protocol["source_documents"]:
                dest=p/item["path"]
                dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(ROOT/item["path"],dest)
            (p/"supplemental_assumptions_v1.json").write_text("{}")
            with self.assertRaisesRegex(ValueError,"modified locked model"):
                oos.verify_lock(p,self.protocol)
    def test_no_prefreeze_relabel_as_oos(self):
        sample=make_bars(225)
        rows={s:sample for s in self.protocol["locked_symbols"]}
        events,stats=oos.prospective_events(rows,self.registry,self.config,self.protocol)
        self.assertEqual(events,[])
        self.assertEqual(stats["newly_recordable_signals"],0)
    def test_event_outcome_matures_only_with_future_prices(self):
        sample=make_bars(290)
        protocol=copy.deepcopy(self.protocol)
        protocol["locked_symbols"]=["SPY"]
        first,_=oos.prospective_events({"SPY":sample[:266]},self.registry,self.config,protocol)
        t=[x for x in first if x["strategy_id"]=="03_turtle" and x["signal_index"]==265]
        self.assertEqual(len(t),1)
        self.assertEqual(t[0]["status"],"PENDING_HORIZON_MATURITY")
        self.assertEqual(t[0]["matured"],{})
        later,_=oos.prospective_events({"SPY":sample},self.registry,self.config,protocol)
        x=next(x for x in later if x["strategy_id"]=="03_turtle" and x["signal_index"]==265)
        self.assertEqual(x["status"],"ALL_HORIZONS_MATURED")
        self.assertEqual(x["hypothetical_entry_open"],110)
        self.assertIn("20",x["matured"])
        self.assertEqual(x["event_id"],t[0]["event_id"])
        self.assertFalse(x["actual_trade"])
    def test_edited_first_eligible_day_rejected(self):
        protocol=copy.deepcopy(self.protocol)
        protocol["first_eligible_signal_session"]="2025-01-01"
        with self.assertRaisesRegex(ValueError,"start date mutated"):
            oos.verify_lock(ROOT,protocol)
    def test_edited_registration_input_sha_rejected(self):
        protocol=copy.deepcopy(self.protocol)
        protocol["source_documents"][2]["git_blob_sha"]="0"*40
        with self.assertRaisesRegex(ValueError,"rule blob list changed"):
            oos.verify_lock(ROOT,protocol)
    def test_weakened_forward_threshold_rejected(self):
        protocol=copy.deepcopy(self.protocol)
        protocol["minimum_prospective_sessions"]=20
        with self.assertRaisesRegex(ValueError,"weakened sample threshold"):
            oos.verify_lock(ROOT,protocol)
    def test_universe_cohort_mutation_rejected(self):
        protocol=copy.deepcopy(self.protocol)
        protocol["locked_symbols"].append("TSLA")
        with self.assertRaisesRegex(ValueError,"cohort changed"):
            oos.verify_lock(ROOT,protocol)
    def test_pre_registration_produces_waiting_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            (root/"output").mkdir()
            (root/"source").mkdir()
            for item in self.protocol["source_documents"]:
                dest=root/item["path"]
                dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(ROOT/item["path"],dest)
            shutil.copyfile(ROOT/"prospective_oos_protocol_v1.json",
                            root/"prospective_oos_protocol_v1.json")
            sample=make_bars(225)
            for symbol in self.protocol["locked_symbols"]:
                with (root/"output"/(symbol+".csv")).open("w",newline="") as fh:
                    writer=csv.DictWriter(fh,fieldnames=["date","open","high","low","close","volume"])
                    writer.writeheader()
                    writer.writerows(sample)
            (root/"output"/"alpaca_audit.json").write_text(json.dumps({
                "status":"PASS","feed":"sip","provider":"alpaca",
                "symbols":[{"symbol":symbol,"bars":len(sample),
                    "date":sample[-1]["date"],"close":100}
                    for symbol in self.protocol["locked_symbols"]]}))
            result=oos.run(root)
            self.assertEqual(result["status"],"AWAITING_FIRST_FUTURE_SESSION")
            self.assertFalse(result["independent_oos_estimate_available"])
            self.assertEqual(result["future_event_count"],0)
            self.assertFalse(result["orders_enabled"])
            self.assertTrue((root/"output"/"prospective_daily_journal.json").is_file())

if __name__=="__main__":
    unittest.main()
