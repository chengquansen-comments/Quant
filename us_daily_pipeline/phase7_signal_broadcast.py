#!/usr/bin/env python3
"""Source-gated daily mixed-asset research candidate broadcasting.

Only current completed NYSE-session EOD research is eligible for proactive
GitHub notification. Historical backfills are archived but NOT re-announced
as current signals. Re-running the same candidate identity set is idempotent.
Any change is a research update, not an order, trade or verified Alpha.
"""
import datetime as dt
import gzip
import hashlib
import json
import pathlib
import re
import sys

import history_daily_incremental as incremental
import phase6_forward_seal as source_lock
import daily_report

ROOT=pathlib.Path(__file__).resolve().parent
VERSION="mixed_research_broadcast_v1"
LIMIT=40
SYMBOL=re.compile(r"^[A-Za-z0-9.^_-]{1,30}$")

def canonical(item):
    return json.dumps(item,sort_keys=True,ensure_ascii=False,
                      separators=(",",":"),allow_nan=False).encode()

def candidate_map(items):
    result={}
    for c in items:
        sym=c.get("symbol")
        direction=c.get("direction")
        if not isinstance(sym,str) or not SYMBOL.fullmatch(sym):
            raise ValueError("BROADCAST_GATE: unsafe asset ticker")
        if direction not in ("LONG","SHORT"):
            raise ValueError("BROADCAST_GATE: non-binary direction")
        if (c.get("research_candidate") is not True or
            c.get("orders_enabled") is not False or
            c.get("confirmed_trade_signal") is not False or
            c.get("independent_oos") is not False or
            c.get("historical_pit_unbiased") is not False):
            raise ValueError("BROADCAST_GATE: not a valid research-only candidate")
        key=(str(c["asset_id"]),str(c["strategy_id"]))
        if key in result:raise ValueError("BROADCAST_GATE: duplicate asset and strategy")
        result[key]={"asset_id":key[0],"symbol":sym,"strategy_id":key[1],
                     "direction":direction,
                     "missing_required_evidence":c.get("missing_required_evidence",[]),
                     "evidence":c.get("evidence",{})}
    return result

def signal_set_digest(items):
    keys=sorted((aid,sid,c["direction"]) for (aid,sid),c in items.items())
    return hashlib.sha256(canonical(keys)).hexdigest()

def earlier_versions(folder,session):
    existing=[]
    for file in sorted(folder.glob("broadcast_*.json.gz")):
        raw=gzip.decompress(file.read_bytes())
        sha=hashlib.sha256(raw).hexdigest()
        if not file.name.endswith(sha[:16]+".json.gz"):
            raise ValueError("BROADCAST_GATE: archived version SHA mismatch")
        packet=json.loads(raw)
        if (packet.get("version")!=VERSION or packet.get("market_session")!=session or
            packet.get("orders_enabled") is not False):
            raise ValueError("BROADCAST_GATE: existing version not this research session")
        existing.append((packet,file,sha))
    # Latest is by explicit revision_sequence, never by content hash sorting.
    existing.sort(key=lambda p:p[0]["revision_sequence"])
    if [x[0]["revision_sequence"] for x in existing]!=list(range(1,len(existing)+1)):
        raise ValueError("BROADCAST_GATE: noncontiguous recorded research revisions")
    if len({x[0]["candidate_set_sha256"] for x in existing})!=len(existing):
        raise ValueError("BROADCAST_GATE: duplicate candidate-set edition")
    return existing

