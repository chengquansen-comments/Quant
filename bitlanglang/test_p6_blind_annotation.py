#!/usr/bin/env python3
"""Offline P6 rigorous blind sampling and human-label gate tests."""
import csv,datetime as dt,json,pathlib,tempfile,unittest
import p6_blind_annotation as p
import p6_human_label_evaluate as h

class BlindDesign(unittest.TestCase):
 def pool(self):
  rows=[]
  for year in p.YEARS:
   for flag in (False,True):
    for track in p.TRACKS:
     for i in range(4):
      n=0
      while True:
       sym="ZZ"+str(year)+str(flag)+str(i)+"_"+str(n)+"USDT"
       admission=year+"-03-01"
       if p.split_id(sym,admission)==track:break
       n+=1
      rows.append({"symbol":sym,"admission_day":admission,"day":year+"-03-05",
                   "year":year,"breakout_day":year+"-02-27","rank":1,
                   "P2_buy2_candidate":flag,"group_key":sym+"|"+admission,
                   "track":track})
  return rows
 def test_sealed_quota_reproducible_and_event_split(self):
  pool=self.pool()
  x,trace=p.sample_cases(pool,quota=2)
  y,trace2=p.sample_cases(list(reversed(pool)),quota=2)
  self.assertEqual(x,y)
  self.assertEqual(len(x),32)
  self.assertEqual(len(set(z["case_id"] for z in x)),32)
  self.assertEqual({k:v["selected"] for k,v in trace.items()},
                   {k:v["selected"] for k,v in trace2.items()})
  groups={}
  for z in x:
   groups.setdefault(z["group_key"],set()).add(z["track"])
   self.assertEqual(z["track"],p.split_id(z["symbol"],z["admission_day"]))
  self.assertTrue(all(len(s)==1 for s in groups.values()))
  self.assertEqual(sum(z["P2_buy2_candidate"] for z in x),16)
 def test_short_stratum_fails_without_substituting_winners(self):
  with self.assertRaisesRegex(RuntimeError,"INSUFFICIENT_UNBIASED_GROUPS"):
   p.sample_cases(self.pool(),quota=99)
 def test_observation_does_not_allow_future_or_gapped_candles(self):
  date=dt.date(2025,5,1)
  def mk(d):
   return {"t":p.pit.dayts(d),"o":101.0,"h":102.0,"l":99.0,"c":100.0,"v":22.0}
  rows={p.pit.dayts(date-dt.timedelta(days=i)):mk(date-dt.timedelta(days=i))
        for i in range(90)}
  def loader(sym):return rows
  b=p.daily_rows(loader,"ALTUSDT",str(date))
  self.assertEqual(len(b),90)
  self.assertEqual(b[-1]["t"],p.pit.dayts(date))
  rows[p.pit.dayts(date+dt.timedelta(days=1))]=mk(date+dt.timedelta(days=1))
  self.assertEqual(p.daily_rows(loader,"ALTUSDT",str(date)),b)
  del rows[p.pit.dayts(date-dt.timedelta(days=3))]
  with self.assertRaisesRegex(RuntimeError,"MISSING_CONSECUTIVE"):
   p.daily_rows(loader,"ALTUSDT",str(date))
 def test_private_prediction_never_counts_as_human_truth(self):
  sealed={"version":"P6_blind_annotation_v1","cases":[
   {"case_id":"C0001","track":"development","model_decisions_hidden_from_raters":{
    "P2_historical_buy2_signal":True,"P4b_ready":True,"P5_ready":False}},
   {"case_id":"C0002","track":"evaluation","model_decisions_hidden_from_raters":{
    "P2_historical_buy2_signal":False,"P4b_ready":False,"P5_ready":False}}]}
  self.assertEqual(h.bin_metrics([True,False],[True,False])["f1"],1.0)
  a={"C0001":{"label":"FIRST_SMALL_PULLBACK"},
     "C0002":{"label":"NO_VALID_PULLBACK"}}
  b={"C0001":{"label":"FIRST_SMALL_PULLBACK"},
     "C0002":{"label":"LARGE_DIVERGENCE_NEW_BOX"}}
  r=h.evaluate(sealed,a,b)
  self.assertEqual(r["status"],"PENDING_HUMAN_DISAGREEMENT_ADJUDICATION")
  self.assertFalse(r["human_truth_available"])
  self.assertNotIn("track_summaries",r)
  fixed=h.evaluate(sealed,a,b,{"C0002":{"label":"NO_VALID_PULLBACK",
                                        "adjudicator_id":"R3","reason":"Independent visual adjudication"}})
  self.assertTrue(fixed["human_truth_available"])
  self.assertEqual(fixed["track_summaries"]["development"]["binary_classifiers"]["P2"]["f1"],1.0)
 def test_no_human_labels_is_fail_closed(self):
  sealed={"version":"P6_blind_annotation_v1","cases":[{"case_id":"C0001"}]}
  with tempfile.TemporaryDirectory() as d:
   f=pathlib.Path(d)/"rater.csv"
   with f.open("w",newline="") as out:
    w=csv.DictWriter(out,fieldnames=h.HEADERS);w.writeheader()
    w.writerow({"case_id":"C0001","chart":"blind_charts/C0001.png",
                "label":"","confidence":"","notes":""})
   with self.assertRaisesRegex(RuntimeError,"HUMAN_LABELS_INCOMPLETE"):
    h.load_annotations(f,sealed)
 def test_human_nonexistent_pnl_is_never_auto_filled(self):
  with self.assertRaisesRegex(RuntimeError,"P6_INVALID_RATER_SCHEMA"):
   with tempfile.TemporaryDirectory() as d:
    f=pathlib.Path(d)/"bad.csv"
    f.write_text("case_id,label,profit\nC0001,FIRST_SMALL_PULLBACK,42\n")
    h.load_annotations(f,{"cases":[{"case_id":"C0001"}]})

if __name__=="__main__":unittest.main()
