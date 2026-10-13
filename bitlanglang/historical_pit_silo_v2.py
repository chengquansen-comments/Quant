#!/usr/bin/env python3
"""Bit浪浪 P2 capital-isolation ledger over historical point-in-time altcoin signals.

Original MD: split initial wealth into three equal sleeves. Deploy ONE fixed
futures sleeve at a time, cross margin on that isolated sleeve. After every
CLOSED trade sweep profits to the external reserve, or replenish a loss from
that reserve, keeping futures capital at its current tier target. Promote one
tier ONLY when total wealth doubles from the previous tier milestone.
The two reserve sleeves are NOT collateral or new trade notional.

All trading still uses historically reconstructed market top10 and 3 mandatory
leader selection gates. Stop = 5m low*(1-0.0075), Mark Price trigger; altcoin
leverage <= min(0.10/actual_entry_to_stop_distance,5). No 20d forced exit.
Missing mark data during an open position fails the entire backtest.

Financial costs are hypothetical, 20bp roundtrip on executed notional,
funding, bankruptcy and liquidation are NOT simulated.
"""
from __future__ import annotations
import collections,csv,datetime as dt,functools,json,math,pathlib
import historical_pit_continuous_v1 as base
import historical_pit_trade_v1 as trade
import altcoin_historical_v1 as old
ROOT=pathlib.Path(__file__).parent
SIDE_COST=base.PER_SIDE
STOP_BUDGET=.10
ALT_LEVERAGE_CAP=5.0
STOP_BUFFER=.0075
EPS=1e-9

def dayof(ts):return base.stamp_day(ts)
def iso(ts):return dt.datetime.fromtimestamp(ts/1000,dt.timezone.utc).isoformat()

