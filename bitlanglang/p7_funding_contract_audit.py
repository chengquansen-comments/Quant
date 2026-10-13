#!/usr/bin/env python3
"""Bit浪浪 P7: funding settlement & contract-existence RISK EVIDENCE (read-only).

No human annotations or subjective BUY2 labeling. Strictly replay the frozen
2023-01-01--2026-09-30 P2 92 fills at identical symbols/times/prices/profits
and ONE-third isolated wallet, then read Binance Vision USD-M monthly funding
rates and already-replayed 5m trade/mark tapes for those 92 historical trades.

Funding cash is a SHADOW post-trade accounting adjustment on frozen P2 sizes,
NOT a fully funded account re-simulation. Never call P2_return + funding the
funded strategy ROI; funding changes later tier/size and perhaps liquidations.

A historical candle's existence/zero-volume check does NOT independently
prove a contract was TRADING then; delisted futures can have archived klines
and funding beyond official announced settlement. Maintenance-margin rates
0.5%,1%,2.5% are declared sensitivity assumptions, NOT historical Binance
brackets; breach at 5m Mark low is possible stress, not proven liquidation.
"""
from __future__ import annotations
import argparse,collections,csv,datetime as dt,functools,hashlib,io,json,math,os,pathlib,time,urllib.request,urllib.error,zipfile
from concurrent.futures import ThreadPoolExecutor,as_completed
import altcoin_historical_v1 as old
import historical_pit_trade_v1 as tr
import historical_pit_silo_v2 as silo
import historical_pit_continuous_v1 as continuous

CACHE=pathlib.Path(__file__).parent/".cache_p7_funding"
MS5=300000
MMRS=(.005,.01,.025)
MAX_RATE_ABS=.20
FUNDING_DOMAIN="https://data.binance.vision/data/futures/um/monthly/fundingRate"
USER_AGENT={"User-Agent":"Mozilla/5.0 Bitlanglang research audit"}
RETRY=3

def utc_iso(t):
 return dt.datetime.fromtimestamp(t/1000,dt.timezone.utc).isoformat()
def months_between(first,last):
 a=dt.datetime.fromtimestamp(first/1000,dt.timezone.utc).date()
 b=dt.datetime.fromtimestamp(last/1000,dt.timezone.utc).date()
 return list(old.months(a,b))
def parse_funding_zip(raw,symbol,ym):
 try:
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   names=[n for n in z.namelist() if n.endswith(".csv") and not n.startswith("__MACOSX")]
   if len(names)!=1:raise RuntimeError("P7_FUNDING_CSV_NOT_UNIQUE")
   with z.open(names[0]) as f:
    stream=io.TextIOWrapper(f,encoding="utf-8-sig",newline="")
    reader=csv.DictReader(stream)
    fields=set((reader.fieldnames or []))
    ts_col=next((x for x in ("calc_time","fundingTime") if x in fields),None)
    rate_col=next((x for x in ("last_funding_rate","funding_rate","fundingRate") if x in fields),None)
    if not ts_col or not rate_col:
     raise RuntimeError(f"P7_UNKNOWN_OFFICIAL_FUNDING_SCHEMA {reader.fieldnames}")
    seen={};rows=[]
    for row in reader:
     if not row.get(ts_col) or not row.get(rate_col):
      raise RuntimeError("P7_MISSING_FUNDING_VALUE")
     ts=int(row[ts_col])
     if ts>10**14:ts//=1000
     rate=float(row[rate_col])
     if ts<10**12 or not math.isfinite(rate) or abs(rate)>MAX_RATE_ABS:
      raise RuntimeError("P7_IMPLAUSIBLE_FUNDING_ROW")
     date=dt.datetime.fromtimestamp(ts/1000,dt.timezone.utc)
     if (date.year,date.month)!=ym:
      raise RuntimeError(f"P7_FUNDING_TIMESTAMP_WRONG_MONTH {symbol} {ym} {date}")
     if ts in seen:
      if seen[ts]!=rate:raise RuntimeError("P7_DUPLICATE_CONFLICTING_SETTLEMENT")
      continue
     seen[ts]=rate
     interval=row.get("funding_interval_hours")
     if interval not in (None,""):
      iv=float(interval)
      if not 0<iv<=24:raise RuntimeError("P7_INVALID_FUNDING_INTERVAL")
     rows.append({"t":ts,"rate":rate,"symbol":symbol,"archive_month":f"{ym[0]}-{ym[1]:02d}"})
  rows.sort(key=lambda e:e["t"])
  if not rows:raise RuntimeError("P7_EMPTY_EXISTING_FUNDING_ARCHIVE")
  return rows
 except zipfile.BadZipFile as e:raise RuntimeError("P7_INVALID_OFFICIAL_ZIP") from e

