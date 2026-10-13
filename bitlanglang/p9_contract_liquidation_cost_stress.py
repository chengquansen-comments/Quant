#!/usr/bin/env python3
"""P9 objective historical Binance USD-M contract listing evidence & stress replay.

FROZEN 92 real-as-of P2 trading decisions and fully funded P8 wallet
(2023-01-01--2026-09-30). P9 NEVER selects coins via current listed symbols.

Data provenance:
 - Official Binance Data Vision S3 historical USD-M 5m archive inventory:
   earliest available monthly archive for *each historical contract*, including
   delisted symbols. Also validate nonzero actual 5m trade volume + mark bars
   at each frozen execution time. This is positive archived-trade evidence,
   NOT historical 'exchangeInfo.status=TRADING' or contract launch notice.
 - Official signed /fapi/v1/leverageBracket USER_DATA is *present/current*,
   NOT historical 2023-2026 bracket evidence. Do NOT silently apply present-day
   tiers to the past. Reference only hypothetical MMR rates 0.5/1/2.5/5/10%.
 - Intrabar stop vs liquidation timing is unresolved by 5m OHLC data;
   classify Mark-low buffer as a scenario, never assert true liquidation.
 - EXTRA execution cost 0/10/25/50/100 bp PER SIDE beyond original 10 bp
   per-side fee/slippage proxy. Fully re-run same P8 frozen entries+funding,
   three-way wallet and promotion from chronological cash.
 - All historical observed returns are ALREADY RESEARCHED, not virgin OOS.
"""
from __future__ import annotations
import argparse,collections,csv,datetime as dt,functools,hashlib,json,math,pathlib,urllib.error,urllib.parse,urllib.request,xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor,as_completed

import altcoin_historical_v1 as old
import historical_pit_continuous_v1 as whole
import historical_pit_silo_v2 as silo
import historical_pit_trade_v1 as tr
import p7_funding_contract_audit as p7
import p8_funding_integrated_backtest as p8

ROOT=pathlib.Path(__file__).parent
S3="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
FUTURES_PREFIX="data/futures/um/monthly/klines/"
STRESS_BPS=(0.,10.,25.,50.,100.)
HYPOTHETICAL_MMRS=(.005,.01,.025,.05,.1)
ONE_DAY_MS=86400000
CANDLE_MS=300000

def listing_archive_symbol(sym):
 """Chronological earliest official archived USD-M 5m monthly file (symbol).

 S3 XML index is NOT a historical exchangeInfo status snapshot. It provides a
 dated contract archive existence lower-bound and is independent of current
 tradable symbols; delisted markets remain visible in historical prefix.
 """
 if not sym or not sym.endswith("USDT") or not sym.isalnum():
  raise RuntimeError(f"P9_BAD_HISTORICAL_CONTRACT_SYMBOL {sym}")
 prefix=FUTURES_PREFIX+sym+"/5m/"
 query=urllib.parse.urlencode({"list-type":"2","prefix":prefix,"max-keys":10})
 url=S3+"/?"+query
 req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0","Accept":"application/xml"})
 with urllib.request.urlopen(req,timeout=30) as response:
  raw=response.read()
 try:root=ET.fromstring(raw)
 except ET.ParseError as e:raise RuntimeError(f"P9_OFFICIAL_LISTING_XML_BAD {sym}") from e
 result=[]
 for item in root.findall(".//{*}Contents"):
  key=item.findtext("{*}Key")
  if key and key.endswith(".zip") and key.startswith(prefix):
   name=key.rsplit("/",1)[-1]
   expected=sym+"-5m-"
   if not name.startswith(expected):raise RuntimeError("P9_BAD_OFFICIAL_FUTURES_OBJECT_KEY")
   y_m=name.removeprefix(expected).removesuffix(".zip")
   try:month=dt.date.fromisoformat(y_m+"-01")
   except ValueError:raise RuntimeError(f"P9_BAD_FUTURES_MONTH_NAME {key}")
   result.append({"month":str(month)[:7],"object_key":key,
                  "archive_url":"https://data.binance.vision/"+key})
 if not result:raise RuntimeError(f"P9_NO_OFFICIAL_FUTURES_5M_ARCHIVE {sym} {url}")
 return min(result,key=lambda x:x["month"])

