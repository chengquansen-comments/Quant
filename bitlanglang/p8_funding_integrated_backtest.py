#!/usr/bin/env python3
"""P8 FULL historical official funding integrated into ORIGINAL P2 fixed silo.

Unlike P7 frozen-position cashflow SHADOW, fees/funding here mutate the account
at EVERY historical settlement, so collateral, transfer amount, future tier
upgrades and trade notional are recomputed in chronological order.

Original Binance historical daily market, original ranked top10, same 3 leader
gates, original 5m/mark stop, 3R+2 take-profit targets and fixed collateral
silo; only funding settlement cash and its resulting path changes.

Contracts listing/suspension, exact historical risk limit brackets, high
frequency mark and order book are NOT verified. Not live approved.
"""
from __future__ import annotations
import argparse,collections,csv,datetime as dt,functools,json,pathlib,math
import p7_funding_contract_audit as p7
import historical_pit_silo_v2 as silo
import historical_pit_trade_v1 as trade
import historical_pit_continuous_v1 as whole

ROOT=pathlib.Path(__file__).parent

def frozen(trades_path):
 with trades_path.open(encoding="utf8",newline="") as f:
  return list(csv.DictReader(f))

def funding_provider(records,instant_flat_exemptions=frozenset()):
 """Verify official historical source archives before injecting into P2.

 Presence of prior P7 54 symbol-months is REQUIRED; a new candidate outside
 previously verified source data MUST fail instead of silently paying zero.
 """
 by_month={key:sorted(rows,key=lambda x:x["t"]) for key,rows in records.items()}
 checked=set()
 def look(sym,day):
  k=(sym,day.year,day.month)
  if k not in by_month:
   # P7 independently verified actual NKNUSDT 5m Mark-stop on the entry
   # candle. Exactly ZERO historical holding intervals cross a funding
   # settlement; a month file was not needed to audit this same-bar trade.
   # This exemption is frozen by original P2 entry=exit evidence only.
   if (sym,day) in instant_flat_exemptions:return []
   raise RuntimeError(f"P8_UNVERIFIED_FUNDING_SYMBOL_MONTH {k}")
  if k not in checked:
   arr=by_month[k]
   if not arr or any(x["symbol"]!=sym for x in arr):
    raise RuntimeError(f"P8_EMPTY_OR_WRONG_OFFICIAL_FUNDING_MONTH {k}")
   checked.add(k)
  start=whole.pit.dayts(day)
  return [x for x in by_month[k] if start<=x["t"]<start+86400000]
 return look

def same_fills(x,frozen_rows):
 """Different monetary sizes acceptable; changed executions make paired
  comparison invalid and must be disclosed, not claimed same-trade comparison.
 """
 a=[(x["symbol"],x["entry_utc"],x["exit_utc"]) for x in frozen_rows]
 b=[(x["symbol"],x["entry_utc"],x["exit_utc"]) for x in x]
 result={"exact_same_fills":a==b,"frozen_trade_count":len(a),
         "funded_trade_count":len(b)}
 if a!=b:
  added=[r for r in b if r not in set(a)]
  removed=[r for r in a if r not in set(b)]
  result.update({"new_or_changed_trades":len(added),"missing_or_changed_trades":len(removed),
                 "samples":[{"type":"added","fill":r} for r in added[:5]]+
                           [{"type":"removed","fill":r} for r in removed[:5]]})
 return result

