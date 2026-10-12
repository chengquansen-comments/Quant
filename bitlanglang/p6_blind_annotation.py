#!/usr/bin/env python3
"""P6 blind, point-in-time, outcome-free human pattern benchmark.

Sealed version: P6-annotation-v1; frozen P2 full-historic universe and spot
data; no P2/P4/P5 PnL. The reviewer sees ONLY normalized OHLC, volume, BTC
and past historical admission/breakout markers, plus opaque case ID.

Two sources per year (old BUY2 daily candidate / eligible watchlist control),
12 each * 4 years = 96 independent blind cases; within each stratum 6 dev and
6 evaluation. Split is by *entire* historical admission event, NEVER by date
or individual candle, to prevent nearby repeat observations entering both.
Six previously viewed outcome-chosen diagnostic symbols are excluded from ALL
blind selection and kept as separate known-case audits.

No computed rule-based label is a human ground truth. Human annotation remains
explicitly PENDING until two distinct raters and disagreement adjudication.
"""
from __future__ import annotations
import argparse,collections,csv,datetime as dt,functools,hashlib,json,math,pathlib
from statistics import mean
import historical_pit_trade_v1 as pittrade
import historical_pit_universe_v1 as pit
import p4_historical_event_backtest as p4a
import p4_pullback_events as p4
import p5_wave_structure as p5

VERSION="P6_blind_annotation_v1"
SEED="P6_2026_10_13_frozen_no_outcome_sampling_v1"
YEARS=("2023","2024","2025","2026")
DIAGNOSTIC_SYMBOLS=frozenset(("ALPINEUSDT","TWTUSDT","ZECUSDT",
                              "SPKUSDT","CTSIUSDT","SUPERUSDT"))
STRATUM_PER_SPLIT=6  # 4 years x 2 strata x 2 splits x 6 = 96
TRACKS=("development","evaluation")
HISTORY=90
DAY_MS=86400000
ROOT=pathlib.Path(__file__).parent
NO_LABEL_FIELDS=frozenset(("return","roi","future","exit","profit","pnl","win","loss",
                          "tp1","tp2","model","p2","p4","p5","symbol","date",
                          "timestamp","admission","rank","signal"))

def rank(key):
 return hashlib.sha256((SEED+"|"+key).encode("utf-8")).hexdigest()

def split_id(symbol,admission_day):
 h=int(rank("group|"+symbol+"|"+admission_day)[:8],16)
 return TRACKS[h%2]

def daily_rows(load,symbol,day):
 ending=dt.date.fromisoformat(day)
 raw=pit.last_k(load(symbol),ending,HISTORY)
 if raw is None or len(raw)!=HISTORY:raise RuntimeError("P6_MISSING_CONSECUTIVE_PRIOR_DAILY_BARS")
 for i,b in enumerate(raw):
  exact=pit.dayts(ending)-DAY_MS*(HISTORY-1-i)
  if b["t"]!=exact:raise RuntimeError("P6_FUTURE_OR_GAPPED_BAR")
  if not all(math.isfinite(b[k]) and b[k]>0 for k in ("o","h","l","c","v") if k!="v"):
   raise RuntimeError("P6_INVALID_DAILY_OHLCV")
  if not (0<b["l"]<=min(b["o"],b["c"])<=max(b["o"],b["c"])<=b["h"]) or b["v"]<0:
   raise RuntimeError("P6_INVALID_DAILY_BAR_RANGE")
 return raw

def build_pool(doc,signals,admissions):
 observed={}
 for s in signals:
  key=(s["symbol"],s["admission_day"],s["day"])
  if key in observed:raise RuntimeError("P6_DUPLICATED_BASELINE_SIGNAL_DAY")
  observed[key]=s
 pool={}
 for snap in doc["snapshots"]:
  day=(dt.datetime.fromisoformat(snap["as_of_utc"]).date()-dt.timedelta(days=1)).isoformat()
  for w in snap.get("watchlist",[]):
   if not w.get("market_temperature_pass_on_day"):continue
   sym=w["symbol"];adm=w["admission_day"]
   if sym in DIAGNOSTIC_SYMBOLS:continue
   if (sym,adm) not in admissions:raise RuntimeError("P6_INVENTED_UNPROVEN_HISTORICAL_LEADER")
   ref=admissions[(sym,adm)]
   if ref["rank"]!=w["rank_at_admission"]:raise RuntimeError("P6_RANK_PROVENANCE_FAILED")
   breakout=ref["breakout_day"]
   if breakout>adm or adm>day:raise RuntimeError("P6_FUTURE_ADMISSION")
   if (dt.date.fromisoformat(day)-dt.date.fromisoformat(breakout)).days>=HISTORY:
    continue
   if (dt.date.fromisoformat(day)-dt.date.fromisoformat(adm)).days>30:
    raise RuntimeError("P6_UNFROZEN_WATCHLIST_TTL")
   s=observed.get((sym,adm,day))
   is_buy2=s is not None and "BUY2_PULLBACK" in s["pattern_types"]
   key=(sym,adm,day)
   if key in pool:raise RuntimeError("P6_DUPLICATED_WATCHLIST_DAY")
   pool[key]={"symbol":sym,"admission_day":adm,"breakout_day":breakout,
              "day":day,"year":day[:4],"rank":w["rank_at_admission"],
              "P2_buy2_candidate":bool(is_buy2),
              "group_key":sym+"|"+adm,"track":split_id(sym,adm)}
 if not pool:raise RuntimeError("P6_EMPTY_HISTORICAL_LEADER_POOL")
 return list(pool.values())