def inventory_for_trades(trades,fetch=listing_archive_symbol,workers=12):
 symbols=sorted({x["symbol"] for x in trades})
 found={};bad=[]
 with ThreadPoolExecutor(max_workers=workers) as ex:
  fs={ex.submit(fetch,sym):sym for sym in symbols}
  for future in as_completed(fs):
   sym=fs[future]
   try:found[sym]=future.result()
   except Exception as e:bad.append({"symbol":sym,"failure":str(e)})
 if bad:raise RuntimeError(f"P9_FUTURES_OFFICIAL_INVENTORY_GAPS count={len(bad)} {bad[:10]}")
 first={s:min(x["entry_utc"] for x in trades if x["symbol"]==s)[:7] for s in symbols}
 for sym in symbols:
  if found[sym]["month"]>first[sym]:
   raise RuntimeError(f"P9_ARCHIVE_FIRST_APPEARS_AFTER_FROZEN_TRADE {sym} {found[sym]} {first[sym]}")
 return [{**found[s],"symbol":s,"first_frozen_entry_month":first[s],
          "archived_futures_month_not_after_trade":True,
          "verified_historical_exchangeInfo_TRADING_status":False} for s in symbols]

def asms(iso):
 return int(dt.datetime.fromisoformat(iso).timestamp()*1000)

