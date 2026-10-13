#!/usr/bin/env python3
"""Read-only operational report from committed, audited PAPER state (no orders)."""
from __future__ import annotations
import argparse
import datetime as dt
import json
from pathlib import Path
import paper_engine as engine
import paper_layered_report as layers

def build(state):
    engine.require_state(state)
    engine.verify_full_journal(state)
    snapshot=state.get("snapshot")
    if snapshot is None:
        return {"complete":False,"reason":"NO_COMPLETE_UTC_DAILY_SNAPSHOT",
                "status":engine.printable_status(state)}
    report=layers.layered(snapshot)
    evidence=(state.get("market_provenance") or {}).get("market_evidence") or {}
    report["season_evidence"]=evidence
    if evidence:
        breadth=evidence["alt_spot_positive_daily_breadth_pct"]
        wave=evidence["btc_first_wave_research_proxy"]
        above=evidence["btc_close_utc"]>evidence["btc_ma20_utc"]
        positive=evidence["btc_return_7d_pct"]>0
        # Research-only phase thresholds: explanatory labels, NEVER P2 entry authorization.
        if wave and positive and above and breadth>=60:
            report["season"]="夏季候选（研究代理：BTC向上且山寨上涨广度>=60%）"
        elif wave and positive and above and breadth>=45:
            report["season"]="春季候选（研究代理：BTC向上且山寨上涨广度>=45%）"
        elif not above and not positive and breadth<40:
            report["season"]="冬季候选（研究代理：BTC弱且山寨上涨广度<40%）"
        elif (not wave or not positive) and breadth<50:
            report["season"]="秋季降温候选（研究代理：BTC/山寨延续性不足）"
        else:
            report["season"]="过渡/证据不足（不强制归入四季）"
    else:
        report["season"]="证据不足：BTC与全市场山寨广度尚未完成采集"
    report["season_policy"]="四季量化阈值为新增研究代理，不是原MD；不更改P2开仓决策"
    report["buy_points"]={k:{"patterns":v["pattern_types"],"day":v["day"]}
                          for k,v in sorted(state.get("signals",{}).items())}
    report["entry_5m"]={"blocked":state.get("blocked_entries",[]),
                         "open_position":state.get("position"),
                         "last_poll_ms":state.get("last_poll_ms"),
                         "last_error":state.get("last_error")}
    report["status"]=engine.printable_status(state)
    today=dt.datetime.now(dt.timezone.utc).date()
    daily=state.get("latest_daily_day")
    report["daily_freshness"]="CURRENT" if daily==str(today-dt.timedelta(days=1)) else "STALE_OR_UNVERIFIED"
    report["trading_authorized"]=False if report["daily_freshness"]!="CURRENT" or state["status"]!="ACTIVE" else report["allow_new_long"]
    report["complete"]=True
    return report

def render(report):
    if not report["complete"]:
        return ("# Bit浪浪｜运行报告（不满足日报数据完整性）\n\n"
                "**NO TRADE / 禁止新开仓**\n\n"
                "原因："+report["reason"]+"\n\n"
                "状态："+report["status"]["status"]+"\n")
    s=report["status"]
    lines=[layers.markdown(report),
           "\\n## 市场四季观测证据（研究代理，非原文量化阈值）",
           str(report.get("season_evidence",{})),
           str(report.get("season_policy","")),
           "\n## G. 模拟盘账户与数据完整性",
           "- 状态："+s["status"],
           "- UTC日报数据新鲜度："+report["daily_freshness"],
           "- 新开仓许可（仅只读展示）："+str(report["trading_authorized"]),
           "- 最近轮询毫秒时间戳（UTC Unix ms）："+str(s["last_poll_ms"]),
           "- 最近完整UTC日："+str(s["latest_completed_utc_day"]),
           "- 当前持仓："+str(s["open_symbol"] or "空仓"),
           "- 累计已完成交易："+str(s["closed_trades"]),
           "- 模拟账户最近权益USDT："+str(s["equity_paper_USDT_last_mark"]),
           "- 异常："+str(s["last_error"] or "无"),
           "\n**本日报不授权真实交易。只有真实行情与完整风险门槛同时通过时才存在纸面入场信号。**"]
    return "\n".join(lines)+"\n"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--state-dir",required=True)
    args=p.parse_args()
    d=Path(args.state_dir)
    state=engine.require_state(json.loads((d/"state.json").read_text(encoding="utf8")))
    report=build(state)
    (d/"decision_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf8")
    (d/"decision_report.md").write_text(render(report),encoding="utf8")
    print("BITLANGLANG_DECISION_REPORT",report["complete"],report.get("reason","OK"))

if __name__=="__main__":
    main()
