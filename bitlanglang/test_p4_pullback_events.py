#!/usr/bin/env python3
"""P4 no-lookahead historical small pullback episode identity regression."""
import datetime as dt,unittest
import p4_pullback_events as e
import p4_historical_event_backtest as p

ORIGIN=dt.date(2025,1,1)
def history(close):
 result=[]
 for i,v in enumerate(close):
  d=ORIGIN+dt.timedelta(days=i)
  t=int(dt.datetime.combine(d,dt.time(),dt.timezone.utc).timestamp()*1000)
  result.append({"t":t,"o":v,"h":max(100.1,v+0.3),"l":v-0.3,
                 "c":v,"v":100})
 return result
# Events:
# 2: drawdown1 enters; 3,4: still same active episode; 5: 98.5% recovered
# 6: drawdown2 enters; 7: uptick; 8: recovered; 9: drawdown3; 10: uptick
DATA=[100.,99.,96.,96.4,96.7,98.5,96.2,96.7,98.5,96.1,96.7]
ADM="2025-01-01"
def check(i):
 bars=history(DATA[:i+1])
 day=(ORIGIN+dt.timedelta(days=i)).isoformat()
 return e.classify_daily("ALTUSDT",ADM,ADM,bars,day)
class EpisodeTests(unittest.TestCase):
 def test_first_event_same_id_on_multiple_bounce_days(self):
  a,da=check(3)
  b,db=check(4)
  self.assertEqual(da["reason"],"ready")
  self.assertEqual(db["reason"],"ready")
  self.assertEqual(a.episode_number,1)
  self.assertEqual(a.event_id,b.event_id)
  self.assertEqual(a.start_day,"2025-01-03")
 def test_one_alert_per_episode_even_before_5m_trade(self):
  a,da=check(3);b,db=check(4);seen=set()
  self.assertTrue(e.verify_signal(a,da,ADM,a.candidate_day,seen)[0])
  self.assertEqual(e.verify_signal(b,db,ADM,b.candidate_day,seen),
                   (False,"same_pullback_event_already_signaled"))
  self.assertEqual(len(seen),1)
 def test_second_allowed_third_forbidden_no_rearm_without_recovery(self):
  first,_=check(3);second,d2=check(7);third,d3=check(10)
  self.assertEqual(second.episode_number,2)
  self.assertEqual(d2["reason"],"ready")
  self.assertEqual(third.episode_number,3)
  self.assertEqual(d3["reason"],"third_or_later_pullback_forbidden")
  self.assertNotEqual(first.event_id,second.event_id)
  self.assertNotEqual(second.event_id,third.event_id)
  ok,msg=e.verify_signal(third,d3,ADM,third.candidate_day,set())
  self.assertFalse(ok)
 def test_episode_remains_stable_with_new_day_added(self):
  bars=history(DATA[:4]);x,d=e.classify_daily("ALTUSDT",ADM,ADM,bars,utc_day(bars[-1]["t"]))
  self.assertEqual(x.event_id,check(3)[0].event_id)
  future=history(DATA[:5])
  with self.assertRaisesRegex(ValueError,"FUTURE_OR_STALE_DAILY_BAR"):
   e.classify_daily("ALTUSDT",ADM,ADM,future,utc_day(bars[-1]["t"]))
 def test_prior_episodes_counted_from_breakout_before_admission(self):
  d=(ORIGIN+dt.timedelta(days=6)).isoformat()
  bars=history(DATA[:11])
  x,status=e.classify_daily("ALTUSDT",d,ADM,bars,utc_day(bars[-1]["t"]))
  self.assertEqual(x.episode_number,3)
  self.assertEqual(status["reason"],"third_or_later_pullback_forbidden")
 def test_breakout_beyond_history_does_not_guess(self):
  bars=history(DATA[:6])
  v,why=e.classify_daily("ALTUSDT",ADM,"2024-12-31",bars,utc_day(bars[-1]["t"]))
  self.assertIsNone(v)
  self.assertEqual(why["reason"],"breakout_anchor_not_in_90day_history")
 def test_first_two_p4_gate_subset_original_p2_and_other_pattern_unchanged(self):
  evidence={("ALTUSDT",ADM):{"breakout_day":ADM,"rank":1}}
  signals=[]
  for i in (3,4,7,10):
   d=(ORIGIN+dt.timedelta(days=i)).isoformat()
   labels=["BUY2_PULLBACK"]
   if i==4:labels=["BUY1_RETEST","BUY2_PULLBACK"]
   signals.append({"symbol":"ALTUSDT","admission_day":ADM,"rank":1,
                   "day":d,"pattern_types":labels,"history":history(DATA[:i+1])})
  result,cnts,reasons,audit=p.gate_existing_p2_signals(signals,evidence)
  self.assertEqual(cnts["baseline_buy2_daily_signal_days"],4)
  self.assertEqual(cnts["event_unique_accepted_buy2_signal_days"],2)
  self.assertEqual(cnts["event_rejected_buy2_signal_days"],2)
  self.assertEqual(len(result),3)
  self.assertEqual(result[0]["pattern_types"],["BUY2_PULLBACK"])
  self.assertEqual(result[1]["pattern_types"],["BUY1_RETEST"])
  self.assertEqual(result[-1]["pullback_episode_number"],2)
  self.assertEqual(reasons["same_pullback_event_already_signaled"],1)
  self.assertEqual(reasons["third_or_later_pullback_forbidden"],1)
  self.assertEqual(len(audit),4)
 def test_event_reproducibility_under_repeated_scanning(self):
  evidence={("ALTUSDT",ADM):{"breakout_day":ADM,"rank":1}}
  signals=[{"symbol":"ALTUSDT","admission_day":ADM,"rank":1,
            "day":(ORIGIN+dt.timedelta(days=i)).isoformat(),"pattern_types":["BUY2_PULLBACK"],
            "history":history(DATA[:i+1])} for i in (3,4,7)]
  a=p.gate_existing_p2_signals(signals,evidence)
  b=p.gate_existing_p2_signals(signals,evidence)
  self.assertEqual(a,b)
  self.assertEqual([x["pullback_episode_number"] for x in a[0]],[1,2])
def utc_day(t):return e.utc_day(t)
if __name__=="__main__":unittest.main()