TRIGGER_FIELDS = {
    "01_sepa": ("technical_pass", "close", "pivot_prev20", "volume_ratio_prev50"),
    "02_price_action": ("bos", "sweep", "prior_resistance", "volume_ratio_prev20"),
    "03_turtle": ("turtle20_touch", "turtle55_touch",
                  "turtle20_entry_level", "turtle55_entry_level"),
    "04_ema": ("ribbon_up", "ema200_rising", "pullback_confirmed", "ema20"),
    "05_wyckoff": ("spring_proxy", "jac_proxy", "volume_ratio_prev20"),
    "09_macd_rsi": ("rsi14",),
    "10_mean_reversion": ("ranging", "zscore", "prior_mean20"),
}
TRIGGER_LABELS = {
    "technical_pass":"技术条件通过", "close":"收盘价",
    "pivot_prev20":"20日枢轴参考", "volume_ratio_prev50":"50日量比",
    "bos":"结构突破BOS", "sweep":"流动性扫盘",
    "prior_resistance":"原阻力位", "volume_ratio_prev20":"20日量比",
    "turtle20_touch":"20日突破触及", "turtle55_touch":"55日突破触及",
    "turtle20_entry_level":"20日入场参考", "turtle55_entry_level":"55日入场参考",
    "ribbon_up":"EMA多头排列", "ema200_rising":"200日EMA上行",
    "pullback_confirmed":"回踩确认", "ema20":"20日EMA",
    "spring_proxy":"Spring代理", "jac_proxy":"JAC代理",
    "bearish_divergence_confirmed_pivot":"顶背离枢轴确认",
    "bullish_divergence_confirmed_pivot":"底背离枢轴确认",
    "bearish_double_cross":"MACD空头双交叉",
    "bullish_double_cross":"MACD多头双交叉",
    "near_zero":"MACD接近零轴",
    "squeezed":"布林带收缩", "upper_breakout":"上轨突破",
    "lower_breakout":"下轨跌破", "prior_upper_band":"前上轨",
    "prior_lower_band":"前下轨",
    "exited_oversold":"RSI离开超卖", "exited_overbought":"RSI离开超买",
    "macd_bull_cross_recent":"近期MACD金叉",
    "macd_bear_cross_recent":"近期MACD死叉",
    "rsi14":"RSI14", "ranging":"区间震荡", "zscore":"偏离Z分数",
    "prior_mean20":"20日历史均值",
}

def safe_evidence(event):
    """Show only immutable, strategy-specific trigger evidence, not sorted ATR/stop fields."""
    data=event.get("evidence")
    if not isinstance(data,dict):return "详见原始归档"
    sid=event.get("strategy_id")
    direction=event.get("direction")
    if sid=="06_macd_divergence":
        stem="bullish" if direction=="LONG" else "bearish"
        preferred=(stem+"_divergence_confirmed_pivot",stem+"_double_cross","near_zero")
    elif sid=="07_bollinger_squeeze":
        side="upper" if direction=="LONG" else "lower"
        preferred=("squeezed",side+"_breakout","volume_ratio_prev20",
                   "prior_"+side+"_band")
    elif sid=="09_macd_rsi":
        if direction=="LONG":
            preferred=("exited_oversold","macd_bull_cross_recent","rsi14")
        else:
            preferred=("exited_overbought","macd_bear_cross_recent","rsi14")
    else:
        preferred=TRIGGER_FIELDS.get(sid,tuple(sorted(data)))
    pairs=[]
    for key in preferred:
        if key not in data:continue
        val=data[key]
        if isinstance(val,bool):
            formatted="是" if val else "否"
        elif isinstance(val,(int,float)):
            formatted=format(val,".6g")
        elif isinstance(val,str) and len(val)<22:
            formatted=val.replace("|","/")
        else:continue
        label=TRIGGER_LABELS.get(key,key).replace("|","/")
        pairs.append(label+":"+formatted)
        if len(pairs)>=4:break
    return "；".join(pairs)[:180] or "技术条件详见原始证据"

def candidate_table(rows,names):
    if not rows:return "_无_"
    body=["| 标的 | 策略 | 方向 | 触发依据（摘录） |","|---|---|---|---|"]
    for c in sorted(rows,key=lambda x:(x["strategy_id"],x["symbol"],x["asset_id"]))[:LIMIT]:
        body.append("| "+c["symbol"]+" | "+names[c["strategy_id"]]+" | "+
                    ("看多研究" if c["direction"]=="LONG" else "看空研究")+" | "+
                    safe_evidence(c)+" |")
    if len(rows)>LIMIT:
        body.append("\n其余"+str(len(rows)-LIMIT)+"条详见完整不可变候选归档；表格不是收益排名。")
    return "\n".join(body)