def sample_cases(pool,quota=STRATUM_PER_SPLIT):
 """Deterministic, outcome-independent one observation per group/stratum.

 A historical group belongs to one track for ALL dates and ALL P2 gate states.
 No blind class is inferred from P2's output, and class balance is
 intentionally artificial: precision on the panel != live universe precision.
 """
 chosen=[];trace={}
 for year in YEARS:
  for flag in (True,False):
   for track in TRACKS:
    bygroup=collections.defaultdict(list)
    for row in pool:
     if row["year"]==year and row["P2_buy2_candidate"]==flag and row["track"]==track:
      bygroup[row["group_key"]].append(row)
    group_order=sorted(bygroup,key=lambda g:rank("order|"+year+"|"+str(flag)+"|"+track+"|"+g))
    if len(group_order)<quota:
     raise RuntimeError(f"P6_INSUFFICIENT_UNBIASED_GROUPS year={year} buy2={flag} track={track} have={len(group_order)} need={quota}")
    for grp in group_order[:quota]:
     members=bygroup[grp]
     row=min(members,key=lambda x:rank("within_group|"+x["symbol"]+"|"+x["admission_day"]+"|"+x["day"]))
     chosen.append(dict(row))
    trace[f"{year}|{int(flag)}|{track}"]={"groups_available":len(group_order),"selected":quota}
 if len(chosen)!=len(YEARS)*2*len(TRACKS)*quota:raise RuntimeError("P6_WRONG_QUOTA_TOTAL")
 if len({(x["symbol"],x["admission_day"],x["day"]) for x in chosen})!=len(chosen):
  raise RuntimeError("P6_DUPLICATE_BLIND_CASE")
 splits=collections.defaultdict(set)
 for x in chosen:splits[x["group_key"]].add(x["track"])
 if any(len(v)>1 for v in splits.values()):raise RuntimeError("P6_TRAIN_EVAL_LEADER_EVENT_LEAKAGE")
 # Shuffle ID independently of year/gate/track, and do not leak symbol/date in ID.
 chosen.sort(key=lambda x:rank("anonymous_id|"+x["symbol"]+"|"+x["admission_day"]+"|"+x["day"]))
 for n,x in enumerate(chosen,1):x["case_id"]=f"C{n:04d}"
 return chosen,trace

def classify_from_cutoff(case,spot):
 sym=case["symbol"];adm=case["admission_day"];breakout=case["breakout_day"]
 p4e,p4d=p4.classify_daily(sym,adm,breakout,spot,case["day"])
 p5e,p5d=p5.classify_daily(sym,adm,breakout,spot,case["day"])
 return {"P2_historical_buy2_signal":case["P2_buy2_candidate"],
         "P4b_episode":p4e.episode_number if p4e else None,
         "P4b_ready":p4d["reason"]=="ready","P4b_reason":p4d["reason"],
         "P5_episode":p5e.episode_number if p5e else None,
         "P5_ready":p5d["reason"]=="ready","P5_reason":p5d["reason"]}

