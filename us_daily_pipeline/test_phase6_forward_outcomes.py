"""Phase6 immutable prospective maturity and benchmark/censoring rules."""
import datetime as dt
import hashlib
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

import exchange_calendars as xc

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import phase6_forward_outcomes as m
import phase6_forward_seal as p6

SRC=pathlib.Path(__file__).resolve().parent
CAL=xc.get_calendar("XNYS")
SESSIONS=[x.date().isoformat() for x in
          CAL.sessions_in_range("2026-10-14","2026-12-03")]

def event(direction="LONG"):
    day=SESSIONS[0]
    blob="|".join((p6.LOCKED_PROTOCOL_ID,day,"asset001","03_turtle",direction))
    return {"event_id":hashlib.sha256(blob.encode()).hexdigest(),
            "signal_session":day,"next_entry_session":SESSIONS[1],
            "asset_id":"asset001","symbol":"TEST","strategy_id":"03_turtle",
            "direction":direction,"not_a_trade":True,"orders_enabled":False}

def bars(close=110,entry=100,n=23):
    return [[date,entry, max(entry,close)+2,min(entry,close)-2,close,10000]
            for date in SESSIONS[:n]]

def spybars(close=205,entry=200,n=23):
    return bars(close,entry,n)

class OutcomeTests(unittest.TestCase):
    def setUp(self):
        self.protocol={"protocol_id":p6.LOCKED_PROTOCOL_ID,
                       "horizons_trading_sessions_after_signal":[1,5,10,20],
                       "cost_bps_each_side":15,
                       "minimum_prospective_sessions":120,
                       "minimum_matured_nonoverlap_per_strategy":30}
    def test_all_horizons_exact_session_next_open_and_spy_long(self):
        e=m.evaluate([event()],{"asset001":bars()},spybars(),SESSIONS[21],self.protocol)[0]
        for h in ("1","5","10","20"):
            d=e["horizons"][h]
            self.assertEqual(d["status"],"MATURED_MATCHED_RESEARCH_ONLY")
            self.assertEqual(d["entry_session"],SESSIONS[1])
            self.assertEqual(d["exit_session"],SESSIONS[int(h)])
            self.assertAlmostEqual(d["hypothetical_net_15bp_each_side"],.097)
            self.assertAlmostEqual(d["matched_direction_spy_gross"],.025)
            self.assertAlmostEqual(d["net_minus_spy_gross"],.072)
        self.assertFalse(e["orders_enabled"])
        self.assertFalse(e["actual_trade"])
    def test_short_spy_sign_must_match_short_position(self):
        rows=bars(close=90)
        e=m.evaluate([event("SHORT")],{"asset001":rows},spybars(),
                     SESSIONS[22],self.protocol)[0]
        v=e["horizons"]["20"]
        self.assertAlmostEqual(v["hypothetical_net_15bp_each_side"],.097)
        self.assertAlmostEqual(v["matched_direction_spy_gross"],-.025)
        self.assertAlmostEqual(v["net_minus_spy_gross"],.122)
    def test_missing_next_session_open_censors_never_enters_later(self):
        old=[x for x in bars() if x[0]!=SESSIONS[1]]
        e=m.evaluate([event()],{"asset001":old},spybars(),SESSIONS[21],
                     self.protocol)[0]
        self.assertEqual(e["horizons"]["20"]["status"],
                         "CENSORED_MISSING_NEXT_ENTRY_OPEN_NO_DELAYED_ENTRY")
        self.assertNotIn("hypothetical_net_15bp_each_side",e["horizons"]["20"])
    def test_missing_horizon_close_censors_not_zero_imputed(self):
        old=[x for x in bars() if x[0]!=SESSIONS[20]]
        e=m.evaluate([event()],{"asset001":old},spybars(),SESSIONS[21],
                     self.protocol)[0]
        self.assertEqual(e["horizons"]["20"]["status"],
                         "CENSORED_MISSING_EXACT_EXIT_SESSION")
    def test_spy_missing_matching_session_never_stated_as_excess_alpha(self):
        bench=[x for x in spybars() if x[0]!=SESSIONS[20]]
        e=m.evaluate([event()],{"asset001":bars()},bench,SESSIONS[21],
                     self.protocol)[0]
        self.assertEqual(e["horizons"]["20"]["status"],
                         "CENSORED_MISSING_DATE_MATCHED_SPY")
    def test_future_horizon_outcome_stays_pending_even_if_price_supplied(self):
        e=m.evaluate([event()],{"asset001":bars()},spybars(),SESSIONS[3],
                     self.protocol)[0]
        self.assertEqual(e["horizons"]["1"]["status"],"MATURED_MATCHED_RESEARCH_ONLY")
        self.assertEqual(e["horizons"]["5"]["status"],"PENDING_NOT_MATURED")
        self.assertEqual(e["horizons"]["20"]["status"],"PENDING_NOT_MATURED")
    def test_completed_event_20_day_oos_maturity_does_not_approve_alpha(self):
        e=m.evaluate([event()],{"asset001":bars()},spybars(),SESSIONS[21],
                     self.protocol)[0]
        summary=m.summarize([e],{SESSIONS[0]},self.protocol,SESSIONS[21])
        self.assertEqual(summary["primary_horizon_status_counts"]["MATURED_MATCHED_RESEARCH_ONLY"],1)
        self.assertFalse(summary["per_strategy_descriptive_only"]["03_turtle"]["minimum_maturity_sample_gate"])
        self.assertFalse(summary["alpha_verified"])
        self.assertFalse(summary["orders_enabled"])
    def test_duplicate_spy_date_cannot_inflate_benchmark(self):
        with self.assertRaisesRegex(ValueError,"duplicate market session bar"):
            m.evaluate([event()],{"asset001":bars()},spybars()+spybars()[-1:],
                       SESSIONS[21],self.protocol)
    def test_invalid_price_cannot_be_outcome(self):
        broken=bars()
        broken[1][1]=0
        with self.assertRaisesRegex(ValueError,"invalid OHLCV"):
            m.evaluate([event()],{"asset001":broken},spybars(),SESSIONS[21],
                       self.protocol)
    def test_no_snapshot_yet_produces_explicit_zero_maturity_not_fake_oos(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            shutil.copyfile(SRC/"phase6_forward_protocol_v1.json",
                            root/"phase6_forward_protocol_v1.json")
            for f in p6.prospective_oos.FROZEN_INPUT_BLOBS:
                x=root/f
                x.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(SRC/f,x)
            result=m.run(root=root,now=dt.datetime(2026,10,13,22,tzinfo=dt.timezone.utc))
            self.assertEqual(result["status"],"WAITING_FOR_FIRST_PUBLISHED_FUTURE_EVENTS")
            self.assertEqual(result["matured_20d_events"],0)
            self.assertFalse(result["alpha_verified"])
    def test_pre_registration_mutation_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            shutil.copyfile(SRC/"phase6_forward_protocol_v1.json",
                            root/"phase6_forward_protocol_v1.json")
            p=root/"phase6_forward_protocol_v1.json"
            data=json.loads(p.read_text())
            data["first_eligible_signal_session"]="2026-10-12"
            p.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,"protocol changed after registration"):
                m.load_sealed(root)

if __name__=="__main__":
    unittest.main()