def prepare(root=ROOT,now=None):
    now=now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:raise ValueError("BROADCAST_GATE: naive timestamp")
    report=root/"output"/"incremental"/"phase5_research_archive_audit.json"
    audit=json.loads(report.read_text(encoding="utf-8"))
    observed,sha=source_lock.read_research(root,audit)
    day=observed["market_session"]
    coverage=observed["phase5_coverage_digest"]
    if (coverage.get("market_session")!=day or
        coverage.get("frozen_eligible_assets")!=13203 or
        coverage["not_yet_in_historical_shards"]+coverage["history_shard_assets"]!=13203 or
        coverage.get("no_orders_or_confirmed_trade_signals") is not True or
        observed["full_daily_audit"].get("research_candidate_count")!=len(observed["candidate_rows"])):
        raise ValueError("BROADCAST_GATE: underlying immutable report has invalid coverage")
    strategies=daily_report.read_json(root/"strategy_registry.json")["strategies"]
    names={s["id"]:s["name"] for s in strategies}
    if len(names)!=10:raise ValueError("BROADCAST_GATE: ten frozen strategies required")
    current=candidate_map(observed["candidate_rows"])
    if any(k[1] not in names for k in current):
        raise ValueError("BROADCAST_GATE: unknown research model")
    signature=signal_set_digest(current)
    directory=root/"signal_broadcasts"/day[:4]/day[5:7]/day[8:10]
    previous=earlier_versions(directory,day)
    if previous and (previous[-1][0]["candidate_set_sha256"]==signature or
                     any(x[0]["candidate_set_sha256"]==signature for x in previous)):
        latest=previous[-1]
        message=latest[0]
        file=latest[1]
        file_sha=latest[2]
        status=("UNMODIFIED_CANDIDATES_ALREADY_ARCHIVED" if
                message["candidate_set_sha256"]==signature else
                "STALE_PREVIOUS_CANDIDATES_NOT_REBROADCAST")
    else:
        old={}
        if previous:
            prior=previous[-1][0]
            old={(x["asset_id"],x["strategy_id"]):x for x in prior["candidate_identities"]}
            if (coverage["archived_shards"]<prior["source_coverage"]["archived_shards"] or
                coverage["history_shard_assets"]<prior["source_coverage"]["history_shard_assets"]):
                raise ValueError("BROADCAST_GATE: old incomplete cohort cannot supersede newer")
        added=[value for key,value in current.items() if
               key not in old or old[key]["direction"]!=value["direction"]]
        withdrawn=[value for key,value in old.items() if
                   key not in current or current[key]["direction"]!=value["direction"]]
        eligible_day=day==incremental.latest_completed_session(now)
        should_notify=eligible_day and bool(added or withdrawn)
        lines=[
            "## 十大策略研究候选播报｜"+day,
            "",
            "**研究候选，不是已确认买卖信号、已验证Alpha或实盘交易指令。自动交易关闭。**",
            "",
            "- 当日已研究分片："+str(coverage["archived_shards"])+"/64",
            "- 当日具备历史及日K的资产："+str(coverage["screened_same_session_assets"])+"/13,203",
            "- 当日研究候选："+str(len(current))+"条，涉及"+str(len({x["asset_id"] for x in current.values()}))+"个资产",
            "- 新增或改变方向："+str(len(added))+"条；撤销或改变方向："+str(len(withdrawn))+"条",
            "- 尚未补采历史的资产："+str(coverage["not_yet_in_historical_shards"]),
            "- 行情口径：Alpaca SIP、已完成美股交易日、拆股调整日K",
            "",
            "### 各策略研究候选",
            "",
            "| 策略 | 数量 |","|---|---:|"]
        for sid,name in names.items():
            lines.append("| "+name+" | "+str(coverage["per_strategy"][sid])+" |")
        weekly=observed.get("recent_week_event_study")
        if weekly is not None:
            import recent_week_event_study as week_study
            if (weekly.get("market_session")!=day or
                weekly.get("input_shards")!=coverage["archived_shards"] or
                weekly.get("orders_enabled") is not False or
                weekly.get("portfolio_backtest") is not False or
                weekly.get("independent_forward_oos") is not False or
                weekly.get("alpha_verified") is not False or
                set(weekly.get("per_strategy",{}))!=set(names)):
                raise ValueError("BROADCAST_GATE: invalid five-session historical study")
            lines+=["",week_study.render(weekly)]
        size=observed.get("size_liquidity_filter")
        if size is not None:
            if (size.get("market_session")!=day or
                size.get("original_candidates")!=len(current) or
                size.get("orders_enabled") is not False or
                size.get("original_research_unchanged") is not True):
                raise ValueError("BROADCAST_GATE: invalid size filter audit")
            lines+=["","### 市值、流动性及价格过滤",
                "- 普通股正式观察：总市值≥10亿美元、20日平均成交额≥1,000万美元、价格≥5美元。",
                "- 稳健对照：市值≥20亿美元；ETF、权证及证券类型不明者不计入普通股达标。",
                "- **已核实B组："+str(size["b_qualified_candidate_count"])+"条；C组："+str(size["c_qualified_candidate_count"])+"条**；原始研究候选继续单独保留。",
                "- 缺失可靠市值/证券类型证据时不放行，不能将未验证当作市值不达标；历史市值PIT缺失，A/B/C历史回测暂不可报告。"]
            qualified=observed.get("size_filter_b_candidates",[])
            strong=observed.get("size_filter_c_candidates",[])
            if (len(qualified)!=size["b_qualified_candidate_count"] or
                len(strong)!=size["c_qualified_candidate_count"]):
                raise ValueError("BROADCAST_GATE: B/C filtered shortlist length mismatch")
            lines+=["","#### B组：真正通过10亿美元门槛的普通股研究候选",
                    candidate_table(qualified,names)]
            lines+=["","#### C组：真正通过20亿美元门槛的普通股研究候选",
                    candidate_table(strong,names)]
            lines+=["","### A组：仅用于对照的未过滤原始候选（**不满足正式准入要求，禁止当作推荐**）"]
        lines+=["","### 新增候选",candidate_table(added,names),
                "","### 撤销候选",candidate_table(withdrawn,names),
                "","**研究局限：**部分原文定性证据（机构、订单流等）仍需验证；",
                "历史股票池不具备无幸存者偏差证明，尚未获得独立样本外Alpha证明。","",
                "研究来源 SHA256："+sha,""]
        message={
            "version":VERSION,"revision_sequence":len(previous)+1,
            "market_session":day,"candidate_set_sha256":signature,
            "source_report_sha256":sha,
            "source_coverage":{"archived_shards":coverage["archived_shards"],
                               "history_shard_assets":coverage["history_shard_assets"],
                               "same_session_screened":coverage["screened_same_session_assets"],
                               "missing_history_assets":coverage["not_yet_in_historical_shards"]},
            "candidate_identities":sorted(current.values(),
                key=lambda x:(x["strategy_id"],x["symbol"],x["asset_id"])),
            "added":added,"withdrawn":withdrawn,
            "total_candidates":len(current),
            "markdown":"\n".join(lines),
            "live_notify_permitted":should_notify,
            "historical_backfill_only":not eligible_day,
            "research_only":True,"orders_enabled":False,"alpha_verified":False,
        }
        raw=canonical(message)
        file_sha=hashlib.sha256(raw).hexdigest()
        directory.mkdir(parents=True,exist_ok=True)
        file=directory/("broadcast_"+day+"_"+file_sha[:16]+".json.gz")
        packed=gzip.compress(raw,mtime=0)
        if file.exists() and file.read_bytes()!=packed:
            raise ValueError("BROADCAST_GATE: archive name collision")
        file.write_bytes(packed)
        status=("NEW_CANDIDATE_NOTIFICATION_READY" if should_notify else
                "HISTORICAL_OR_NO_SIGNALS_ARCHIVED_ONLY")
    output=root/"output"/"broadcast"
    output.mkdir(parents=True,exist_ok=True)
    info={
        "status":status,"market_session":day,
        "archive_path":str(file.relative_to(root)),
        "revision_sha256":file_sha,
        "candidate_set_sha256":message["candidate_set_sha256"],
        "revision_sequence":message["revision_sequence"],
        "added":len(message["added"]),"withdrawn":len(message["withdrawn"]),
        "total_candidates":message["total_candidates"],
        "publish_issue":message["live_notify_permitted"],
        "orders_enabled":False,"alpha_verified":False
    }
    (output/"broadcast_audit.json").write_text(
        json.dumps(info,ensure_ascii=False,indent=2),encoding="utf-8")
    (output/"broadcast_message.md").write_text(
        message["markdown"],encoding="utf-8")
    print("US_RESEARCH_BROADCAST "+json.dumps(info,ensure_ascii=False),flush=True)
    return info

if __name__=="__main__":
    try:prepare()
    except Exception as exc:
        print("US_RESEARCH_BROADCAST_FAILED "+type(exc).__name__+": "+str(exc),
              file=sys.stderr,flush=True)
        sys.exit(2)