def funding_url(sym,y,m):
 return f"{FUNDING_DOMAIN}/{sym}/{sym}-fundingRate-{y}-{m:02d}.zip"
def load_funding_month(sym,y,m):
 CACHE.mkdir(parents=True,exist_ok=True)
 target=CACHE/f"{sym}-{y}-{m:02d}.zip"
 url=funding_url(sym,y,m)
 if target.is_file():
  raw=target.read_bytes()
 else:
  error=None
  for attempt in range(RETRY):
   try:
    req=urllib.request.Request(url,headers=USER_AGENT)
    with urllib.request.urlopen(req,timeout=35) as response:raw=response.read()
    break
   except urllib.error.HTTPError as ex:
    if ex.code in (403,404):
     raise RuntimeError(f"P7_FUNDING_CONTRACT_MONTH_UNAVAILABLE {sym} {y}-{m:02d} HTTP{ex.code}") from ex
    error=ex
   except (urllib.error.URLError,TimeoutError,OSError) as ex:error=ex
   time.sleep(1+attempt*2)
  else:raise RuntimeError(f"P7_FUNDING_MONTH_DOWNLOAD_UNVERIFIED {sym} {y}-{m:02d} {error}")
 rows=parse_funding_zip(raw,sym,(y,m))
 if not target.is_file():target.write_bytes(raw)
 return rows,{"symbol":sym,"month":f"{y}-{m:02d}","record_count":len(rows),
             "official_url":url,"zip_sha256":hashlib.sha256(raw).hexdigest(),
             "bytes":len(raw)}

def trade_funding_windows(trades):
 months=set()
 for t in trades:
  start=dt.datetime.fromisoformat(t["entry_utc"])
  end=dt.datetime.fromisoformat(t["exit_utc"])
  if start>end:raise RuntimeError("P7_INVALID_HOLDING_ORDER")
  if start==end:continue # Same-5m-bar stop: no funding interval; still a real frozen trade.
  for y,m in months_between(int(start.timestamp()*1000),int(end.timestamp()*1000)):
   months.add((t["symbol"],y,m))
 return sorted(months)

def fetch_rates(trades,loader=load_funding_month,max_workers=10):
 wanted=trade_funding_windows(trades)
 records={};provenance=[];failures=[]
 with ThreadPoolExecutor(max_workers=max_workers) as ex:
  jobs={ex.submit(loader,*s):s for s in wanted}
  for job in as_completed(jobs):
   key=jobs[job]
   try:
    rows,source=job.result()
    records[key]=rows
    provenance.append(source)
   except Exception as exc:failures.append({"key":key,"error":str(exc)})
 if failures:
  raise RuntimeError(f"P7_FUNDING_COVERAGE_NOT_PROVEN {len(failures)} missing={failures[:12]}")
 return records,sorted(provenance,key=lambda x:(x["symbol"],x["month"]))

