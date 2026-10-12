#!/usr/bin/env python3
"""P6 separate RETROSPECTIVE diagnosis pack, NEVER included in blind sample.

ALPINE/TWT/ZEC/SPK/CTSI/SUPER were selected previously from known P2 winners
and losers, so MUST NOT be considered blind validation. This pack may contain
P2 observed realised PnL in its own audit CSV. Chart itself only sees the
symbol's 90 fully closed daily bars through the original P2 signal cutoff.
"""
from __future__ import annotations
import argparse,csv,datetime as dt,functools,pathlib,json
import p6_blind_annotation as blind
import p4_historical_event_backtest as p4a
import historical_pit_trade_v1 as trade

def generate(p2,output):
 doc=json.loads((p2/"historical_pit_universe_v1.json").read_text(encoding="utf8"))
 admissions=p4a.historical_evidence(doc)
 with (p2/"historical_pit_silo_v2_trades.csv").open(encoding="utf8",newline="") as f:
  alltrades=list(csv.DictReader(f))
 loading=functools.lru_cache(maxsize=256)(trade.cache_daily)
 output.mkdir(parents=True,exist_ok=True)
 count=0;rec=[]
 for sym in sorted(blind.DIAGNOSTIC_SYMBOLS):
  rows=sorted((x for x in alltrades if x["symbol"]==sym),key=lambda x:x["entry_utc"])
  if not rows:raise RuntimeError(f"P6_DIAGNOSTIC_EXPECTED_ORIGINAL_CASE_MISSING {sym}")
  # Historical earliest two actual P2 cases, without selecting best hindsight PnL.
  for r in rows[:2]:
   admission=r["admission_day"]
   proof=admissions.get((sym,admission))
   if not proof:raise RuntimeError(f"P6_DIAGNOSTIC_CASE_NO_HISTORICAL_PROOF {sym} {admission}")
   day=r["historical_signal_day"]
   if not (proof["breakout_day"]<=admission<=day):
    raise RuntimeError("P6_DIAGNOSTIC_TIME_REVERSAL")
   a=blind.daily_rows(loading,sym,day)
   b=blind.daily_rows(loading,"BTCUSDT",day)
   count+=1
   case={"case_id":f"D{count:03d}","symbol":sym,
         "admission_day":admission,"breakout_day":proof["breakout_day"],"day":day}
   blind.chart(case,a,b,output/(case["case_id"]+".png"))
   rec.append({"diagnostic_id":case["case_id"],"symbol":sym,"historical_admission_day":admission,
               "historical_signal_day":day,"P2_trade_entry_next_day_utc":r["entry_utc"],
               "P2_realized_trade_pnl_not_to_be_seen_by_blind_raters":r["trade_net_pnl"],
               "chart":case["case_id"]+".png","blind_eval_status":"EXCLUDED_KNOWN_OUTCOME"})
 with (output/"diagnostic_known_cases.csv").open("w",newline="",encoding="utf8") as f:
  w=csv.DictWriter(f,fieldnames=list(rec[0]));w.writeheader();w.writerows(rec)
 (output/"README.md").write_text("# P6历史已知盈亏案例诊断集（不属于盲测）\n\n"
  "ALPINE、TWT、ZEC、SPK、CTSI、SUPER都已经在P2—P5中被反复研究。"
  "本目录从冻结P2交易按时间选取每币最早1—2笔，不从盈利结果选最好的一笔；"
  "不允许并入96张正式盲评样本。\n"
  "PNG只含当时及以前的90根完整日K和BTC同期已收盘数据，"
  "CSV含P2已知盈亏只用于审计，不提供给盲标人员。\n",encoding="utf8")
 print("P6_DIAGNOSTIC_KNOWN_CASES",count,sorted(blind.DIAGNOSTIC_SYMBOLS),flush=True)

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--input",type=pathlib.Path,default=pathlib.Path("p2"))
 ap.add_argument("--output",type=pathlib.Path,default=pathlib.Path("bitlanglang/p6_diagnostic"))
 args=ap.parse_args()
 generate(args.input,args.output)
if __name__=="__main__":main()
