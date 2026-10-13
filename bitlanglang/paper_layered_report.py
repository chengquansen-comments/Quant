#!/usr/bin/env python3
"""Read-only layered Bit浪浪 daily decisions. Frozen P2 gates are never changed."""
from __future__ import annotations
import datetime as dt
import json
import historical_pit_universe_v1 as pit

def verdict(value, enough=True):
    return "证据不足" if not enough else ("通过" if value else "不通过")

def layered(snapshot):
    """Input is a complete P2 UTC closed-day snapshot; no live ticker substitution."""
    rows=[]
    for item in snapshot["original_market_top10"]:
        g=item["leader_gate"]
        complete="hard1_good_daily_structure" in g
        if complete:
            one=verdict(g["hard1_good_daily_structure"])
            two=verdict(g["hard2_first_wave_volume"],g["market_spring_summer_proxy"])
            three=verdict(g["hard3_relative_strength"],g["hard3_btc_down_days"]>=3)
        else:
            one=two=three="证据不足"
        qualification=("通过" if all(x=="通过" for x in (one,two,three))
                       else "不通过" if "不通过" in (one,two,three)
                       else "证据不足")
        rows.append({"symbol":item["symbol"],"pct":item["pct_utc_24h_close_to_close"],
                     "structure":one,"first_wave":two,"relative_strength":three,
                     "qualification":qualification,"evidence":g})
    # Market is separate from individual altcoin gates and intraday execution.
    market_flags=[r["evidence"].get("market_spring_summer_proxy") for r in rows
                  if "market_spring_summer_proxy" in r["evidence"]]
    spring_summer_proxy=market_flags[0] if market_flags else None
    return {"as_of_utc":snapshot["as_of_utc"],"ranking":"P2_CLOSED_UTC_DAILY",
            "market_spring_summer_proxy":spring_summer_proxy,
            "season":"证据不足（四季需BTC与山寨持续性证据）",
            "leaders":rows,"watchlist":snapshot.get("watchlist",[]),
            "buy_points":"需由冻结P2 three_setups独立评估",
            "entry_5m":"仅由冻结P2 find_turn触发",
            "allow_new_long":False if spring_summer_proxy is not True else None}

def markdown(report):
    lines=["# Bit浪浪｜山寨行情与龙头交易日报","",
           f"数据截点：{report['as_of_utc']}（UTC；完整已收盘日K）",
           "榜单：P2 UTC收盘对收盘；非滚动24小时榜单。","",
           "## A. 今日市场阶段",
           f"BTC春夏研究代理：{verdict(report['market_spring_summer_proxy'],report['market_spring_summer_proxy'] is not None)}",
           f"四季：{report['season']}（不能仅凭BTC单一代理伪造秋冬结论）","",
           "## B. 今日涨幅榜与龙头筛选",
           "| 币种 | UTC日涨幅 | 两周日线结构 | BTC第一波跟涨 | 回调抗跌 | 龙头结论 |",
           "|---|---:|---|---|---|---|"]
    for r in report["leaders"]:
        lines.append(f"| {r['symbol']} | {r['pct']:+.2f}% | {r['structure']} | {r['first_wave']} | {r['relative_strength']} | {r['qualification']} |")
    lines+=["","**研究代理证据（非原文数值门槛）：**"]
    for r in report["leaders"]:
        g=r["evidence"]
        lines.append(f"- {r['symbol']}：14日箱体={g.get('hard1_box_evidence')}; 压力={g.get('hard1_overhead_evidence')}; BTC下跌样本={g.get('hard3_btc_down_days')}; 相对收益中位数={g.get('hard3_median_relative_pct')}%")
    lines+=["","## C. 龙头观察池",
            ", ".join(x["symbol"] for x in report["watchlist"]) or "无（或尚未提供）",
            "","## D. 三类买点状态",str(report["buy_points"]),
            "","## E. 5分钟交易信号",str(report["entry_5m"]),
            "","## F. 今日操作结论",
            "本文件只解释已验证的P2日线快照；不能代替真实5分钟执行或四季完整判断。",
            "市场代理不通过时禁止新开多单；其他情况下仍须逐层检查。",
            "不得据此生成真实订单。"]
    return "\n".join(lines)+"\n"

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("snapshot_json")
    a=p.parse_args()
    with open(a.snapshot_json,encoding="utf8") as f: obj=json.load(f)
    print(markdown(layered(obj)))