def settlements_in_trade(trade,records):
 entry=int(dt.datetime.fromisoformat(trade["entry_utc"]).timestamp()*1000)
 exit_time=int(dt.datetime.fromisoformat(trade["exit_utc"]).timestamp()*1000)
 if exit_time==entry:return [] # Frozen P2 includes one real immediate 5m stop.
 found={}
 for y,m in months_between(entry,exit_time):
  key=(trade["symbol"],y,m)
  if key not in records:raise RuntimeError(f"P7_MISSING_FUNDING_ARCHIVE {key}")
  for row in records[key]:
   ts=row["t"]
   if entry<ts<exit_time:
    if ts in found:raise RuntimeError("P7_DUPLICATE_ACROSS_MONTHS")
    found[ts]=row
 # Use actual listed settlement timestamps, not an assumed fixed 8-hour grid.
 ev=sorted(found.values(),key=lambda x:x["t"])
 if (exit_time-entry)>=24*3600*1000 and not ev:
  raise RuntimeError("P7_DAYLONG_POSITION_WITH_NO_FUNDING_SETTLEMENT")
 return ev

def remaining_before_5m(trade,ts):
 rem=1.
 for leg in trade["legs"]:
  if leg["ts"]<ts:rem-=leg["fraction"]
 if not (-1e-9<=rem<=1+1e-9):raise RuntimeError("P7_BAD_HISTORICAL_LEG_FRACTIONS")
 return max(0.,rem)

def funding_for_trade(trade,events,mark_at):
 qty=float(trade["notional"])/float(trade["entry_price"])
 if not qty>0:raise RuntimeError("P7_INVALID_POSITION_QUANTITY")
 ledger=[];gross=0.
 entry=int(dt.datetime.fromisoformat(trade["entry_utc"]).timestamp()*1000)
 exit_time=int(dt.datetime.fromisoformat(trade["exit_utc"]).timestamp()*1000)
 for e in events:
  ts=e["t"];rate=e["rate"]
  if not entry<ts<exit_time:raise RuntimeError("P7_FUNDING_OUTSIDE_OPEN_POSITION")
  # Same 5m bar as a TP/stop is inherently intrabar-ambiguous.
  # Use fraction BEFORE same-bar legs; label such events as uncertain.
  row=ts//MS5*MS5
  rem=remaining_before_5m(trade,row)
  if not rem:raise RuntimeError("P7_FUNDING_NO_LIVE_CONTRACT")
  mp=mark_at(trade["symbol"],ts)
  if not math.isfinite(mp) or mp<=0:raise RuntimeError("P7_MARK_AT_FUNDING_MISSING")
  payment=-qty*rem*mp*rate    # long pays positive funding, receives negative
  if not math.isfinite(payment):raise RuntimeError("P7_NONFINITE_FUNDING")
  ambiguous=any(l["ts"]==row for l in trade["legs"])
  ledger.append({"symbol":trade["symbol"],"entry_utc":trade["entry_utc"],
                 "settlement_utc":utc_iso(ts),"settlement_ms":ts,
                 "rate":rate,"mark_5m_open_approx":mp,
                 "open_fraction_before_bar":round(rem,8),
                 "cashflow_starting_wealth":round(payment,10),
                 "same_bar_exit_order_ambiguous":ambiguous,
                 "source_archive":e["archive_month"]})
  gross+=payment
 return ledger,gross

