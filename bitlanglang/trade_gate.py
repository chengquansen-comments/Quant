#!/usr/bin/env python3
"""Bit浪浪 read-only risk gate v3.1. Requires all structural checks, fresh futures mark and 3R."""
import datetime as dt
import json, math, pathlib, statistics, unittest
P=pathlib.Path(__file__).parent
STOP_BUFFER=.0075
MAX_SPREAD=.0075
MAX_MARK_AGE_MS=300000
MIN_RR=3.0
MAX_ALT_LEVERAGE=5.0

def num(x):return float(x)
def instant(x):return int(dt.datetime.fromisoformat(x.replace("Z","+00:00")).timestamp()*1000)
def swing_highs(a):
    """Historical confirmed daily swing highs: two bars on each side, no future candles."""
    out=set()
    for i in range(2,len(a)-2):
        h=num(a[i]["high"])
        if all(h>num(x["high"]) for x in a[i-2:i]) and all(h>=num(x["high"]) for x in a[i+1:i+3]):
            out.add(round(h,10))
    return sorted(out)
def risk_plan(symbol,turn,daily,mark,collected,source):
    if not turn:return None,"5分钟拐点未确认"
    if source not in ("binance","okx"):return None,"非支持交易所的合约标记价"
    if not isinstance(mark,dict) or mark.get("status")!="VERIFIED":return None,"缺少已核验合约标记价"
    if mark.get("exchange")!=source or mark.get("symbol")!=symbol or mark.get("contract_type")!="PERPETUAL" or mark.get("contract_status")!="TRADING":
        return None,"合约身份/永续类型/状态检查失败"
    try:
        age=instant(collected)-instant(mark["observed_utc"])
        mp=num(mark["mark_price"]);entry=num(turn["entry"]);low=num(turn["low"])
        if not all(math.isfinite(x) and x>0 for x in (mp,entry,low)):raise ValueError("nonfinite")
    except (KeyError,TypeError,ValueError,OverflowError):
        return None,"合约价格或时间戳非法"
    if not 0<=age<=MAX_MARK_AGE_MS:return None,"合约标记价已过期"
    if abs(mp/entry-1)>MAX_SPREAD:return None,"现货/合约价差过大"
    stop=low*(1-STOP_BUFFER)
    if stop>=entry or stop>=mp:return None,"拐点止损不低于进场价或mark价"
    risk=(entry-stop)/entry
    if not .002<=risk<=.10:return None,"止损距离超出参数范围"
    # No invented 3R take-profit levels: both must be observed confirmed resistance highs.
    candidates=[x for x in swing_highs(daily[:-1]) if x>entry*1.002]
    targets=None
    for i,a in enumerate(candidates):
        for b in candidates[i+1:]:
            if b/a-1>=.01:targets=(a,b);break
        if targets:break
    if not targets:return None,"历史已确认阻力位不足两档"
    r1=(targets[0]-entry)/(entry-stop);r2=(targets[1]-entry)/(entry-stop)
    if (r1+r2)/2<MIN_RR:return None,"双止盈平均盈亏比不足3:1"
    leverage=min(.10/risk,MAX_ALT_LEVERAGE)
    return {"symbol":symbol,"signal_type":"CONDITIONAL_ONLY","entry_spot_reference":round(entry,10),
            "mark_price_verified":mp,"mark_observed_utc":mark["observed_utc"],"stop_mark_trigger":round(stop,10),
            "tp1_observed_resistance":targets[0],"tp2_observed_resistance":targets[1],
            "risk_distance_pct":round(risk*100,3),"r_multiple_1":round(r1,3),"r_multiple_2":round(r2,3),
            "average_r_multiple":round((r1+r2)/2,3),"leverage_ceiling":round(leverage,2),
            "close_at_tp1":"50%","remaining_stop_after_tp1":"entry breakeven",
            "order_status":"NOT_PLACED","requires_account_position_check":True},None

