#!/usr/bin/env python3
"""P5 wave stage tests: do not mistake 98%-recovery noise for new small pullback."""
import datetime as dt,unittest
import p5_wave_structure as w
import p4_pullback_events as p4
import p4b_actual_entry_event_backtest as b
D=dt.date(2025,1,1)
A=str(D)
def make(close,start=D):
 bars=[]
 for i,v in enumerate(close):
  d=start+dt.timedelta(days=i)
  t=int(dt.datetime.combine(d,dt.time(),dt.timezone.utc).timestamp()*1000)
  bars.append({"t":t,"o":v,"h":v+.1,"l":v-.1,"c":v,"v":100.})
 return bars
def classify(values):
 bars=make(values)
 return w.classify_daily("ALPINEUSDT",A,A,bars,str(D+dt.timedelta(days=len(values)-1)))
class StageTests(unittest.TestCase):
 def test_recovery_to_98_percent_does_not_rearm_new_disagreement(self):
  # P4 begins episode2 after 98.5% bounce and another 3% fall;
  # P5 treats both as the same first divergence of the ONE impulse.
  s=[100,99.9,96,96.4,98.6,96.5,97.5]
  p,_=p4.classify_daily("ALPINEUSDT",A,A,make(s),str(D+dt.timedelta(days=6)))
  q,info=classify(s)
  self.assertEqual(p.episode_number,2)
  self.assertEqual(q.episode_number,1)
  self.assertEqual(info["reason"],"ready")
 def test_two_complete_closes_above_old_peak_confirm_new_stage(self):
  s=[100,99.9,96,96.3,100.3,100.4,96,97]
  first,_=classify(s[:4]); second,diag=classify(s)
  self.assertEqual(first.episode_number,1)
  self.assertEqual(second.episode_number,2)
  self.assertEqual(diag["reason"],"ready")
  self.assertNotEqual(first.event_id,second.event_id)
 def test_single_close_above_peak_does_not_rearm(self):
  s=[100,96,97,100.3,96,97]
  e,d=classify(s)
  self.assertEqual(e.episode_number,1)
  self.assertEqual(d["reason"],"ready")
 def test_large_divergence_invalidates_wave_for_buy2(self):
  s=[100,96,95,82,83]
  e,d=classify(s)
  self.assertIsNone(e)
  self.assertEqual(d["reason"],"big_divergence_invalidates_buy2")
 def test_third_structural_event_is_prohibited(self):
  s=[100,96,97,100.3,100.4,96,97,100.5,100.6,96,97]
  e,d=classify(s)
  self.assertEqual(e.episode_number,3)
  self.assertEqual(d["reason"],"third_or_later_real_structural_divergence")
 def test_different_asof_dates_do_not_inject_future_bars(self):
  s=[100,99,96,97]
  early=str(D+dt.timedelta(days=2))
  with self.assertRaisesRegex(ValueError,"FUTURE_OR_STALE_BAR"):
   w.classify_daily("ALPINEUSDT",A,A,make(s),early)
 def test_gap_and_future_admission_fail_closed(self):
  s=make([100,96,97])
  s[2]["t"]+=86400000
  with self.assertRaisesRegex(ValueError,"GAPPED_HISTORY"):
   w.classify_daily("ALPINEUSDT",A,A,s)
  with self.assertRaisesRegex(ValueError,"FUTURE_BREAKOUT_OR_ADMISSION"):
   w.classify_daily("ALPINEUSDT","2025-01-08",A,make([100,96,97]))
 def test_p5_buy2_is_subset_of_frozen_p2_and_retries_until_real_entry(self):
  s=[100,99.9,96,96.4,98.6,96.5,97.5]
  signals=[]
  for i in (3,4,5,6):
   signals.append({"symbol":"ALPINEUSDT","rank":1,"admission_day":A,
     "day":str(D+dt.timedelta(days=i)),"pattern_types":["BUY2_PULLBACK"],
     "history":make(s[:i+1])})
  approved={("ALPINEUSDT",A):{"breakout_day":A,"rank":1}}
  new,c,reasons,_=b.gate_entries_only(signals,approved,classifier=w.classify_daily)
  self.assertLessEqual(len(new),len(signals))
  self.assertEqual(c["P2_existing_daily_signals"],4)
  self.assertEqual(c["P4b_distinct_eligible_event_ids"],1)
  self.assertGreaterEqual(c["P4b_eligible_repeated_daily_signals"],1)
  self.assertEqual(len({x["pullback_event_id"] for x in new}),1)
if __name__=="__main__":unittest.main()
