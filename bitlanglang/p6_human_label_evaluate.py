#!/usr/bin/env python3
"""P6 two-independent-human-rater agreement + strict sealed evaluation.

NO model evaluation if blank reviewer forms. No auto-labels, and no use of
original trade PnL as 'ground truth'. When two raters disagree, returns a
blinded adjudication worksheet only; no score until explicit human third
decision. Evaluation subset is permanently separate by leader admission.
"""
from __future__ import annotations
import argparse,collections,csv,json,math,pathlib
LABELS=("FIRST_SMALL_PULLBACK","SAME_PULLBACK_RETEST",
        "SECOND_SMALL_PULLBACK","THIRD_OR_LATER_PULLBACK",
        "LARGE_DIVERGENCE_NEW_BOX","NO_VALID_PULLBACK","UNSURE")
POSITIVE=frozenset(("FIRST_SMALL_PULLBACK","SAME_PULLBACK_RETEST","SECOND_SMALL_PULLBACK"))
HEADERS=("case_id","chart","label","confidence","notes")

def load_annotations(path,sealed,strict=True):
 cases={x["case_id"] for x in sealed["cases"]}
 with pathlib.Path(path).open(encoding="utf-8",newline="") as f:
  r=csv.DictReader(f)
  if set(r.fieldnames or ())!=set(HEADERS):raise RuntimeError("P6_INVALID_RATER_SCHEMA")
  arr=list(r)
 found={};missing=[];invalid=[]
 for row in arr:
  case_id=row["case_id"]
  if case_id in found or case_id not in cases:raise RuntimeError("P6_DUPLICATE_OR_UNKNOWN_RATER_CASE")
  if row["chart"]!=f"blind_charts/{case_id}.png":
   raise RuntimeError("P6_RATER_CHART_NOT_SAME_AS_BLIND_IMAGE")
  label=(row["label"] or "").strip()
  if not label:missing.append(case_id)
  elif label not in LABELS:invalid.append(case_id)
  if label:
   try:c=int((row["confidence"] or "").strip())
   except ValueError:raise RuntimeError("P6_CONFIDENCE_MUST_BE_1_TO_5")
   if c not in range(1,6):raise RuntimeError("P6_CONFIDENCE_OUT_OF_RANGE")
  found[case_id]=row
 if len(found)!=len(cases):raise RuntimeError("P6_MISSING_RATER_IDS")
 if invalid:raise RuntimeError(f"P6_UNKNOWN_HUMAN_LABEL {invalid}")
 if strict and missing:raise RuntimeError(f"P6_HUMAN_LABELS_INCOMPLETE {len(missing)}")
 return found,missing

def kappa(a,b):
 if len(a)!=len(b) or not a:return None
 po=sum(x==y for x,y in zip(a,b))/len(a)
 left=collections.Counter(a);right=collections.Counter(b)
 pe=sum(left[k]*right[k] for k in LABELS)/len(a)**2
 return round((po-pe)/(1-pe),6) if pe<1 else (1.0 if po==1 else None)

def bin_metrics(actual,pred):
 if len(actual)!=len(pred):raise RuntimeError("P6_MODEL_LABEL_LENGTH_MISMATCH")
 tp=sum(y and x for y,x in zip(actual,pred))
 fp=sum(not y and x for y,x in zip(actual,pred))
 fn=sum(y and not x for y,x in zip(actual,pred))
 tn=sum(not y and not x for y,x in zip(actual,pred))
 precision=tp/(tp+fp) if tp+fp else None
 recall=tp/(tp+fn) if tp+fn else None
 specificity=tn/(tn+fp) if tn+fp else None
 f1=2*precision*recall/(precision+recall) if precision is not None and recall is not None and precision+recall else None
 bacc=(recall+specificity)/2 if recall is not None and specificity is not None else None
 return {"N":len(actual),"tp":tp,"fp":fp,"fn":fn,"tn":tn,
         "precision":round(precision,5) if precision is not None else None,
         "recall":round(recall,5) if recall is not None else None,
         "specificity":round(specificity,5) if specificity is not None else None,
         "f1":round(f1,5) if f1 is not None else None,
         "balanced_accuracy":round(bacc,5) if bacc is not None else None}

