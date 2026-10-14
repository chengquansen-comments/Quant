#!/usr/bin/env python3
"""Strict, offline P4 dispatch-coverage and gated-observer audit tests."""
import datetime as dt
import unittest

import okx_p4_operational_audit_v1 as p4

UTC=dt.timezone.utc
DAY="2026-10-14"
START=dt.datetime(2026,10,14,0,1,tzinfo=UTC)
CLOSE=int(dt.datetime(2026,10,14,4,5,tzinfo=UTC).timestamp()*1000)

def runs(count=288):
    return [
        {"id":10+i,"event":"schedule",
         "created_at":(START+dt.timedelta(minutes=5*i)).isoformat(),
         "status":"completed","conclusion":"success"} for i in range(count)]

def row(ms=CLOSE, turns=None, overlap=None, p3=None, state="OKX_5M_RESEARCH_ONLY",
        fresh=True):
    return {
        "observed_at_utc":dt.datetime.fromtimestamp(
            (ms+360000)/1000,UTC).isoformat(),
        "latest_closed_bar_ms":ms,
        "status":state,
        "qualified_symbols":1,
        "watchlist_size":8,
        "turns":turns or [],
        "daily_5m_research_overlap":overlap or [],
        "p3_risk_geometry_pass":p3 or [],
        "p3_audits":[{"symbol":s,
                      "status":"HISTORICAL_RISK_GEOMETRY_PASS_NOT_EXECUTABLE",
                      "eligible_for_trade":False} for s in (p3 or [])],
        "on_time":fresh,
        "trade_signal_count":0}

class P4AuditTests(unittest.TestCase):
    def test_partial_first_day_expected_since_actual_activation_only(self):
        earlier=p4.audit("2026-10-13",[],[])
        self.assertEqual(earlier["expected_cron_dispatches"],125)
        self.assertEqual(earlier["expected_first_cron_utc"],
                         "2026-10-13T13:36:00+00:00")
        self.assertEqual(earlier["dispatch_count_shortfall_lower_bound"],125)
        self.assertEqual(p4.audit("2026-10-12",[],[])["expected_cron_dispatches"],0)

    def test_288_completed_dispatches_without_bars_are_not_marked_market_outage(self):
        a=p4.audit(DAY,runs(),[])
        self.assertEqual(a["observed_scheduled_workflow_runs"],288)
        self.assertEqual(a["dispatch_count_shortfall_lower_bound"],0)
        self.assertEqual(a["dispatch_count_coverage_pct"],100)
        self.assertEqual(a["five_minute_observation_records"],0)
        self.assertTrue(a["no_observation_does_not_prove_market_data_failure"])
        self.assertFalse(a["permitted_real_order"])

    def test_fewer_actual_scheduled_runs_mark_count_shortfall_not_exact_slots(self):
        all_runs=runs(286)
        x=p4.audit(DAY,all_runs,[])
        self.assertEqual(x["dispatch_count_shortfall_lower_bound"],2)
        self.assertTrue(x["individual_missed_cron_slots_unverifiable"])
        self.assertEqual(x["github_run_outcome_counts"],{"success":286})
        self.assertEqual(x["excluded_push_or_manual_runs"],0)

    def test_manual_runs_do_not_boost_5m_schedule_coverage(self):
        other={"id":1200,"event":"push","status":"completed",
               "conclusion":"success","created_at":START.isoformat()}
        x=p4.audit(DAY,runs(3)+[other],[])
        self.assertEqual(x["observed_scheduled_workflow_runs"],3)
        self.assertEqual(x["excluded_push_or_manual_runs"],1)

    def test_closed_bar_gap_distinct_from_paused_without_observation(self):
        journal=[row(CLOSE),row(CLOSE+3*p4.STEP_MS,fresh=False)]
        x=p4.audit(DAY,runs(3),journal)
        self.assertEqual(x["observed_closed_bar_gaps_internal_only"],2)
        self.assertEqual(x["late_or_not_new_observation_rows"],1)
        self.assertTrue(x["unobserved_bar_gaps_at_start_or_end_unknown"])

    def test_duplicate_research_key_never_counts_as_new_trade(self):
        r1=row(CLOSE,overlap=["ALPHAUSDT"],p3=["ALPHAUSDT"])
        r2=dict(r1)
        r2["observed_at_utc"]=dt.datetime.fromtimestamp(
            (CLOSE+400000)/1000,UTC).isoformat()
        x=p4.audit(DAY,runs(3),[r1,r2])
        self.assertEqual(x["duplicate_observer_rows_suppressed"],1)
        self.assertEqual(len(x["p1_and_5m_research_confluences_deduplicated"]),1)
        self.assertEqual(len(x["p3_retrospective_geometry_passes_deduplicated"]),1)
        self.assertEqual(x["trade_signal_count"],0)

    def test_fail_closed_observer_transition_recorded_not_a_trade(self):
        x=p4.audit(DAY,runs(3),[
            row(CLOSE),
            row(CLOSE+p4.STEP_MS,state="FAIL_CLOSED_PARTIAL_5M_DATA")])
        self.assertEqual(x["observer_fail_closed_rows"],1)
        self.assertEqual(len(x["observer_state_transitions"]),2)

    def test_nonzero_trade_signal_in_research_journal_fails(self):
        r=row();r["trade_signal_count"]=1
        with self.assertRaisesRegex(p4.AuditError,"NONZERO_TRADE"):
            p4.audit(DAY,runs(1),[r])

    def test_unapproved_p3_trade_is_rejected_at_audit(self):
        r=row(p3=["ALPHAUSDT"])
        r["p3_audits"][0]["eligible_for_trade"]=True
        with self.assertRaisesRegex(p4.AuditError,"P3_JOURNAL_MUST_BE_NO_TRADE"):
            p4.audit(DAY,runs(1),[r])

    def test_future_candle_rejected(self):
        r=row(int(dt.datetime(2026,10,15,0,0,tzinfo=UTC).timestamp()*1000))
        with self.assertRaisesRegex(p4.AuditError,"CANDLE_OUTSIDE_REQUESTED_DAY"):
            p4.audit(DAY,runs(1),[r])

    def test_duplicate_GitHub_run_id_rejected(self):
        original=runs(1)
        with self.assertRaisesRegex(p4.AuditError,"DUPLICATE_GITHUB_RUN_ID"):
            p4.audit(DAY,original+original,[])

    def test_render_explains_coverage_is_not_precise_SLA(self):
        a=p4.audit(DAY,runs(1),[])
        note=p4.markdown(a)
        self.assertIn("不是严格的原定cron时刻",note)
        self.assertIn("NO TRADE",note)

if __name__=="__main__":
    unittest.main()