def chart(case,bars,btc,where):
 """No ticker/date/PnL/model outputs in chart file or figure metadata."""
 import matplotlib
 matplotlib.use("Agg")
 import matplotlib.pyplot as plt
 from matplotlib.patches import Rectangle
 x=list(range(-HISTORY+1,1))
 b0=bars[0]["c"];btc0=btc[0]["c"]
 y=[v["c"]/b0*100 for v in bars]
 fig,(ax,av,ab)=plt.subplots(3,1,figsize=(11,7),sharex=True,
                             gridspec_kw={"height_ratios":[3.2,1.0,1.3]})
 for i,z in enumerate(bars):
  c=(i-HISTORY+1)
  lo=z["l"]/b0*100;hi=z["h"]/b0*100
  o=z["o"]/b0*100;cl=z["c"]/b0*100
  ax.vlines(c,lo,hi,linewidth=.8,alpha=.65)
  ax.add_patch(Rectangle((c-.24,min(o,cl)),.48,max(abs(cl-o),.015),
                         linewidth=.35,fill=False))
 ax.plot(x,y,linewidth=.5,alpha=.5)
 ax.set_ylabel("Asset OHLC normalized (start=100)")
 ax.grid(alpha=.15)
 admitted=(dt.date.fromisoformat(case["admission_day"])-dt.date.fromisoformat(case["day"])).days
 breakout=(dt.date.fromisoformat(case["breakout_day"])-dt.date.fromisoformat(case["day"])).days
 if -HISTORY<breakout<=0:
  ax.axvline(breakout,linestyle=":",alpha=.55,linewidth=1)
  ax.text(breakout,ax.get_ylim()[1],"  PAST breakout",va="top",fontsize=8)
 if -HISTORY<admitted<=0:
  ax.axvline(admitted,linestyle="--",alpha=.65,linewidth=1)
  ax.text(admitted,ax.get_ylim()[0],"  PAST leader admission",va="bottom",fontsize=8)
 volumes=[v["v"] for v in bars]
 volbase=sum(volumes[:30])/30
 av.bar(x,[v/volbase for v in volumes],width=.7,alpha=.6)
 av.set_ylabel("Volume / prior 30d mean")
 av.grid(alpha=.1)
 ab.plot(x,[v["c"]/btc0*100 for v in btc],linewidth=1.15)
 ab.set_ylabel("BTC close normalized")
 ab.set_xlabel("Completed UTC day relative to as-of close (0 = last known)")
 ab.grid(alpha=.15)
 ax.set_xlim(-HISTORY,0.7)
 fig.suptitle("BLIND "+case["case_id"]+" | Historical candles ONLY; NO next-day outcome",fontsize=12)
 fig.tight_layout(rect=[0,0,1,.97])
 fig.savefig(where,dpi=105,metadata={"Software":"P6 blind historical chart","Description":"No lookahead, no trading results"})
 plt.close(fig)

def verify_reviewer_csv(path,cases):
 with pathlib.Path(path).open(newline="",encoding="utf8") as f:
  x=list(csv.DictReader(f))
 wanted={"case_id","chart","label","confidence","notes"}
 if not x or set(x[0])!=wanted:raise RuntimeError("P6_REVIEWER_SCHEMA_INVALID")
 ids=[r["case_id"] for r in x]
 if len(ids)!=len(cases) or set(ids)!={c["case_id"] for c in cases} or len(ids)!=len(set(ids)):
  raise RuntimeError("P6_REVIEWER_CASES_MISMATCH")
 for row in x:
  if row["chart"]!=f"blind_charts/{row['case_id']}.png":
   raise RuntimeError("P6_REVIEWER_CHART_LOCATION_CHANGED")
  if row["label"] or row["confidence"] or row["notes"]:
   raise RuntimeError("P6_REVIEWER_TEMPLATE_MUST_START_WITHOUT_PRELABELS")
 return len(x)