def evaluate(sealed,a,b,arbitration=None):
 if sealed["version"]!="P6_blind_annotation_v1":raise RuntimeError("P6_UNKNOWN_PRIVATE_FROZEN_SAMPLE")
 if not a or not b:raise RuntimeError("P6_REQUIRES_TWO_DISTINCT_HUMAN_RATERS")
 ids=sorted(a)
 if ids!=sorted(b) or ids!=sorted(x["case_id"] for x in sealed["cases"]):
  raise RuntimeError("P6_ANNOTATION_KEY_MISMATCH")
 pairs=[(a[x]["label"],b[x]["label"]) for x in ids]
 disagreements=[x for x in ids if a[x]["label"]!=b[x]["label"]]
 out={"version":"P6_dual_human_structure_benchmark_v1",
      "rater_A_and_B_are_required_to_be_independent":True,
      "sample_N":len(ids),"agreement_count":len(ids)-len(disagreements),
      "exact_agreement_fraction":round((len(ids)-len(disagreements))/len(ids),5),
      "cohens_kappa_all_including_unsure":kappa([x for x,y in pairs],[y for x,y in pairs]),
      "disagreement_count":len(disagreements),"disagreements":disagreements,
      "human_truth_available":False,
      "warning":"Historical 2023-2026 was already used for previous strategy research; this is blind to labels/outcomes for raters, NOT untouched forward holdout."}
 if disagreements and arbitration is None:
  out["status"]="PENDING_HUMAN_DISAGREEMENT_ADJUDICATION"
  return out
 final={}
 if arbitration is not None:
  if set(arbitration)!=set(disagreements):
   raise RuntimeError("P6_ADJUDICATION_MUST_COVER_EXACTLY_DISAGREEMENTS")
  for x,row in arbitration.items():
   if row["label"] not in LABELS:raise RuntimeError("P6_ADJUDICATION_INVALID_LABEL")
   if not row.get("adjudicator_id") or not row.get("reason"):
    raise RuntimeError("P6_ADJUDICATION_REQUIRES_HUMAN_RATIONALE")
   final[x]=row["label"]
 for x in ids:
  if x not in final:final[x]=a[x]["label"]
 out["status"]="HUMAN_ADJUDICATED_LABEL_BENCHMARK_COMPLETE"
 out["human_truth_available"]=True
 cohort=collections.defaultdict(list)
 for case in sealed["cases"]:
  if final[case["case_id"]]!="UNSURE":cohort[case["track"]].append(case)
 out["final_labels_count_by_type"]=dict(collections.Counter(final.values()))
 out["adjudicated_final_labels_sha256"]="intentionally_not_exposed_to_reviewers"
 out["track_summaries"]={}
 for track,cases in sorted(cohort.items()):
  y=[final[x["case_id"]] in POSITIVE for x in cases]
  series={}
  for kind in ("P2","P4b","P5"):
   if kind=="P2":
    pred=[x["model_decisions_hidden_from_raters"]["P2_historical_buy2_signal"] for x in cases]
   else:
    pred=[x["model_decisions_hidden_from_raters"]["P2_historical_buy2_signal"] and
          x["model_decisions_hidden_from_raters"][kind+"_ready"] for x in cases]
   series[kind]=bin_metrics(y,pred)
  out["track_summaries"][track]={"valid_N":len(cases),"binary_classifiers":series,
                                 "labels_excluded_as_UNSURE":
                                    sum(final[x["case_id"]]=="UNSURE" for x in sealed["cases"] if x["track"]==track)}
 out["limitations"]=[
   "Structured human opinions are a proxy for the original trader's discretionary judgement, not market ground truth",
   "Old P2 BUY2 yes/no classes were sampled in equal numbers per year; per-panel precision is NOT representative of market precision",
   "P4b/P5 predictions use old P2 daily BUY2 as eligibility backbone and cannot recover missed true positives absent from old P2",
   "Third-party independent historical forward test has not occurred",
   "No pnl, futures funding, liquidation or inferred ROI used as annotation label"]
 return out

def read_adjudication(path):
 with pathlib.Path(path).open(encoding="utf-8",newline="") as f:
  rows=list(csv.DictReader(f))
 if not rows or set(rows[0])!={"case_id","label","adjudicator_id","reason"}:
  raise RuntimeError("P6_BAD_ADJUDICATION_SCHEMA")
 result={}
 for row in rows:
  if row["case_id"] in result:raise RuntimeError("P6_DUPLICATE_ARBITRATION")
  result[row["case_id"]]=row
 return result

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--private",type=pathlib.Path,required=True)
 ap.add_argument("--rater-a",type=pathlib.Path,required=True)
 ap.add_argument("--rater-b",type=pathlib.Path,required=True)
 ap.add_argument("--rater-a-id",required=True)
 ap.add_argument("--rater-b-id",required=True)
 ap.add_argument("--adjudication",type=pathlib.Path)
 ap.add_argument("--output",type=pathlib.Path,default=pathlib.Path("p6_evaluation"))
 args=ap.parse_args()
 if args.rater_a_id==args.rater_b_id or args.rater_a.resolve()==args.rater_b.resolve():
  raise RuntimeError("P6_BOTH_RATERS_MUST_BE_INDEPENDENT")
 sealed=json.loads(args.private.read_text(encoding="utf8"))
 a,_=load_annotations(args.rater_a,sealed)
 b,_=load_annotations(args.rater_b,sealed)
 arbitrated=read_adjudication(args.adjudication) if args.adjudication else None
 output=evaluate(sealed,a,b,arbitrated)
 args.output.mkdir(parents=True,exist_ok=True)
 (args.output/"P6_human_label_agreement.json").write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding="utf8")
 if output["status"]=="PENDING_HUMAN_DISAGREEMENT_ADJUDICATION":
  with (args.output/"P6_blind_adjudication_needed.csv").open("w",newline="",encoding="utf8") as f:
   w=csv.DictWriter(f,fieldnames=["case_id","label","adjudicator_id","reason"]);w.writeheader()
   for x in output["disagreements"]:w.writerow({"case_id":x,"label":"","adjudicator_id":"","reason":""})
 print("P6_HUMAN_LABEL_STATUS",output["status"],"N",output["sample_N"],flush=True)

if __name__=="__main__":main()
