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
    report["season"]="春夏/秋冬未获完整独立验证；BTC春夏仅为P2研究代理"
    report["buy_points"]={k:{"patterns":v["pattern_types"],"day":v["day"]}
                          for k,v in sorted(state.get("signals",{}).items())}
    report["entry_5m"]={"blocked":state.get("blocked_entries",[]),
                         "open_position":state.get("position"),
                         "last_poll_ms":state.get("last_poll_ms"),
                         "last_error":state.get("last_error")}
    report["status"]=engine.printable_status(state)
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
           "\n## G. 模拟盘账户与数据完整性",
           "- 状态："+s["status"],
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