def simulate(candidates,start,end,intra=old.intra,starting_capital=1.0, unique_event_on_execution=False, funding_events_for_day=None, additional_execution_cost_bps_per_side=0.0):
 if not math.isfinite(starting_capital) or starting_capital<=0:raise ValueError("positive starting capital required")
 if not math.isfinite(additional_execution_cost_bps_per_side) or not 0<=additional_execution_cost_bps_per_side<=100:
  raise ValueError("P9_EXCESS_EXECUTION_COST_BPS_OUT_OF_STRESS_RANGE")
 effective_side_cost=SIDE_COST+additional_execution_cost_bps_per_side/10000.
 target=starting_capital/3
 sleeve=target
 reserve=starting_capital-target
 tier=0
 current_milestone=starting_capital
 timeline={}
 ledger=[]
 closed=[]
 rejected=collections.Counter()
 filled_pullback_events=set() # Opt-in P4 ONLY; frozen P2 default remains identical.
 peek=starting_capital;worst5=0.;nobs=0
 locked_until=-1
 open_position=None
 stopped=False
 total_funding_cash=0.
 funding_settlements_count=0
 funding_same_bar_outcome_ambiguous=0

 def reconcile(where):
  total=sleeve+reserve
  if not all(math.isfinite(x) for x in (total,sleeve,reserve)):raise RuntimeError(f"BAD_LEDGER {where}")
  if sleeve < -EPS or reserve < -EPS:raise RuntimeError(f"NEGATIVE_WALLET {where}")
  return total

 def sample(t,mark_nav,mark_low=None):
  nonlocal peek,worst5,nobs
  if not math.isfinite(mark_nav) or mark_nav<=0:raise RuntimeError("INVALID_EQUITY")
  peak_before=peek
  if mark_low is not None:
   if not math.isfinite(mark_low):raise RuntimeError("INVALID_MARK_LOW")
   worst5=min(worst5,mark_low/max(peak_before,EPS)-1)
  peek=max(peek,mark_nav)
  worst5=min(worst5,mark_nav/peek-1)
  timeline[str(dayof(t))]=mark_nav
  nobs+=1

 def settle(t,symbol):
  """Conservation: transfer between wallets only, never create equity."""
  nonlocal target,sleeve,reserve,tier,current_milestone,stopped
  total_before=reconcile("pre-settle")
  if sleeve>target+EPS:
   amt=sleeve-target
   sleeve-=amt;reserve+=amt
   ledger.append({"ts":t,"time_utc":iso(t),"symbol":symbol,"type":"PROFIT_SWEEP_TO_RESERVE","amount":round(amt,10),
                  "target_tier":tier})
  elif sleeve<target-EPS:
   wanted=target-sleeve
   supplied=min(reserve,wanted)
   sleeve+=supplied;reserve-=supplied
   ledger.append({"ts":t,"time_utc":iso(t),"symbol":symbol,"type":"LOSS_REPLENISH_FROM_RESERVE","amount":round(supplied,10),
                  "target_tier":tier,"shortfall":round(max(0,wanted-supplied),10)})
   if supplied+EPS<wanted:
    stopped=True
    ledger.append({"ts":t,"time_utc":iso(t),"symbol":symbol,"type":"RESERVE_EXHAUSTED_STOP","amount":0})
  while not stopped and sleeve+reserve >= 2*current_milestone-EPS:
   current_milestone*=2
   tier+=1
   target*=2
   transfer=target-sleeve
   if reserve+EPS<transfer:raise RuntimeError("PROMOTION_RESERVE_SHORTFALL")
   sleeve+=transfer;reserve-=transfer
   ledger.append({"ts":t,"time_utc":iso(t),"symbol":symbol,"type":"CAPITAL_TIER_DOUBLED","amount":round(transfer,10),
                  "target_tier":tier,"new_target":round(target,10),
                  "total_wealth_threshold":round(current_milestone,10)})
  if abs(total_before-reconcile("post-settle"))>1e-7:
   raise RuntimeError("WALLET_TRANSFER_CREATED_OR_DESTROYED_MONEY")

 for item in sorted(candidates,key=lambda x:(x["entry"]["ts"],x["rank"],x["symbol"])):
  entry_ts=item["entry"]["ts"];day=dayof(entry_ts)
  if day<start or day>end:
   rejected["outside_study_days"]+=1;continue
  if stopped:
   rejected["insufficient_external_reserve"]+=1;continue
  if open_position is not None:
   rejected["prior_position_open_at_end"]+=1;continue
  if entry_ts<=locked_until:
   rejected["overlap_single_position"]+=1;continue
  event_id=item.get("pullback_event_id")
  if unique_event_on_execution and event_id and event_id in filled_pullback_events:
   rejected["P4_same_event_already_opened"]+=1;continue
  if unique_event_on_execution and event_id and item.get("pullback_episode_number",99)>2:
   raise RuntimeError("P4_THIRD_EPISODE_MUST_NOT_OPEN")
  s=item["symbol"]
  price=item["entry"]["entry"];sl=item["entry"]["stop"]
  tp1=item["tp1"];tp2=item["tp2"]
  if not all(math.isfinite(z) for z in (price,sl,tp1,tp2)):raise RuntimeError("NONFINITE_TRADE_RULE")
  if not(0<sl<price<tp1<tp2):raise RuntimeError("INVALID_TRADE_STOP_TARGET")
  distance=1-sl/price
  lev=min(STOP_BUDGET/distance,ALT_LEVERAGE_CAP)
  # Crucial: one FIXED sleeve target, not total NAV/3 on every trade.
  if abs(sleeve-target)>1e-7:
   raise RuntimeError("CONTRACT_SLEEVE_NOT_RESTORED")
  if not (lev>0 and lev<=5.0+EPS and lev*distance<=STOP_BUDGET+EPS):
   raise RuntimeError("DYNAMIC_LEVERAGE_VIOLATION")
  total_start=reconcile("entry")
  deployed=sleeve
  notional=deployed*lev
  entry_fee=notional*effective_side_cost
  if unique_event_on_execution and event_id:
   filled_pullback_events.add(event_id) # Only at actual execution, not on earlier unfilled daily signals.
  sleeve-=entry_fee
  gross_realized=0.
  fees=entry_fee
  funding_cash=0.
  funding_event_ledger=[]
  remaining=1.
  stop_now=sl
  hit_first=False
  legs=[]
  exit_ts=None
  lastmark=None
  cursor=day

  while cursor<=end:
   try: bars,marks=intra(s,cursor)
   except Exception as e:
    raise RuntimeError(f"FAIL_CLOSED_FUTURES_MARK_MISSING {s} {cursor}: {e}") from e
   if len(bars)!=288 or any(x["t"] not in marks for x in bars):
    raise RuntimeError(f"FAIL_CLOSED_FUTURES_MARK_INCOMPLETE {s} {cursor}")
   by_funding_bar=collections.defaultdict(list)
   if funding_events_for_day is not None:
    day_start=old.dayms(cursor)
    for e in funding_events_for_day(s,cursor):
     fts=int(e["t"]);rate=float(e["rate"])
     if not day_start<=fts<day_start+86400000 or not math.isfinite(rate) or abs(rate)>.20:
      raise RuntimeError(f"FUNDING_INVALID_OFFICIAL_EVENT {s} {cursor} {e}")
     by_funding_bar[fts//300000*300000].append((fts,rate))
    for ft,events in by_funding_bar.items():
     if len(events)>1:raise RuntimeError(f"FUNDING_TWO_SETTLEMENTS_SAME_5MIN_BAR {s} {cursor} {ft}")
   for bar in bars:
    k=bar["t"]
    if k<entry_ts:continue
    mk=marks[k]
    lastmark=mk["c"]
    if not all(math.isfinite(x) and x>0 for x in (bar["o"],bar["h"],mk["c"],mk["l"])):
     raise RuntimeError("BAD_5M_PRICE")
    # Opt-in P8: settlement occurs at the 5m-bar opening before this bar's
    # unknowable TP/stop intrabar sequence. This is a CONSERVATIVE choice;
    # exact settlement milliseconds may differ from the Mark-open proxy.
    if funding_events_for_day is not None:
     for ft,rate in by_funding_bar.get(k,()):
      if ft<=entry_ts:continue
      if not math.isfinite(mk["o"]) or mk["o"]<=0:
       raise RuntimeError("P8_FUNDING_MARK_OPEN_INVALID")
      payment=-notional*remaining*(mk["o"]/price)*rate
      sleeve+=payment
      funding_cash+=payment
      total_funding_cash+=payment
      funding_settlements_count+=1
      # A TP1 threshold already reached on a PRIOR candle is NOT a new
      # same-bar execution ambiguity: count only a genuinely active
      # stop/first TP/remaining TP2 possibility on the settlement candle.
      same_bar_exit_uncertain=(mk["l"]<=stop_now or
                               (not hit_first and bar["h"]>=tp1) or
                               (hit_first and bar["h"]>=tp2))
      funding_event_ledger.append({"t":ft,"rate":rate,"mark_open":mk["o"],
                                   "remaining":remaining,"cashflow":payment,
                                   "same_bar_exit_uncertain":same_bar_exit_uncertain})
      if same_bar_exit_uncertain:
       funding_same_bar_outcome_ambiguous+=1
    if mk["l"]<=stop_now:
     px=min(stop_now,bar["o"])
     frac=remaining
     realized=notional*frac*(px/price-1)
     fee=notional*frac*effective_side_cost
     sleeve+=realized-fee;gross_realized+=realized;fees+=fee
     legs.append({"ts":k,"reason":"MARK_STOP","fill":px,"fraction":frac})
     remaining=0;exit_ts=k
     sample(k,sleeve+reserve)
     break
    if not hit_first and bar["h"]>=tp1:
     realized=notional*.5*(tp1/price-1)
     fee=notional*.5*effective_side_cost
     sleeve+=realized-fee;gross_realized+=realized;fees+=fee
     legs.append({"ts":k,"reason":"TP1_HALF","fill":tp1,"fraction":.5})
     remaining=.5;hit_first=True;stop_now=price
     if mk["l"]<=price:
      fee=notional*.5*effective_side_cost
      sleeve-=fee;fees+=fee
      legs.append({"ts":k,"reason":"TP1_SAME_BAR_CONSERVATIVE_BREAKEVEN","fill":price,"fraction":.5})
      remaining=0;exit_ts=k
      sample(k,sleeve+reserve)
      break
    if hit_first and bar["h"]>=tp2:
     realized=notional*remaining*(tp2/price-1)
     fee=notional*remaining*effective_side_cost
     sleeve+=realized-fee;gross_realized+=realized;fees+=fee
     legs.append({"ts":k,"reason":"TP2_EXIT","fill":tp2,"fraction":remaining})
     remaining=0;exit_ts=k
     sample(k,sleeve+reserve)
     break
    mark_nav=sleeve+reserve+notional*remaining*(mk["c"]/price-1)
    low_nav=sleeve+reserve+notional*remaining*(mk["l"]/price-1)
    sample(k,mark_nav,low_nav)
   if exit_ts is not None:break
   cursor+=dt.timedelta(days=1)

  detail={"symbol":s,"historical_signal_day":item["day"],"admission_day":item.get("admission_day"),
          "entry_utc":iso(entry_ts),"entry_price":price,"initial_stop":sl,
          "stop_buffer_pct_from_5m_low":round((1-sl/item["entry"]["low"])*100,4),
          "stop_distance_pct_from_entry":round(distance*100,4),"leverage":round(lev,5),
          "leverage_max_allowed":min(STOP_BUDGET/distance,ALT_LEVERAGE_CAP),
          "sleeve_tier_at_entry":tier,"sleeve_target":round(target,10),
          "notional":round(notional,10),"total_wealth_before":round(total_start,10),
          "two_price_targets":[tp1,tp2],"legs":legs,
          "fees_and_slippage_assumed":round(fees,10)}
  if additional_execution_cost_bps_per_side:
   detail["P9_additional_execution_cost_bps_per_side"]=additional_execution_cost_bps_per_side
  if funding_events_for_day is not None:
   detail["funding_cashflow"]=round(funding_cash,10)
   detail["funding_settlements"]=len(funding_event_ledger)
   detail["funding_events"]=funding_event_ledger
  if unique_event_on_execution:
   detail["pullback_event_id"]=event_id
   detail["pullback_episode_number"]=item.get("pullback_episode_number")
  if exit_ts is None:
   if lastmark is None:raise RuntimeError("OPEN_POSITION_WITHOUT_MARK")
   open_position={**detail,"remaining":remaining,"mark_at_end":lastmark,
                  "unrealized_nav_at_end":sleeve+reserve+notional*remaining*(lastmark/price-1)}
  else:
   before_transfer=reconcile("close")
   settle(exit_ts,s)
   closed.append({**detail,"exit_utc":iso(exit_ts),
                  "trade_net_pnl":round(gross_realized-fees+funding_cash,10),
                  "total_wealth_after":round(reconcile("after_close"),10),
                  "reserve_after":round(reserve,10),"sleeve_after":round(sleeve,10),
                  "conservation_delta":round(reconcile("after_close")-total_start-(gross_realized-fees+funding_cash),10)})
   if abs(closed[-1]["conservation_delta"])>1e-7:
    raise RuntimeError("TRADE_CASH_CONSERVATION_FAILED")
   locked_until=exit_ts
   sample(exit_ts,sleeve+reserve)
   print("SILO_TRADE",s,detail["entry_utc"],"pnl",round(gross_realized-fees+funding_cash,8),
         "reserve",round(reserve,8),"tier",tier,flush=True)

 daily=[]
 today=starting_capital;high=starting_capital;min_dd=0
 for d in range((end-start).days+1):
  date=start+dt.timedelta(days=d)
  key=str(date)
  today=timeline.get(key,today)
  high=max(high,today)
  min_dd=min(min_dd,today/high-1)
  daily.append({"utc_date":key,"total_nav":round(today,10),
                "dd_pct":round(100*(today/high-1),5)})
 if open_position is not None and abs(daily[-1]["total_nav"]-open_position["unrealized_nav_at_end"])>1e-7:
  raise RuntimeError("OPEN_POSITION_LAST_NAV_MISMATCH")
 nav=daily[-1]["total_nav"]
 if open_position is None and abs(nav-reconcile("final"))>1e-7:
  raise RuntimeError("SILO_END_NAV_INCONSISTENT")
 summary={"study_start":str(start),"study_end":str(end),"total_days":len(daily),
          "initial_total_capital":starting_capital,
          "final_total_wealth":nav,"return_pct":round((nav/starting_capital-1)*100,4),
          "closed_trades":len(closed),"has_open_position":open_position is not None,
          "tier_at_end":tier,"fixed_sleeve_target_at_end":round(target,10),
          "sleeve_after":round(sleeve,10),"external_reserve_after":round(reserve,10),
          "transfer_events":len(ledger),
          "contract_collateral_always_one_fixed_tier":True,
          "total_max_dd_daily_pct":round(min_dd*100,4),
          "observed_5m_mark_low_max_dd_pct":round(worst5*100,4),
          "mark_samples":nobs,"reserve_exhausted":stopped,
          "rejections":dict(rejected)}
 if unique_event_on_execution:summary["unique_pullback_events_actually_opened"]=len(filled_pullback_events)
 if additional_execution_cost_bps_per_side:
  summary["P9_additional_execution_cost_bps_per_side"]=additional_execution_cost_bps_per_side
  summary["P9_scenario_extra_execution_cost_not_verified_actual"]=True
 if funding_events_for_day is not None:
  summary["official_funding_cashflow"]=round(total_funding_cash,10)
  summary["official_funding_settlement_events"]=funding_settlements_count
  summary["funding_same_bar_intrabar_exit_order_uncertain"]=funding_same_bar_outcome_ambiguous
  summary["funding_mutated_real_sleeve_reserve_and_tier"]=True
 return {"summary":summary,"daily_nav":daily,"trades":closed,
         "wallet_transfers":ledger,"open_position":open_position}

def run():
 doc=json.loads((ROOT/"historical_pit_universe_v1.json").read_text(encoding="utf8"))
 if doc.get("status")!="HISTORICAL_UNIVERSE_RECONSTRUCTED":
  raise RuntimeError("MISSING_VERIFIED_HISTORICAL_UNIVERSE")
 start,end=base.schedule(doc)
 load_daily=functools.lru_cache(maxsize=256)(trade.cache_daily)
 sig,counts=trade.eligible_signals(doc,loads=load_daily)
 candidates,rejected=trade.scan_entries(sig)
 print("SILO_RESEARCH_SIGNALS",len(sig),"real_5m_candidates",len(candidates),flush=True)
 result=simulate(candidates,start,end)
 report={"version":"P2-bitlanglang-original-md-fixed-silo-v1",
         "status":"RESEARCH_ONLY_NO_LIVE_APPROVAL",
         "period_dates":[str(start),str(end)],
         "historical_symbol_inventory":doc["observed_historical_symbols_inventory_count"],
         "original_daily_top10_and_3_hard_gates":True,
         "watchlist_candidates":dict(counts),"five_minute_gate_failures":dict(rejected),
         "execution":{"original_md_fixed_single_sleeve":True,
                      "external_two_sleeves_never_deployed":True,
                      "profits_swept_and_losses_replenished":True,
                      "capital_tier_doubles_only_at_total_wealth_threshold":True,
                      "dynamic_leverage_rule":"min(0.10/actual entry-to-stop fraction,5x)",
                      "mark_price_stop_trigger":True,"fixed_timeout_exit_days":None,
                      "assumed_total_roundtrip_cost_bps":SIDE_COST*20000,
                      "funding_included":False,"liquidation_model_included":False,
                      **result["summary"]},
         "open_position":result["open_position"],
         "risks":["Not a full reproduction of discretionary original MD entry and exit rules",
                  "Ranking approximates rolling 24h ticker with UTC daily close-to-close price",
                  "No futures funding, initial/maintenance margin liquidation, bid-ask or real execution impact",
                  "Wallet transfers modeled as frictionless and instantaneous after each closed trade",
                  "Silo isolation limits collateral exposure only if exchange accounts are genuinely segregated",
                  "Holding across sampled historical period boundaries; no time exit added"]}
 (ROOT/"historical_pit_silo_v2.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
 fields=["symbol","historical_signal_day","admission_day","entry_utc","entry_price",
         "initial_stop","stop_buffer_pct_from_5m_low","stop_distance_pct_from_entry",
         "leverage","sleeve_tier_at_entry","sleeve_target","notional","total_wealth_before",
         "exit_utc","trade_net_pnl","total_wealth_after","sleeve_after","reserve_after",
         "conservation_delta"]
 with (ROOT/"historical_pit_silo_v2_trades.csv").open("w",encoding="utf8",newline="") as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
  for x in result["trades"]:w.writerow({k:x.get(k) for k in fields})
 with (ROOT/"historical_pit_silo_v2_transfers.csv").open("w",encoding="utf8",newline="") as f:
  cols=["time_utc","symbol","type","amount","target_tier","new_target","total_wealth_threshold","shortfall"]
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
  for x in result["wallet_transfers"]:w.writerow({k:x.get(k) for k in cols})
 with (ROOT/"historical_pit_silo_v2_nav.csv").open("w",encoding="utf8",newline="") as f:
  cols=["utc_date","total_nav","dd_pct"]
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(result["daily_nav"])
 s=result["summary"]
 lines=["# Bit浪浪历史回测 P2｜原始MD三分隔离资金账本","",
        "**收益为真实归档驱动的研究模拟，规则中仍有量化代理，绝非原交易员历史实盘业绩。**","",
        f"完整UTC历史区间：{start}—{end}，{s['total_days']}天；合约账户固定初始资本1/3，另2/3隔离，合约保证金不按总资产连续复利。",
        "盈利后转出至外部储备；亏损后从外部补足固定单份；总资产达到上一档两倍才整体升级单份资本。",
        "止损：5分钟确认拐点低点下方0.75%（属于原文0.5%-1%范围的工程默认值），Mark Price触发；山寨杠杆=min(10%/入场至止损距离,5倍)。",
        "手续费和滑点往返按名义金额20bp，未计资金费率或强平；无20日强制退出。",
        "",
        "| 指标 | 结果 |","|---|---:|",
        f"| 交易完成笔数 | {s['closed_trades']} |",
        f"| 总权益收益 | {s['return_pct']:+.3f}% |",
        f"| 每日总权益最大回撤 | {s['total_max_dd_daily_pct']:.3f}% |",
        f"| 已观察5分钟标记低点估算最大回撤 | {s['observed_5m_mark_low_max_dd_pct']:.3f}% |",
        f"| 合约单份末级本金 | {s['fixed_sleeve_target_at_end']:.8f} |",
        f"| 外部两份及累计盈亏储备余额 | {s['external_reserve_after']:.8f} |",
        f"| 提盈/补损/阶梯转账事件 | {s['transfer_events']} |",
        f"| 阶梯级别 | {s['tier_at_end']} |",
        f"| 期末未平仓 | {'是' if s['has_open_position'] else '否'} |",
        "",
        "## 原文与工程设定区分","",
        "- **原MD**：三份资金隔离；合约单份全仓使用；亏补盈提；总资金翻倍提升单份规模；山寨最高5倍；动态止损距离风险预算10%；mark止损。",
        "- **回测补充**：止损缓冲固定0.75%、成本20bp、转账即时且无费用；历史观察池30天失效等为研究代理。",
        "- **缺失**：真实资金费率、保证金清算、盘口成交影响和交易所合约存续状态。",
        "- 不承诺极端风险下三分隔离能严格锁死损失；交易所追缴/账户关联可能破坏隔离假设。"]
 (ROOT/"historical_pit_silo_v2.md").write_text("\n".join(lines)+"\n",encoding="utf8")
 print("P2_SILO_ACCEPTED",s["total_days"],s["closed_trades"],s["return_pct"],"tiers",s["tier_at_end"],flush=True)

if __name__=="__main__":run()