def run():
    evidence=json.loads((P/"evidence.json").read_text(encoding="utf8"))
    signals_path=P/"signals.json";out=json.loads(signals_path.read_text(encoding="utf8"))
    btc=next((v["1d"] for s,v in evidence.get("coins",{}).items() if s.startswith("BTC")),None)
    market=False
    if btc and len(btc)>=90:
        last=num(btc[-1]["close"])
        market=(out.get("btc_wave_index") is not None and last>statistics.mean(num(x["close"]) for x in btc[-20:]) and last>num(btc[-8]["close"]))
    out["market_temperature_pass"]=market
    out["status"]="NO_TRADE";out["signals"]=[]
    raw_top=set(evidence.get("selection",{}).get("original_top10",[]) or [x.get("symbol",x.get("instId")) for x in evidence.get("top10",[])])
    # An actual 5m record is admissible only if its symbol passed the upstream
    # CLOSED daily season plus all three hard-gate precondition checks.
    admitted_5m=set(evidence.get("five_minute_preconditions",{}).get("qualified_symbols",[]))
    for rec in out.get("checks",[]):
        s=rec["symbol"];conditions=rec
        failures=[]
        if s not in raw_top:failures.append("不属于原始涨幅榜前十")
        if s not in admitted_5m:failures.append("未通过春夏及三项独立日线门槛，5分钟采集已跳过")
        if not market:failures.append("BTC未确认春夏趋势")
        if not (conditions.get("box") or {}).get("consolidated"):failures.append("日线14日盘整不成立")
        if not conditions.get("btc_first_wave"):failures.append("BTC首波同步不成立")
        if not conditions.get("anti_drop"):failures.append("BTC回撤相对抗跌不成立")
        if not any(conditions.get(x) for x in ("buy1_breakout_retest","buy2_small_pullback_proxy","buy3_second_wave_proxy")):
            failures.append("三种买点均未确认")
        if not conditions.get("five_min_turn"):failures.append("最新5分钟拐点未确认")
        m=evidence["coins"][s]["5m"];a=evidence["coins"][s]["1d"]
        if not m or not 0<=instant(evidence["collected_utc"])-int(m[-1]["close_ts"])<=20*60000:
            failures.append("5分钟K线数据延迟或无效")
        if not a or not 0<=instant(evidence["collected_utc"])-int(a[-1]["close_ts"])<=40*3600000:
            failures.append("日线K线数据过期或无效")
        if not failures:
            plan,reason=risk_plan(s,conditions["five_min_turn"],evidence["coins"][s]["1d"],
                                  evidence.get("futures_marks",{}).get(s),evidence["collected_utc"],evidence["source"])
            if plan:out["signals"].append(plan);conditions["eligible"]=True;conditions["plan"]=plan
            else:failures.append(reason)
        conditions["reasons"]=failures
        if failures:conditions["eligible"]=False
    if out["signals"]:out["status"]="CONDITIONAL_SIGNALS"
    out["risk_gate_version"]="3.1"
    out["risk_policy"]="No auto orders; one-trade-only and one-third capital allocation require exchange/account confirmation"
    signals_path.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf8")
    with (P/"daily_report.md").open("a",encoding="utf8") as w:
        w.write("\n## 七、正式风险门控 v3.1\n\n")
        w.write("市场温度："+("春夏研究代理通过" if market else "未通过，禁止新开仓")+"。\n\n")
        w.write(f"合约标记价成功核验：{len(evidence.get('futures_marks',{}))}/{len(out.get('checks',[]))}。核验失败绝不使用其他交易所价格冒充。\n\n")
        w.write("信号状态：**"+out["status"]+"**；条件信号不代表可自动执行的合约订单。\n\n")
        for row in out.get("checks",[]):
            w.write("- **"+row["symbol"]+"**："+("; ".join(row["reasons"]) if row["reasons"] else "结构及市场门槛通过，见条件计划")+"。\n")
        for plan in out["signals"]:
            w.write(f"- **{plan['symbol']} 条件计划**：现货参考入场 {plan['entry_spot_reference']}; 合约mark {plan['mark_price_verified']}; mark止损 {plan['stop_mark_trigger']}; 止盈 {plan['tp1_observed_resistance']} / {plan['tp2_observed_resistance']}; 平均R {plan['average_r_multiple']}; 杠杆上限 {plan['leverage_ceiling']}倍。未下单，需核实账户现仓。\n")
        w.write("\n> 保持账户资金三分隔离、同时只持一笔。信号仅供研究；没有历史独立walk-forward表现证明。\n")
    print("RISK_GATE",out["status"],"market_pass",market,"conditional",len(out["signals"]))

if __name__=="__main__":run()