def market_access_tape_and_buffer(trade,intraday=old.intra,mmrs=MMRS):
 """Objectively check actual Binance trade/mark 5m bars; assess shadow buffer.

 On exit bar the mark candle low may occur AFTER stop/TP fill. Count potential
 breaches, never assert exchange necessarily liquidated the trader.
 """
 entry=int(dt.datetime.fromisoformat(trade["entry_utc"]).timestamp()*1000)
 exit_=int(dt.datetime.fromisoformat(trade["exit_utc"]).timestamp()*1000)
 margin=trade["sleeve_target"];n=trade["notional"];px=trade["entry_price"]
 if entry>exit_:raise RuntimeError("P7_INVALID_TRADE_DURATION")
 exit_price_legs=sorted(trade["legs"],key=lambda x:x["ts"])
 fees=n*silo.SIDE_COST
 out={"five_min_bars_with_open_position":0,"zero_volume_bars":0,
      "longest_zero_volume_streak":0,"first_entry_bar_volume":None,
      "lowest_mark_vs_initial_stop_pct":None,"potential_margin_breaches":{str(m):0 for m in mmrs},
      "lowest_equity_minus_maintenance":{str(m):None for m in mmrs},
      "last_5m_timestamp":None,"exact_historical_contract_trading_status_verified":False}
 zero=0;low_stop=None
 day=dt.datetime.fromtimestamp(entry/1000,dt.timezone.utc).date()
 last=dt.datetime.fromtimestamp(exit_/1000,dt.timezone.utc).date()
 while day<=last:
  bars,marks=intraday(trade["symbol"],day)
  if len(bars)!=288 or any(x["t"] not in marks for x in bars):
   raise RuntimeError("P7_CONTRACT_HISTORICAL_TAPE_GAPPED")
  for bar in bars:
   k=bar["t"]
   if k<entry or k>exit_:continue
   v=bar["v"]
   if not math.isfinite(v) or v<0:raise RuntimeError("P7_TRADE_VOLUME_INVALID")
   if out["first_entry_bar_volume"] is None:out["first_entry_bar_volume"]=v
   out["five_min_bars_with_open_position"]+=1
   out["last_5m_timestamp"]=utc_iso(k)
   if v==0:
    out["zero_volume_bars"]+=1
    zero+=1;out["longest_zero_volume_streak"]=max(zero,out["longest_zero_volume_streak"])
   else:zero=0
   rem=remaining_before_5m(trade,k)
   if rem<=0:continue
   mk=marks[k]
   low=mk["l"]
   if not 0<low<=mk["h"]:raise RuntimeError("P7_MARK_PRICE_INVALID")
   low_stop=min(low_stop if low_stop is not None else float("inf"),low/trade["initial_stop"]-1)
   realized=0
   for leg in exit_price_legs:
    if leg["ts"]<k:
     frac=leg["fraction"]
     realized+=n*frac*(leg["fill"]/px-1)-n*frac*silo.SIDE_COST
   sleeve=margin-fees+realized
   unrealized=n*rem*(low/px-1)
   equity=sleeve+unrealized
   maintained=n*rem*(low/px)
   for m in mmrs:
    buf=equity-m*maintained
    tag=str(m)
    val=out["lowest_equity_minus_maintenance"][tag]
    out["lowest_equity_minus_maintenance"][tag]=round(min(val if val is not None else buf,buf),10)
    if buf<=0:out["potential_margin_breaches"][tag]+=1
  day+=dt.timedelta(days=1)
 out["lowest_mark_vs_initial_stop_pct"]=round(100*low_stop,5) if low_stop is not None else None
 if out["five_min_bars_with_open_position"]<=0:raise RuntimeError("P7_EMPTY_HISTORICAL_FUTURES_POSITION_TAPE")
 out["zero_volume_ratio"]=round(out["zero_volume_bars"]/out["five_min_bars_with_open_position"],6)
 return out