def simulate(full_market,p2,source,archive_loader=p7.load_funding_month,settlement_policy="bar_open_before_exit"):
 start,end=whole.schedule(full_market)
 if (str(start),str(end))!=("2023-01-01","2026-09-30"):
  raise RuntimeError("P8_FROZEN_HISTORY_WINDOW_MISMATCH")
 if p2["execution"]["closed_trades"]!=92 or abs(p2["execution"]["return_pct"]-62.0086)>1e-5:
  raise RuntimeError("P8_FROZEN_ORIGINAL_P2_VERSION_MISMATCH")
 frozen_rows=frozen(source/"historical_pit_silo_v2_trades.csv")
 if len(frozen_rows)!=92:raise RuntimeError("P8_FROZEN_92_TRADES_ABSENT")
 spot_loader=functools.lru_cache(maxsize=256)(trade.cache_daily)
 sig,sel=trade.eligible_signals(full_market,loads=spot_loader)
 entries,entry_skips=trade.scan_entries(sig)
 if not sig or len(entries)<92:raise RuntimeError("P8_REAL_HISTORICAL_5M_CANDIDATE_COUNT")
 # Provenance: Binance OFFICIAL funding time-stamped monthly archive.
 records,manifests=p7.fetch_rates(frozen_rows,loader=archive_loader,max_workers=14)
 zero_duration_exemptions={(t["symbol"],dt.datetime.fromisoformat(t["entry_utc"]).date())
                           for t in frozen_rows if t["entry_utc"]==t["exit_utc"]}
 look=funding_provider(records,instant_flat_exemptions=zero_duration_exemptions)
 if settlement_policy=="strictly_pre_original_exit":
  # Sensitivity only. Original P2 exit is a *frozen historical outcome*,
  # never a signal available when the order is opened. Skip settlements
  # timestamped on/after that exact old exit 5m bar; no retrospective
  # modification of entry filters, not a live-tradable execution scheme.
  allowed=set()
  for row in frozen_rows:
   sym=row["symbol"]
   en=int(dt.datetime.fromisoformat(row["entry_utc"]).timestamp()*1000)
   ex=int(dt.datetime.fromisoformat(row["exit_utc"]).timestamp()*1000)
   if en==ex:continue
   for y,m in p7.months_between(en,ex):
    for record in records[(sym,y,m)]:
     if en<record["t"]<ex:
      allowed.add((sym,record["t"]))
  standard=look
  def strictly_before_exit(sym,day):
   return [rec for rec in standard(sym,day) if (sym,rec["t"]) in allowed]
  look=strictly_before_exit
 elif settlement_policy!="bar_open_before_exit":
  raise ValueError("P8_UNKNOWN_SETTLEMENT_ORDER_SENSITIVITY_POLICY")
 print("P8_OFFICIAL_FUNDING_VERIFIED",len(manifests),"monthly archives",
       "policy",settlement_policy,flush=True)
 result=silo.simulate(entries,start,end,funding_events_for_day=look)
 s=result["summary"]
 if s["total_days"]!=1369:raise RuntimeError("P8_INCOMPLETE_DAILY_EQUITY")
 if any(abs(r["conservation_delta"])>1e-7 for r in result["trades"]):
  raise RuntimeError("P8_FUNDED_WALLET_MONEY_CREATION_OR_LOSS")
 if abs(sum(r["funding_cashflow"] for r in result["trades"])-s["official_funding_cashflow"])>1e-7:
  if result["open_position"] is None:raise RuntimeError("P8_FUNDING_EVENT_ACCOUNTING_INCONSISTENT")
 fill_proof=same_fills(result["trades"],frozen_rows)
 if not fill_proof["exact_same_fills"]:
  # A real funded account can change entry eligibility through reserve exhaustion.
  # Full continuous reconstruction still valid, but not "same-fill" comparison.
  print("P8_EXECUTION_PATH_DIFFERS_FROM_FROZEN_P2",fill_proof,flush=True)
 extra={
  "version":"P8_funding_integrated_fixed_silo_v1",
  "funding_exit_bar_settlement_policy":settlement_policy,
  "status":"RESEARCH_ONLY_REAL_FUNDING_INCLUDED_NO_LIVE",
  "source":{"frozen_P2_run":38317241605,"verified_P7_funding_run":38326664772,
            "funding_data":"official Binance Vision USD-M monthly fundingRate",
            "futures_tape":"official Binance USD-M 5m trade + markPriceKlines"},
  "study_days":1369,"selection_source_unchanged":True,
  "P2_baseline":{"total_return_pct":p2["execution"]["return_pct"],
                 "max_dd_daily_pct":p2["execution"]["total_max_dd_daily_pct"],
                 "mark_low_dd_pct":p2["execution"]["observed_5m_mark_low_max_dd_pct"],
                 "final_total_wealth":p2["execution"]["final_total_wealth"],
                 "closed_trades":92},
  "P7_shadow_baseline":{"official_verified_months":54,
                        "funding_events_in_frozen_positions":380,
                        "frozen_notional_shadow_cashflow":-0.0038242056,
                        "not_real_full_account_replay":True},
  "P8_full_funded_account":s,
  "source_archive_verified_count":len(manifests),
  "paired_trade_path_proof":fill_proof,
  "annual_returns":year_returns(result["daily_nav"]),
  "limitations":["Funding settlement rate is an official dated archive record; cashflow is priced at the contemporaneous 5m Mark OPEN (not exact millisecond Mark).",
                 "Funding at same 5m bar as a limit exit or stop is conservatively booked before any exit; intrabar timestamp ordering unobservable.",
                 "True exchange historical leverage tier/risk bracket, liquidation mechanics, suspension/delisting trading status and order book slippage absent.",
                 "No human annotations and no assertion that the P2 discretionary buy-setup proxies are original-trader actual fills.",
                 "All 2023-2026 observations have been researched previously; not unseen out-of-sample."]
 }
 return extra,result,manifests,sel,entry_skips