def generate(source,out,make_charts=True,quota=STRATUM_PER_SPLIT):
 doc=json.loads((source/"historical_pit_universe_v1.json").read_text(encoding="utf8"))
 if doc["status"]!="HISTORICAL_UNIVERSE_RECONSTRUCTED" or doc["study_dates"]!=["2023-01-01","2026-09-30"]:
  raise RuntimeError("P6_INVALID_FROZEN_1369DAY_PROVENANCE")
 admissions=p4a.historical_evidence(doc)
 loader=functools.lru_cache(maxsize=256)(pittrade.cache_daily)
 signals,counts=pittrade.eligible_signals(doc,loads=loader)
 if len(signals)!=600 or counts["raw_topten_member_days"]!=13690:
  raise RuntimeError("P6_DIFFERENT_FROM_FROZEN_P2_BUY_SIGNAL_COUNT")
 pool=build_pool(doc,signals,admissions)
 selected,trace=sample_cases(pool,quota)
 out.mkdir(parents=True,exist_ok=True)
 blind_dir=out/"blind_charts";blind_dir.mkdir(exist_ok=True)
 private=[]
 visible=[]
 for i,case in enumerate(selected):
  spot=daily_rows(loader,case["symbol"],case["day"])
  btc=daily_rows(loader,"BTCUSDT",case["day"])
  # Digest precisely what can be seen by a human; no future price ever included.
  ohlc=[{key:v[key] for key in ("t","o","h","l","c","v")} for v in spot]
  chart_source_sha256=hashlib.sha256(json.dumps(ohlc,sort_keys=True).encode()).hexdigest()
  model=classify_from_cutoff(case,spot)
  path=f"blind_charts/{case['case_id']}.png"
  if make_charts:chart(case,spot,btc,out/path)
  private.append({"case_id":case["case_id"],"track":case["track"],
                  "symbol":case["symbol"],"admission_day":case["admission_day"],
                  "breakout_day":case["breakout_day"],"as_of_day":case["day"],
                  "as_of_utc":(dt.date.fromisoformat(case["day"])+dt.timedelta(days=1)).isoformat()+"T00:00:00Z",
                  "historic_original_topten_rank":case["rank"],
                  "sampling_stratum_P2_buy2":case["P2_buy2_candidate"],
                  "original_90d_OHLCV_sha256":chart_source_sha256,
                  "model_decisions_hidden_from_raters":model})
  visible.append({"case_id":case["case_id"],"chart":path,"label":"","confidence":"","notes":""})
  if (i+1)%20==0:print("P6_BLIND_RENDERED",i+1,flush=True)
 with (out/"reviewer_blind_template_A.csv").open("w",newline="",encoding="utf8") as f:
  w=csv.DictWriter(f,fieldnames=["case_id","chart","label","confidence","notes"])
  w.writeheader();w.writerows(visible)
 # Independent B schema must be identical; no prefilled human labels.
 with (out/"reviewer_blind_template_B.csv").open("w",newline="",encoding="utf8") as f:
  w=csv.DictWriter(f,fieldnames=["case_id","chart","label","confidence","notes"])
  w.writeheader();w.writerows(visible)
 # Private file is NEVER put in same reviewer-facing artifact in CI.
 private_doc={"version":VERSION,"status":"LABELS_PENDING_TWO_INDEPENDENT_HUMAN_RATERS",
              "study_dates":doc["study_dates"],
              "source_p2_GitHub_workflow_run":38317241605,
              "source_reference":"FROZEN HISTORIC PIT 1369d original BUY2 labels, not original-trader actual outcomes",
              "sample_seed":SEED,"diagnostic_symbols_excluded":sorted(DIAGNOSTIC_SYMBOLS),
              "split_rule":"SHA256 historical leader admission GROUP locked to one track",
              "sampling":"per calendar year, old P2 BUY2 yes/no, dev/eval; 6 per stratum = 96",
              "not_population_representative":True,"no_PnL_used_in_sampling":True,
              "selected":len(private),"pool_size":len(pool),"P2_frozen_daily_signals":len(signals),
              "counts_per_stratum":trace,"cases":private}
 (out/"PRIVATE_sealed_audit.json").write_text(json.dumps(private_doc,ensure_ascii=False,indent=2),encoding="utf8")
 manifest={"version":VERSION,"status":"PENDING_INDEPENDENT_HUMAN_LABELS",
           "chart_count":len(visible),"per_year_and_stratum":2*len(TRACKS)*quota,
           "two_reviewers_required":True,"no_independent_ground_truth_yet":True,
           "excluded_known_case_symbols_count":len(DIAGNOSTIC_SYMBOLS),
           "reviewer_input_blinded":True,
           "no_future_ohlcv_in_charts":True,
           "sample_group_leakage_check":True,
           "historical_study_previously_inspected_cannot_claim_OOS":True}
 (out/"reviewer_public_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf8")
 for f in ("reviewer_blind_template_A.csv","reviewer_blind_template_B.csv"):
  with (out/f).open(newline="",encoding="utf8") as handle:rows=list(csv.DictReader(handle))
  if len(rows)!=len(selected):raise RuntimeError("P6_REVIEWER_CASE_COUNT")
  if any(set(r)-{"case_id","chart","label","confidence","notes"} or r["label"] for r in rows):
   raise RuntimeError("P6_REVIEWER_FUTURE_LABEL_LEAK")
 return private_doc,manifest

def main():
 p=argparse.ArgumentParser()
 p.add_argument("--input",type=pathlib.Path,default=pathlib.Path("p2"))
 p.add_argument("--output",type=pathlib.Path,default=ROOT/"p6_blind")
 p.add_argument("--no-charts",action="store_true")
 args=p.parse_args()
 secret,public=generate(args.input,args.output,not args.no_charts)
 print("P6_BLIND_DATASET_ACCEPTED",public["chart_count"],
       "eligible_original_leader_days",secret["pool_size"],
       "manual_ground_truth","PENDING",flush=True)

if __name__=="__main__":main()