def replay_exact_P2(doc,p2,source):
 start,end=continuous.schedule(doc)
 if p2["execution"]["closed_trades"]!=92 or abs(p2["execution"]["return_pct"]-62.0086)>1e-4:
  raise RuntimeError("P7_FROZEN_P2_BASELINE_MISMATCH")
 load=functools.lru_cache(maxsize=256)(tr.cache_daily)
 signals,counts=tr.eligible_signals(doc,loads=load)
 entries,rejections=tr.scan_entries(signals)
 x=silo.simulate(entries,start,end)
 if x["summary"]["closed_trades"]!=92 or abs(x["summary"]["return_pct"]-p2["execution"]["return_pct"])>1e-6:
  raise RuntimeError("P7_REPLAY_NOT_IDENTICAL_TO_FROZEN_P2")
 with (source/"historical_pit_silo_v2_trades.csv").open(encoding="utf8",newline="") as f:
  archived=list(csv.DictReader(f))
 if len(archived)!=len(x["trades"]):raise RuntimeError("P7_NOT_ALL_FROZEN_TRADES_REPLAYED")
 for a,b in zip(archived,x["trades"]):
  if a["symbol"]!=b["symbol"] or a["entry_utc"]!=b["entry_utc"] or a["exit_utc"]!=b["exit_utc"]:
   raise RuntimeError("P7_TRADE_INSTANTS_DIFFER_FROM_FROZEN_P2")
  if abs(float(a["trade_net_pnl"])-b["trade_net_pnl"])>1e-8:
   raise RuntimeError("P7_P2_REALIZED_PNL_CHANGED")
 return x,counts,rejections

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--p2",type=pathlib.Path,default=pathlib.Path("p2"))
 ap.add_argument("--output",type=pathlib.Path,default=pathlib.Path("bitlanglang"))
 ap.add_argument("--workers",type=int,default=10)
 args=ap.parse_args()
 doc=json.loads((args.p2/"historical_pit_universe_v1.json").read_text(encoding="utf8"))
 p2=json.loads((args.p2/"historical_pit_silo_v2.json").read_text(encoding="utf8"))
 print("P7_REPLAY_FROZEN_P2_START",flush=True)
 sim,selection,rejected=replay_exact_P2(doc,p2,args.p2)
 trades=sim["trades"]
 print("P7_FROZEN_P2_MATCHED",len(trades),sim["summary"]["return_pct"],flush=True)
 fund,archives=fetch_rates(trades,max_workers=args.workers)
 print("P7_OFFICIAL_FUNDING_MONTHS_VERIFIED",len(archives),flush=True)
 tape=functools.lru_cache(maxsize=60)(old.intra)
 def mark_at(sym,t):
  date=dt.datetime.fromtimestamp(t/1000,dt.timezone.utc).date()
  _,marks=tape(sym,date)
  floor=t//MS5*MS5
  b=marks.get(floor)
  if b is None:raise RuntimeError(f"P7_FUNDING_MARK_5M_BAR_ABSENT {sym} {utc_iso(t)}")
  return b["o"]
 out_trades=[];out_events=[];byyear=collections.defaultdict(float)
 fund_sum=0.;total_low=collections.Counter()
 for i,t in enumerate(trades,1):
  settlements=settlements_in_trade(t,fund)
  events,paid=funding_for_trade(t,settlements,mark_at)
  risk=market_access_tape_and_buffer(t,intraday=tape)
  out_events.extend(events)
  fund_sum+=paid
  byyear[t["entry_utc"][:4]]+=paid
  for key,value in risk["potential_margin_breaches"].items():
   if value:total_low[key]+=1
  out_trades.append({"symbol":t["symbol"],"entry_utc":t["entry_utc"],
                     "exit_utc":t["exit_utc"],"duration_hours":
                      round((dt.datetime.fromisoformat(t["exit_utc"])-dt.datetime.fromisoformat(t["entry_utc"])).total_seconds()/3600,4),
                     "P2_locked_entry_notional":t["notional"],
                     "P2_locked_trade_pnl_before_funding":t["trade_net_pnl"],
                     "funding_cashflow_shadow":round(paid,10),"funding_settlements":len(events),
                     "funding_event_same_bar_order_unclear":sum(x["same_bar_exit_order_ambiguous"] for x in events),
                     **risk})
  if i%20==0:print("P7_RISK_TRADED",i,flush=True)
 res={"version":"P7_historical_funding_contract_tape_audit_v1",
      "status":"RESEARCH_AUDIT_ONLY_HUMAN_LABELS_SKIPPED",
      "P6_annotation_requirement":"SKIPPED_AS_REQUESTED_NOT_MACHINE_REPLACED",
      "source":{"frozen_P2_run":38317241605,
                "date_range":doc["study_dates"],
                "source_funding":"official data.binance.vision futures/um/monthly/fundingRate",
                "source_trades_mark":"official Binance USD-M monthly 5m klines+markPriceKlines"},
      "P2_replay":{"trades":len(trades),"unchanged_total_return_pct":sim["summary"]["return_pct"],
                   "unchanged_daily_drawdown_pct":sim["summary"]["total_max_dd_daily_pct"],
                   "unchanged_wallet_conservation":all(abs(t["conservation_delta"])<=1e-7 for t in trades)},
      "funding_shadow":{"verified_symbol_months":len(archives),
                        "actual_settlement_events_during_frozen_trades":len(out_events),
                        "gross_signed_funding_cashflow_frozen_notional":round(fund_sum,10),
                        "mechanical_cashflow_vs_initial_equity_pct_pts":round(100*fund_sum,5),
                        "by_trade_entry_year_signed_cashflow":{k:round(v,10) for k,v in sorted(byyear.items())},
                        "same_5m_bar_settlement_and_trade_leg_ambiguous":sum(x["same_bar_exit_order_ambiguous"] for x in out_events),
                        "real_funded_full_account_return_not_computed":True,
                        "no_recalculation_of_subsequent_wallet_tier_or_contract_sizes":True},
      "market_evidence":{"closed_positions_audited":len(out_trades),
                         "entry_bars_with_zero_traded_volume":sum(x["first_entry_bar_volume"]==0 for x in out_trades),
                         "positions_with_any_zero_volume_candles":sum(x["zero_volume_bars"]>0 for x in out_trades),
                         "potential_margin_breach_positions_for_hypothetical_MMR":dict(total_low),
                         "maintenance_margin_sensitivity_rates":list(MMRS),
                         "exact_historical_TRADING_contract_status_verified":False,
                         "risk_intrabar_mark_low_does_not_imply_proven_liquidation":True},
      "limitations":[
        "Funding settlements and rates are official dated records, but nominal payment uses the 5m mark OPEN as a proxy for exact mark at millisecond of settlement",
        "Costs shadowed on frozen P2 position sizes; genuine funding-aware wallet re-simulation may change capital tier, stop path, and subsequent sizes",
        "Post-delisting or suspended contract archives can contain carried-forward prices or funding; 5m volume evidence does NOT reconstruct contemporaneous exchangeInfo status",
        "Hypothetical margin thresholds 0.5%,1%,2.5% are sensitivity bands, not original contract leverage brackets",
        "Intrabar 5m Mark low might happen before or after stop execution; possible breaches do not prove real exchange liquidations",
        "No orderbook taker impact, no historical liquidation maintenance bracket table and no exact exchange fee tiers",
        "2023-2026 already researched; no unseen forward holdout; no modification of original strategy gate, leverages or returns"
       ]}
 args.output.mkdir(parents=True,exist_ok=True)
 (args.output/"p7_funding_contract_audit.json").write_text(json.dumps(res,ensure_ascii=False,indent=2),encoding="utf8")
 with (args.output/"p7_funding_settlements.csv").open("w",newline="",encoding="utf8") as f:
  cols=["symbol","entry_utc","settlement_utc","settlement_ms","rate","mark_5m_open_approx","open_fraction_before_bar","cashflow_starting_wealth","same_bar_exit_order_ambiguous","source_archive"]
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
  for e in out_events:w.writerow({c:e.get(c) for c in cols})
 with (args.output/"p7_trade_funding_and_risk.csv").open("w",newline="",encoding="utf8") as f:
  cols=["symbol","entry_utc","exit_utc","duration_hours","P2_locked_entry_notional","P2_locked_trade_pnl_before_funding","funding_cashflow_shadow","funding_settlements","funding_event_same_bar_order_unclear","five_min_bars_with_open_position","zero_volume_bars","zero_volume_ratio","longest_zero_volume_streak","first_entry_bar_volume","lowest_mark_vs_initial_stop_pct","potential_margin_breaches","lowest_equity_minus_maintenance"]
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
  for t in out_trades:w.writerow({c:json.dumps(t[c],ensure_ascii=False) if c in ("potential_margin_breaches","lowest_equity_minus_maintenance") else t.get(c) for c in cols})
 with (args.output/"p7_official_funding_archive_manifest.csv").open("w",newline="",encoding="utf8") as f:
  cols=["symbol","month","record_count","official_url","zip_sha256","bytes"]
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
  for a in archives:w.writerow({k:a.get(k) for k in cols})
 md=["# Bit浪浪P7｜跳过人工标注后的历史资金费率/合约成交与维持保证金风险审计","",
     "**只做冻结P2真实交易路径的融资及风险证据审计；不是包含资金费率的正式全账户净值回测。**","",
     "P6双人形态人工标注依用户要求跳过，人工正确率没有测量，不能伪造。P7没有改变P2历史当时选币、3项硬门槛代理、止损、杠杆、三分资金账本和交易次数。",
     "",
     "| 指标 | 可核实结果 |","|---|---:|",
     f"| 冻结P2配对回放交易 | {len(trades)}笔 |",
     f"| 冻结P2累计收益（**未扣真实资金费率**） | {sim['summary']['return_pct']:+.4f}% |",
     f"| 官方资金费率币种月归档 | {len(archives)}份 |",
     f"| 原持仓覆盖真实资金费率结算记录 | {len(out_events)}次 |",
     f"| 原冻结手数影子资金费率现金流（初始账户单位） | {fund_sum:+.6f} |",
     f"| 单纯影子现金流占初始资金 | {100*fund_sum:+.4f}% |",
     f"| 有历史5m零成交量K线的已成交持仓 | {sum(x['zero_volume_bars']>0 for x in out_trades)}笔 |",
     f"| 开仓时5m成交量为0的交易 | {sum(x['first_entry_bar_volume']==0 for x in out_trades)}笔 |"]
 for m in MMRS:md.append(f"| 假定维持保证金率 {m*100:.1f}%：Mark 5m最低价可能穿透所需保证金的持仓 | {total_low.get(str(m),0)}笔 |")
 md+=["","## 定义和局限","",
      "- 正资金费率时永续合约多头通常支付资金费用，负费率时通常收取；影子金额以**冻结P2原开仓数量 × 持仓剩余比例 × 结算时5分钟Mark开盘价近似 × 当时官方资金费率**计算。",
      "- 账户总权益若真的扣掉这些费用，后续阶梯仓位和跨月资金余额可能不同；因此**不得用旧P2收益直接加影子资金费率来冒充正式新收益**。",
      "- 资金费率记录按官方时间戳而非假定每8小时固定一次；不可得的数据报错，绝不拿0费率替代缺口。",
      "- 现货和合约月度文件可能含有退市后的延续记录。历史当时能否开仓的exchangeInfo状态/公告需另证实，当前任何合约上市证明仅为真实5m成交/Mark存在的必要非充分条件。",
      "- 历史维持保证金档位未取得，0.5%、1%、2.5%仅是压力测试假设；5分钟bar的Mark最低价可能发生在已触发止损之后，不表示已证实强平。",
      "- 仍不涵盖盘口冲击、真正资金费率改变资金账本后的序列效应、交易所强平费用、余额跨账户划转执行差异。",
      "",
      "## 下一严格闭环",
      "保留P2冻结对照；补齐历史当时合约可交易状态与维护保证金档位后，才做真正含资金费率/强平的单账户逐5分钟重跑。所有升级仍为NO_LIVE。"]
 (args.output/"p7_funding_contract_audit.md").write_text("\n".join(md)+"\n",encoding="utf8")
 print("P7_OFFICIAL_FUNDING_RISK_AUDIT_ACCEPTED",len(trades),
       len(archives),len(out_events),round(fund_sum,8),flush=True)
if __name__=="__main__":main()