def year_returns(daily):
 ret={}
 prior=1.
 for y in sorted(set(row["utc_date"][:4] for row in daily)):
  vals=[float(row["total_nav"]) for row in daily if row["utc_date"].startswith(y)]
  if not vals:raise RuntimeError("P8_EMPTY_CALENDAR_YEAR")
  peak=prior;low=0
  for v in vals:
   peak=max(peak,v)
   low=min(low,v/peak-1)
  ret[y]={"return_pct":round((vals[-1]/prior-1)*100,5),
          "max_dd_within_year_pct":round(low*100,5),
          "year_end_wealth":round(vals[-1],10)}
  prior=vals[-1]
 return ret

def write(output,archive,sim,manifests):
 output.mkdir(parents=True,exist_ok=True)
 (output/"p8_full_funded_account.json").write_text(json.dumps(archive,indent=2,ensure_ascii=False),encoding="utf8")
 with (output/"p8_funded_trade_ledger.csv").open("w",encoding="utf8",newline="") as f:
  cols=["symbol","historical_signal_day","admission_day","entry_utc","exit_utc","entry_price",
        "initial_stop","leverage","sleeve_tier_at_entry","sleeve_target","notional",
        "total_wealth_before","fees_and_slippage_assumed","funding_cashflow",
        "funding_settlements","trade_net_pnl","total_wealth_after","reserve_after",
        "sleeve_after","conservation_delta"]
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
  for r in sim["trades"]:w.writerow({k:r.get(k) for k in cols})
 with (output/"p8_funded_daily_nav.csv").open("w",encoding="utf8",newline="") as f:
  cols=["utc_date","total_nav","dd_pct"]
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
  for r in sim["daily_nav"]:w.writerow({k:r.get(k) for k in cols})
 with (output/"p8_funded_wallet_transfers.csv").open("w",encoding="utf8",newline="") as f:
  cols=["time_utc","symbol","type","amount","target_tier","new_target","total_wealth_threshold","shortfall"]
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
  for r in sim["wallet_transfers"]:w.writerow({k:r.get(k) for k in cols})
 with (output/"p8_official_funding_month_provenance.csv").open("w",encoding="utf8",newline="") as f:
  cols=["symbol","month","record_count","official_url","zip_sha256","bytes"]
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
  for r in manifests:w.writerow({k:r.get(k) for k in cols})
 with (output/"p8_real_funding_cashflows.csv").open("w",encoding="utf8",newline="") as f:
  cols=["symbol","entry_utc","funding_utc","rate","5m_mark_open","remaining_fraction",
        "signed_funding_cashflow","same_bar_exit_uncertain"]
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
  for r in sim["trades"]:
   for e in r["funding_events"]:
    w.writerow({"symbol":r["symbol"],"entry_utc":r["entry_utc"],
                "funding_utc":silo.iso(e["t"]),"rate":e["rate"],
                "5m_mark_open":e["mark_open"],"remaining_fraction":e["remaining"],
                "signed_funding_cashflow":e["cashflow"],
                "same_bar_exit_uncertain":e["same_bar_exit_uncertain"]})
 s=archive["P8_full_funded_account"];b=archive["P2_baseline"]
 doc=["# Bit浪浪 P8｜官方历史资金费率实际计入原MD三分仓完整1369天账本","",
      "**这是经历史资金费率真实事件逐笔修改合约账户并重算资金等级的实验，仍不是实盘策略或完整真实强平模拟。**","",
      "| 指标 | 原P2冻结版（不含真实资金费率） | P8官方费率计入后 |","|---|---:|---:|",
      f"| 累计账户收益 | {b['total_return_pct']:+.4f}% | {s['return_pct']:+.4f}% |",
      f"| 逐日最大回撤 | {b['max_dd_daily_pct']:.4f}% | {s['total_max_dd_daily_pct']:.4f}% |",
      f"| Mark5分钟K最低价回撤估算 | {b['mark_low_dd_pct']:.4f}% | {s['observed_5m_mark_low_max_dd_pct']:.4f}% |",
      f"| 已实现模拟交易 | {b['closed_trades']}笔 | {s['closed_trades']}笔 |",
      f"| 期末账户总资本 | {b['final_total_wealth']:.9f} | {s['final_total_wealth']:.9f} |",
      f"| 资金阶梯级别 | 非本表 | {s['tier_at_end']} |",
      f"| 资金费率入账次数 | 0 | {s['official_funding_settlement_events']} |",
      f"| 资金费率已入账现金流（初始账户单位） | 0 | {s['official_funding_cashflow']:+.9f} |",
      "",
      "### 冻结对照证明","",
      f"- 原92笔同币、同进入与退出时间逐笔配对：**{archive['paired_trade_path_proof']['exact_same_fills']}**。",
      f"- 历史官方费率校验：**{archive['source_archive_verified_count']}个币种月**，不是用固定8小时假结算或零填数据。",
      "- 费用在持仓每个结算时间点扣/返至合约本金，随后影响盈亏补足、转出和资金翻倍阶梯；重新运行全部历史账户，而非影子费用简单相加。",
      f"- P7仅统计冻结原始持仓开仓至离场之前的380次结算；P8按5分钟bar先结算、再处理该bar退出，共计 {s['official_funding_settlement_events']} 次。其中若结算与出场同5分钟bar，事件发生的先后不可从OHLC复原，统计单独披露。",
      "- 资金费率以5分钟Mark开盘价代替官方毫秒时间点Mark；同时发生的止损或止盈一律按先结算资金费率处理，属保守顺序假设。",
      "",
      "### 逐年账户收益与年内最大回撤","",
      "| 年份 | 收益 | 年内回撤 |","|---|---:|---:|"]
 for y,d in archive["annual_returns"].items():
  doc.append(f"| {y} | {d['return_pct']:+.3f}% | {d['max_dd_within_year_pct']:.3f}% |")
 doc+=["","### 不能自动通过的风险门槛","",
       "- 尚未取得历史当时每个合约的上线/停牌/下架状态快照、真实MMR维持保证金档位、实际强平引擎或订单簿，故**不能称为全部实际成本+强平的最终模型**。",
       "- P7的0.5%/1%/2.5%只是维持保证金**压力测试假设**，不能据此证明交易所没有强平。",
       "- 已知历史2023—2026样本被多轮研究；P8不属于新时间区间独立验证，不能以收益上涨作为拟合依据。",
       "- P6用户已明确跳过人工标注，不使用不存在的人工标签验证形态。",
       "",
       "**研究状态：NO_LIVE。下一阶段需要历史合约可开仓状态、真实维持保证金档位及成交执行可得性证据，不能将本P8模拟作为生产保证。**"]
 (output/"p8_full_funded_account.md").write_text("\n".join(doc)+"\n",encoding="utf8")
 print("P8_FULL_FUNDED_ACCOUNT_ACCEPTED",s["total_days"],s["closed_trades"],s["return_pct"],
       "funding",s["official_funding_cashflow"],flush=True)

def main():
 a=argparse.ArgumentParser()
 a.add_argument("--p2",type=pathlib.Path,default=pathlib.Path("p2"))
 a.add_argument("--output",type=pathlib.Path,default=ROOT)
 arg=a.parse_args()
 universe=json.loads((arg.p2/"historical_pit_universe_v1.json").read_text(encoding="utf8"))
 base=json.loads((arg.p2/"historical_pit_silo_v2.json").read_text(encoding="utf8"))
 report,sim,manifests,_,_=simulate(universe,base,arg.p2)
 write(arg.output,report,sim,manifests)
if __name__=="__main__":main()