def stressed_mark_buffers(t,intra,mmrs=HYPOTHETICAL_MMRS,side_cost=silo.SIDE_COST):
 """Conservative isolated sleeve Mark LOW solvency observations.

 Exposure, realized TP partial and official cashflows come from actual P8
 92-fill replay, not spot OHLC or unverifiable current maintenance brackets.
 Exclude already EXITED bars; on exit bar low might occur AFTER the simulated
 stop, so stress is a possible crossing, never evidence of real liquidation.
 """
 sym=t["symbol"]
 start=asms(t["entry_utc"]);end=asms(t["exit_utc"])
 if start>end:raise RuntimeError("P9_NEGATIVE_TIME_TRADE")
 entry=float(t["entry_price"]);stop=float(t["initial_stop"])
 n=float(t["notional"]);sleeve=float(t["sleeve_target"])
 if not 0<stop<entry or not n>0 or not sleeve>0:raise RuntimeError("P9_INVALID_SLEEVE_MARGIN")
 legs=sorted(t["legs"],key=lambda z:z["ts"])
 settlements=sorted(t["funding_events"],key=lambda z:z["t"])
 if abs(sum(z["cashflow"] for z in settlements)-t["funding_cashflow"])>1e-7:
  raise RuntimeError("P9_FROZEN_P8_OFFICIAL_FUNDING_MISMATCH")
 mmrr={f"{m:.4f}":{"potential_breach_bars_including_exit_bar":0,
                     "potential_breach_bars_excluding_exit_bar":0,
                     "min_equity_minus_hypothetical_MMR":None,
                     "min_buffer_as_percent_fixed_sleeve":None}
       for m in mmrs}
 checks=0;trade_vol0=0;entry_volume=None;lowest_margin_equity=None
 stop_gap_candles=0;worst_stop_gap_open_fraction=0.
 worst_mark_vs_stop=None
 prior_exit_ts={e["ts"] for e in legs}
 day=dt.datetime.fromtimestamp(start/1000,dt.timezone.utc).date()
 final_day=dt.datetime.fromtimestamp(end/1000,dt.timezone.utc).date()
 while day<=final_day:
  raw,marks=intra(sym,day)
  # Preserve P2/P7's exact required invariant: 288 trade candles and
  # each trade-candle timestamp has Mark data. Mark archive itself can carry
  # extra historical bars; requiring exactly 288 Mark dictionary keys is a
  # stricter rule than the previously audited real execution engine.
  if len(raw)!=288 or any(x["t"] not in marks for x in raw):
   raise RuntimeError(f"P9_MISSING_TRUE_FUTURES_MARK_5M {sym} {day}")
  for candle in raw:
   ts=candle["t"]
   if ts<start or ts>end:continue
   m=marks.get(ts)
   if not m:raise RuntimeError(f"P9_MISSING_MARK_MATCHED_BAR {sym} {day} {ts}")
   if not all(math.isfinite(float(x)) and float(x)>0 for x in [candle["o"],m["o"],m["l"],m["c"]]):
    raise RuntimeError("P9_INVALID_REAL_5M_PRICE")
   checks+=1
   if entry_volume is None:entry_volume=candle["v"]
   if candle["v"]<=0:trade_vol0+=1
   executed_before=[z for z in legs if z["ts"]<ts]
   remain=1-sum(z["fraction"] for z in executed_before)
   if remain<-.00001 or remain>1.00001:raise RuntimeError("P9_POSITION_FRACTION_INCONSISTENT")
   if remain<=0:continue
   realized=sum(n*leg["fraction"]*(leg["fill"]/entry-1)
                -n*leg["fraction"]*side_cost for leg in executed_before)
   fund=sum(z["cashflow"] for z in settlements if z["t"]//CANDLE_MS*CANDLE_MS<=ts)
   eq=sleeve-n*side_cost+realized+fund+n*remain*(m["l"]/entry-1)
   if not math.isfinite(eq):raise RuntimeError("P9_NONFINITE_MARGIN_EQUITY")
   lowest_margin_equity=min(lowest_margin_equity,eq) if lowest_margin_equity is not None else eq
   threshold=stop if not any(z["reason"]=="TP1_HALF" for z in executed_before) else entry
   gap_open=candle["o"]/threshold-1
   if gap_open<0:
    stop_gap_candles+=1
    worst_stop_gap_open_fraction=min(worst_stop_gap_open_fraction,gap_open)
   below=m["l"]/threshold-1
   worst_mark_vs_stop=min(worst_mark_vs_stop,below) if worst_mark_vs_stop is not None else below
   for mrate in mmrs:
    k=f"{mrate:.4f}"
    # Conservative: ignore per-tier maintenance amount (cum). In Binance,
    # Maintenance Margin = position notional*MMR - maintenance amount.
    mm=n*remain*(m["l"]/entry)*mrate
    buffer=eq-mm
    r=mmrr[k]
    r["min_equity_minus_hypothetical_MMR"]=round(min(
     buffer,r["min_equity_minus_hypothetical_MMR"] if r["min_equity_minus_hypothetical_MMR"] is not None else buffer),12)
    pct=100*buffer/sleeve
    r["min_buffer_as_percent_fixed_sleeve"]=round(min(
     pct,r["min_buffer_as_percent_fixed_sleeve"] if r["min_buffer_as_percent_fixed_sleeve"] is not None else pct),6)
    if buffer<=0:
     r["potential_breach_bars_including_exit_bar"]+=1
     if ts<end:r["potential_breach_bars_excluding_exit_bar"]+=1
  day+=dt.timedelta(days=1)
 if checks==0 or entry_volume is None:
  raise RuntimeError(f"P9_NO_HISTORICAL_FUTURES_TRADE_CANDLE {sym}")
 return {"symbol":sym,"entry_utc":t["entry_utc"],"exit_utc":t["exit_utc"],
         "leverage":t["leverage"],"notional":t["notional"],
         "audited_complete_5m_trade_mark_bars":checks,
         "five_min_trade_bars_zero_volume":trade_vol0,
         "entry_bar_trade_volume":entry_volume,
         "stop_trigger_gap_open_bars":stop_gap_candles,
         "worst_trade_open_below_active_stop_pct":round(worst_stop_gap_open_fraction*100,6),
         "worst_mark_low_vs_active_stop_pct":round(worst_mark_vs_stop*100,6) if worst_mark_vs_stop is not None else None,
         "lowest_isolated_wallet_equity_at_observed_mark_low":round(lowest_margin_equity,12),
         "actual_historical_maint_margin_brackets_available":False,
         "possible_liquidation_for_ASSUMED_MMR":mmrr,
         "history_source":"Binance official USD-M 5m trade and markPriceKlines; frozen original P8 actual sleeves"}

def generate(universe,p2_doc,base_dir,slippage_bps=STRESS_BPS,archive_fetch=listing_archive_symbol):
 start,end=whole.schedule(universe)
 if (str(start),str(end))!=("2023-01-01","2026-09-30") or p2_doc["execution"]["closed_trades"]!=92:
  raise RuntimeError("P9_FROZEN_P2_DATE_OR_TRADES_MISMATCH")
 basef=p8.frozen(base_dir/"historical_pit_silo_v2_trades.csv")
 inventory=inventory_for_trades(basef,fetch=archive_fetch)
 load=functools.lru_cache(maxsize=256)(tr.cache_daily)
 selected,gate=tr.eligible_signals(universe,loads=load)
 entries,entry_rejected=tr.scan_entries(selected)
 records,archives=p7.fetch_rates(basef,max_workers=14)
 zero_frozen={(x["symbol"],dt.datetime.fromisoformat(x["entry_utc"]).date())
             for x in basef if x["entry_utc"]==x["exit_utc"]}
 provider=p8.funding_provider(records,instant_flat_exemptions=zero_frozen)
 if len(archives)!=54:raise RuntimeError("P9_ORIGINAL_54_FUNDING_MONTH_ARCHIVES_MISSING")
 scenarios=[];full_base=None
 intra=functools.lru_cache(maxsize=75)(old.intra)
 for bps in slippage_bps:
  print("P9_FULL_WALLET_EXTRA_EXECUTION_BPS",bps,flush=True)
  sim=silo.simulate(entries,start,end,intra=intra,funding_events_for_day=provider,
                    additional_execution_cost_bps_per_side=bps)
  s=sim["summary"]
  if s["total_days"]!=1369:raise RuntimeError("P9_DAILY_NAV_NOT_CONTIGUOUS")
  if any(abs(x["conservation_delta"])>1e-7 for x in sim["trades"]):
   raise RuntimeError("P9_CASH_CREATION_COST_SCENARIO")
  is_frozen=p8.same_fills(sim["trades"],basef)
  if bps==0:
   if not is_frozen["exact_same_fills"] or s["closed_trades"]!=92:
    raise RuntimeError("P9_ZERO_STRESS_FAILED_FROZEN_P8_EXECUTION_PROOF")
   if abs(s["return_pct"]-61.6623)>1e-5 or abs(s["total_max_dd_daily_pct"]+39.6237)>1e-5:
    raise RuntimeError("P9_P8_ORIGINAL_FUNDED_BENCHMARK_MISMATCH")
   full_base=sim
  scenarios.append({"additional_execution_cost_bps_per_side":bps,
                    "combined_per_side_cost_bps":round(silo.SIDE_COST*10000+bps,4),
                    "return_pct":s["return_pct"],
                    "max_daily_drawdown_pct":s["total_max_dd_daily_pct"],
                    "mark_low_drawdown_pct":s["observed_5m_mark_low_max_dd_pct"],
                    "funding_cashflow":s["official_funding_cashflow"],
                    "funding_event_count":s["official_funding_settlement_events"],
                    "closed_trades":s["closed_trades"],
                    "reserve_exhausted":s["reserve_exhausted"],
                    "final_wealth":s["final_total_wealth"],
                    "tier_at_end":s["tier_at_end"],
                    "rejections":s["rejections"],
                    "identical_fills_against_original_92":is_frozen["exact_same_fills"],
                    "fill_path":is_frozen,
                    "yearly":p8.year_returns(sim["daily_nav"])})
 if full_base is None:raise RuntimeError("P9_ORIGINAL_FULL_FUNDED_SIM_ABSENT")
 risk=[];max_mmrs=collections.Counter()
 for i,x in enumerate(full_base["trades"],1):
  r=stressed_mark_buffers(x,intra)
  risk.append(r)
  if i%20==0:print("P9_MARK_MARGIN_5M_POSITION_AUDIT",i,flush=True)
 if len(risk)!=92 or sum(x["entry_bar_trade_volume"]<=0 for x in risk):
  raise RuntimeError("P9_OFFICIAL_CONTRACT_ENTRY_TRADE_ABSENT")
 mmr={}
 for v in HYPOTHETICAL_MMRS:
  k=f"{v:.4f}"
  mmr[k]={"positions_with_possible_low_bar_breach":sum(
       any(t["possible_liquidation_for_ASSUMED_MMR"][k]["potential_breach_bars_including_exit_bar"]>0 for _ in [0]) for t in risk),
      "positions_with_possible_breach_prior_to_exit_bar":sum(
       t["possible_liquidation_for_ASSUMED_MMR"][k]["potential_breach_bars_excluding_exit_bar"]>0 for t in risk),
      "worst_margin_buffer_pct_of_sleeve":min(
       x["possible_liquidation_for_ASSUMED_MMR"][k]["min_buffer_as_percent_fixed_sleeve"] for x in risk)}
 summary={"version":"P9_official_futures_listing_archive_and_mark_liquidation_slippage_stress_v1",
          "status":"RESEARCH_STRESS_ONLY_NO_LIVE",
          "source":{"frozen_P2_run":38317241605,
                    "funded_P8_run":38328127944,
                    "P7_official_funding_run":38326664772,
                    "historical_monthly_inventory":"Binance Vision S3 USD-M 5m archive prefix ListObjectsV2",
                    "funding_source":"Binance Vision official futures/um/monthly/fundingRate",
                    "maintenance_formula_reference":"Binance official USD-M liquidation FAQ 2020, updated 2025-12-31"},
          "study_dates":[str(start),str(end)],"study_calendar_days":1369,
          "historical_trade_count":92,"unique_contracts":len(inventory),
          "number_of_official_monthly_funding_sources":len(archives),
          "archived_earliest_futures_month_not_after_trade":all(
               x["archived_futures_month_not_after_trade"] for x in inventory),
          "exact_historical_exchangeInfo_TRADING_status_verified":False,
          "historical_individual_contract_MMR_brackets_verified":False,
          "historical_symbol_universe_unmodified":True,
          "funded_original_P8_control":full_base["summary"],
          "hypothetical_margin_MMR_sensitivities":mmr,
          "per_trade_market_checks":{
             "completed_positions":len(risk),
             "entry_trade_5m_candles_zero_volume":sum(x["entry_bar_trade_volume"]<=0 for x in risk),
             "positions_with_any_zero_volume_5m":sum(x["five_min_trade_bars_zero_volume"]>0 for x in risk),
             "total_futures_5m_bars_in_frozen_trades":sum(x["audited_complete_5m_trade_mark_bars"] for x in risk),
             "positions_with_trade_candle_open_below_active_mark_stop":sum(x["stop_trigger_gap_open_bars"]>0 for x in risk),
             "worst_trade_bar_open_gap_below_active_mark_stop_pct":min(x["worst_trade_open_below_active_stop_pct"] for x in risk)},
          "execution_cost_scenarios":scenarios,
          "IMPORTANT_INTERPRETATION":[
           "Historical S3 monthly archive first available month + nonzero 5m traded volume prove there is dated trading data; NOT that a new order was accepted by Binance at the exact historical time.",
           "The Binance /fapi/v1/leverageBracket endpoint is signed USER_DATA and does not supply historical 2023-2026 contract MMR snapshots; no present-day tier may be substituted as past ground truth.",
           "Assumed MMR stress values 0.5%, 1%, 2.5%, 5%, 10% are scenario variables; maintenance amount (cum) is ignored to be conservative, not actual exchange liquidation threshold.",
           "5m Mark candle low may be recorded after the modeled stop/TP inside the same 5m bar: any breach only indicates a possibility, never proven forced liquidation.",
           "Execution cost scenarios are ADDITIONAL hypothetical bps per side on top of frozen P2 10 bps per side; no empirical order book calibration is claimed.",
           "All 2023-2026 returns were already repeatedly inspected; no walk-forward virgin out-of-sample or live tradability claim.",
           "No human annotation ground truth: user explicitly chose to skip P6 labeling.",
           "Even a positive high-cost scenario is not a trading safety approval; historical suspension status, real margin brackets, tick-level execution and market impact remain evidence gaps."]
          }
 return summary,inventory,risk

def write(output,report,inventory,risk):
 output.mkdir(parents=True,exist_ok=True)
 (output/"p9_contract_risk_stress.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf8")
 for name,rows,columns in (
  ("p9_historical_futures_archives.csv",inventory,[
   "symbol","month","first_frozen_entry_month","object_key","archive_url","archived_futures_month_not_after_trade","verified_historical_exchangeInfo_TRADING_status"]),
  ("p9_trade_mark_margin_checks.csv",risk,[
   "symbol","entry_utc","exit_utc","leverage","notional","audited_complete_5m_trade_mark_bars",
   "five_min_trade_bars_zero_volume","entry_bar_trade_volume","stop_trigger_gap_open_bars",
   "worst_trade_open_below_active_stop_pct","worst_mark_low_vs_active_stop_pct",
   "lowest_isolated_wallet_equity_at_observed_mark_low","actual_historical_maint_margin_brackets_available",
   "possible_liquidation_for_ASSUMED_MMR"])):
  with (output/name).open("w",encoding="utf8",newline="") as f:
   w=csv.DictWriter(f,fieldnames=columns);w.writeheader()
   for x in rows:w.writerow({k:json.dumps(x[k],ensure_ascii=False) if isinstance(x.get(k),dict) else x.get(k) for k in columns})
 scenarios=report["execution_cost_scenarios"]
 with (output/"p9_extra_cost_account_stress.csv").open("w",encoding="utf8",newline="") as f:
  cols=["additional_execution_cost_bps_per_side","combined_per_side_cost_bps",
        "return_pct","max_daily_drawdown_pct","mark_low_drawdown_pct","funding_cashflow",
        "funding_event_count","closed_trades","reserve_exhausted","final_wealth","tier_at_end",
        "identical_fills_against_original_92"]
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
  for r in scenarios:w.writerow({k:r.get(k) for k in cols})
 m=report["hypothetical_margin_MMR_sensitivities"]
 lines=["# Bit浪浪 P9｜历史合约可交易性证据、Mark强平压力、额外成交摩擦",
        "",
        "**研究状态：NO_LIVE。历史归档有成交 ≠ 历史合约可开仓状态可证；测试假设的维护保证金 ≠ Binance历史真实维持保证金档位。**",
        "",
        "## 历史币池与合约证据（非当前币种列表）",
        "",
        f"- 2023-01-01—2026-09-30连续1369天，原P8冻结{report['historical_trade_count']}笔、{report['unique_contracts']}个不同USD-M合约；原日线BTC/山寨榜单、观察池、5分钟买点、分仓全部不改。",
        "- 每个曾交易合约通过Binance Vision官方USD-M月度5m归档S3索引找到了最早可用归档月，均不晚于其冻结的第一笔开仓月；并验证92笔持仓期间实际5分钟交易K线与Mark都有数据。",
        "- **这仅证明归档可用与5m有成交，不可推出当时exchangeInfo.status=TRADING，亦不等同于合约并非临时暂停/退出报价。** 需要可回溯的历史官方合约交易状态与上下线公告。",
        "",
        "## 真实Mark历史 + 假设维持保证金风险矩阵",
        "",
        "| 维护保证金率研究假设 | 历史5m Mark低点可能穿透的持仓 | 严格在最终离场K线之前可能穿透的持仓 | 最低权益安全垫/固定单份 |",
        "|---|---:|---:|---:|"]
 for k,v in m.items():
  lines.append(f"| {float(k)*100:.1f}% | {v['positions_with_possible_low_bar_breach']} | {v['positions_with_possible_breach_prior_to_exit_bar']} | {v['worst_margin_buffer_pct_of_sleeve']:.2f}% |")
 cp=report["per_trade_market_checks"]
 lines+=["",
         f"累计审计历史USD-M合约5m交易/Mark匹配K线 **{cp['total_futures_5m_bars_in_frozen_trades']}根**。开仓K线零成交量：{cp['entry_trade_5m_candles_zero_volume']}笔；持仓期间出现零成交量K线：{cp['positions_with_any_zero_volume_5m']}笔。",
         f"合约实际5m bar开盘价低于有效止损标记价格的持仓数：{cp['positions_with_trade_candle_open_below_active_mark_stop']}；观测最严重的开盘跌破止损幅度为{cp['worst_trade_bar_open_gap_below_active_mark_stop_pct']:.4f}%。",
         "",
         "## 额外成交摩擦（对原P8资金费率与三分仓全部重回放）",
         "",
         "额外0/10/25/50/100bp是**每侧**在原有每侧10bp之外增加的假设摩擦；属于压力测试，不是历史真实订单簿测量。",
         "",
         "| 每侧新增成本 | 含原有每侧成本 | 模拟总收益 | 最大逐日回撤 | Mark低点回撤 | 完成交易 |",
         "|---|---|---:|---:|---:|---:|"]
 for r in scenarios:
  lines.append(f"| +{r['additional_execution_cost_bps_per_side']:.0f}bp | {r['combined_per_side_cost_bps']:.0f}bp | {r['return_pct']:+.4f}% | {r['max_daily_drawdown_pct']:.4f}% | {r['mark_low_drawdown_pct']:.4f}% | {r['closed_trades']} |")
 lines+=["",
         "这是真正的1369天连续账户、入账官方Funding、每次结束后转出/补足三分仓后再开下一笔的结果，不是将交易费用从P8收益中机械相减。逐个场景会记录是否因储备耗尽改变交易路径。",
         "",
         "## 方法论硬限制",
         "",
         "- Binance官方将Mark价格及保证金权益与强平联系，真实维持保证金公式涉及档位MMR及对应维护金额，历史档位当前无法直接从需要账户签名的接口回溯。故0.5%—10%只作为假设，不能宣称已验证真实强平价。",
         "- 冻结P2把外部两份储备与合约账户分开，假设真正的合约账户隔离；如果在交易所账户内共用逐仓/全仓保证金，实际资金风险与资金可用性会不同。",
         "- 5分钟OHLC的Mark最低价与止损触发先后未知；合约5分钟成交量为正不能证明所需资金体量能按订单价格成交。",
         "- 龙头Top10用UTC日收盘close-to-close代理，仍非历史盘中滚动24h涨幅榜；原形态规则尚未有人类标签，用户已跳过P6人工阶段。",
         "- 2023—2026数据已被研究过，任何因增加摩擦导致的收益变化均不是样本外的策略改进证据。",
         "",
         "**下一阶段：若要交易级批准，必须补历史官方交易状态/合同上线下线与真实维护保证金档位，再做盘口深度和清算先后验证。当前维持NO_LIVE。**"]
 (output/"p9_contract_risk_stress.md").write_text("\n".join(lines)+"\n",encoding="utf8")
 print("P9_HISTORICAL_CONTRACT_LIQUIDATION_AND_COST_STRESS_ACCEPTED",
       report["historical_trade_count"],report["unique_contracts"],
       len(risk),report["per_trade_market_checks"]["total_futures_5m_bars_in_frozen_trades"],flush=True)

def main():
 p=argparse.ArgumentParser()
 p.add_argument("--p2",type=pathlib.Path,default=pathlib.Path("p2"))
 p.add_argument("--output",type=pathlib.Path,default=ROOT)
 args=p.parse_args()
 universe=json.loads((args.p2/"historical_pit_universe_v1.json").read_text(encoding="utf8"))
 baseline=json.loads((args.p2/"historical_pit_silo_v2.json").read_text(encoding="utf8"))
 result,inv,risk=generate(universe,baseline,args.p2)
 write(args.output,result,inv,risk)
if __name__=="__main__":main()
