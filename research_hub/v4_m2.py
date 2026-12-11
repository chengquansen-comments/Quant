"""BTC v4 M2. Freeze and describe state episodes without fitting future effects."""
import argparse
import csv
import io
import json
import math
import subprocess
from collections import deque
from datetime import date, timedelta
from pathlib import Path

from .contracts import document
from .evidence import bundle
from .gitstore import Snapshot
from .state import task_path
from .v4_m0 import BRANCH, CURRENT, PROJECT, V3, Inputs

TASK = "v4-m2-btc-reset-description"
RUN = "multiscale-v4-m2-01"
SCOPE = "research_hub/v4_m2_scope.json"
DAY = timedelta(days=1)


def calendar(marks, halvings):
    prices = {date.fromisoformat(d): x for d, x in marks.items()}
    starts = [date.fromisoformat(d) for d in halvings]
    moving = deque(maxlen=365)
    daily = {}
    top, top_day = 0, None
    for offset in range((max(prices) - min(prices)).days + 1):
        day = min(prices) + DAY * offset
        px = prices.get(day)
        if px is None:
            moving.clear()
            daily[day] = None
            continue
        if px >= top:
            top, top_day = px, day
        moving.append(px)
        past = [x for x in starts if x < day]
        daily[day] = {"price": px, "dd": 1 - px / top, "water": (day - top_day).days,
                      "sma_log_ratio": math.log(px / (sum(moving) / 365)) if len(moving) == 365 else None,
                      "age": (day - past[-1]).days if past else None}
    return daily


def episodes(daily, threshold, scope):
    result = []
    count = 0
    record = None
    days = list(daily)

    def close(day, reason):
        nonlocal record
        record["end"] = day
        record["end_reason"] = reason
        start = record["start"]
        observed = [value for d, value in daily.items() if start <= d <= day and value is not None]
        record["observations"] = len(observed)
        record["lowest_close"] = min(x["price"] for x in observed)
        record["water90_at_entry"] = daily[start]["water"] >= scope["water_duration_context_days"]
        if reason == "confirmed_exit":
            window = [day + DAY * n for n in range(1, scope["after_exit_observation_days"] + 1)]
            vals = [daily.get(d) for d in window]
            hit = next((d for d, x in zip(window, vals, strict=True)
                        if x and x["price"] < record["lowest_close"]), None)
            record["new_low_day"] = hit
            all_seen = all(v is not None for v in vals)
            record["complete_until"] = next((d - DAY for d, x in zip(window, vals, strict=True) if x is None), window[-1])
            record["followup"] = "new_low" if hit else "no_new_low" if all_seen else "censored"
        else:
            record.update(new_low_day=None, complete_until=None, followup="censored")
        result.append(record)
        record = None

    for day, state in daily.items():
        if state is None:
            if record:
                close(day - DAY, "gap")
            count = 0
            continue
        above = state["dd"] >= threshold
        if record is None:
            count = count + 1 if above else 0
            if count >= scope["entry_consecutive_closes"]:
                record = {"start": day, "dd_at_entry": state["dd"], "water_at_entry": state["water"],
                          "sma365_log_ratio_at_entry": state["sma_log_ratio"], "halving_age_at_entry": state["age"]}
                count = 0
        else:
            count = 0 if above else count + 1
            if count >= scope["exit_consecutive_closes"]:
                close(day, "confirmed_exit")
                count = 0
    if record:
        close(days[-1], "snapshot_end")
    return result


def rollup(events, end=None):
    end = end or date.max
    known = [event for event in events if (event["followup"] == "new_low" and event["new_low_day"] < end) or
             (event["followup"] == "no_new_low" and event["complete_until"] < end)]
    new_low = sum(x["followup"] == "new_low" for x in known)
    return {"starts": len(events), "confirmed_exits_before_end": sum(x["end_reason"] == "confirmed_exit" and x["end"] < end for x in events),
            "water90_at_entry": sum(x["water90_at_entry"] for x in events),
            "resolved_followups": len(known), "censored_followups": len(events)-len(known),
            "new_lows_90d": new_low, "new_low_fraction": new_low / len(known) if known else None}


def serial(value):
    return json.loads(json.dumps(value, default=lambda x: x.isoformat()))


def run(repo, output, code):
    store = Snapshot("origin", BRANCH)
    task = store.read(f"{task_path(PROJECT,TASK)}/task.json")
    if not task or task["author"] != "chatgpt-planning":
        raise ValueError("formal M2 task missing")
    inputs = Inputs(repo)
    for link in task["source_refs"]:
        commit, path = link.split("/blob/",1)[1].split("/",1)
        inputs.fixed(commit,path,"前置 Planning 锚点")
    scope = json.loads(inputs.fixed(code,SCOPE,"运行前冻结的确认与反例口径"))
    protocol = json.loads(inputs.fixed(V3,f"{CURRENT}/artifacts/protocol.json","原减半及回撤阈值"))
    if scope["thresholds"] != protocol["validation"]["price_time_cells"]["drawdown_edges"]:
        raise ValueError("thresholds differ from the frozen parent")
    inputs.fixed(V3,f"{CURRENT}/data_manifest.json","链上风险归档限制")
    prices = json.loads(inputs.fixed(V3,f"{CURRENT}/artifacts/btc_prices.json","冻结 UTC 完成日线档案"))
    dates = [date.fromisoformat(x) for x in protocol["halvings"]]
    inspections, raw_events = {}, []
    for asset,marks in prices.items():
        daily = calendar(marks,protocol["halvings"])
        groups = [{"start":left,"end":right,"complete_calendar":min(daily) <= left and max(daily) >= right,
                   "observed_days":sum(left <= t < right and x is not None for t,x in daily.items())}
                  for left,right in zip(dates,dates[1:])]
        grid = {}
        for edge in scope["thresholds"]:
            desc = episodes(daily,edge,scope)
            valid = [g for g in groups if g["complete_calendar"]]
            sets = [[e for e in desc if g["start"] <= e["start"] < g["end"]] for g in valid]
            size = len(valid)
            aggregate = [e for grp in sets for e in grp]
            largest = max(aggregate,key=lambda x:x["observations"],default=None)
            by_window = [{**g,**rollup(local,g["end"])} for g,local in zip(valid,sets,strict=True)]
            leave_one = [{"excluded":g["start"],**rollup([e for j,grp in enumerate(sets) if j!=i for e in grp])}
                         for i,g in enumerate(valid)] if size>1 else []
            total = sum(e["observations"] for e in aggregate)
            grid[str(edge)] = {"full_archive":rollup(desc),"complete_window_results":by_window,
                               "after_dropping_each_cycle":leave_one,
                               "largest_segment":largest,"largest_event_observation_share":
                                   largest["observations"]/total if largest and total else None,
                               "after_dropping_largest_event":rollup([e for e in aggregate if e is not largest])}
            for index,event in enumerate(desc):
                group = next((g for g in valid if g["start"] <= event["start"] < g["end"]),None)
                raw_events.append({"asset":asset,"threshold":edge,"episode_id":index+1,"complete_cycle":group["start"] if group else None,
                                   "cycle_end_exclusive":group["end"] if group else None,**event})
        inspections[asset] = {"first":min(daily),"last":max(daily),"calendar_gaps":sum(x is None for x in daily.values()),
                              "complete_windows":sum(g["complete_calendar"] for g in groups),"windows":groups,"thresholds":grid}
    results = {"price-state-design":scope,
               "cycle-description":{"records":serial(inspections),
                  "rule":"主表只按相应完整折末可见的后续低点标记；全档和留一表使用可获得的档案后续，互不替代。",
                  "earliest_or_trailing": "完整减半折外标为截断、其他档案段或未完成，完整折内仍可能发生个别行情缺口。"},
               "chain-eligibility":{"mvrv_archive_days":5789,"mvrv_strict_asof_rows":0,"forward_observations":0,
                                   "other_not_available":["社会情绪历史首版","热力资本构成与版本","链上实际接收"]}}
    manifest={"sources":list(inputs.pinned.values()),"data_window":"冻结至2026-12-09 UTC；三段参考价完整减半周期及现货单段。",
              "assets":["BTC-REF","BTCUSDT"],"visibility":"E2档案描述；无新严格链上或独立前瞻。"}
    limitations=["状态和事件统计基于历史完成价格。90日反例用未来价格只用作事后标签。",
                 "档案两数据源是同一市场；阈值和区段也重叠。完整减半区间不等于独立经济事件。",
                 "本轮只统计确定性状态和反例，未拟合价格收益、风险增量或仓位。",
                 "MVRV目前仅可作归档对照；社会风险与热力资本缺具可核时点证据。"]
    command=f"python -B -m research_hub.v4_m2 H:/Quant <empty-output-dir> --code {code}"
    report={**{k:task[k] for k in ("protocol_version","project_id","task_id","task_version")},
            "run_id":RUN,"code_commit":code,"data_manifest":manifest,
            "experiment_results":[{"experiment_id":x["experiment_id"],"outcome":"描述与可用性核验完成，未检验效果",
                                   "metrics":results[x["experiment_id"]]} for x in task["experiments"]],
            "baseline_results":["归档保留 DD、SMA365 偏离、减半年龄、水下持续，按同原点分列，不训练。"],
            "failed_experiments":["MVRV及社会风险时点不足。现货仅一段完整减半区间。365日长期效果仍关闭。"],
            "robustness_results":["20/40/60%分别保留、逐整周期留一，并检查主导事件排除前后。"],
            "limitations":limitations,"evidence_refs":[x["ref"] for x in manifest["sources"]],"reproduction_command":command}
    csvout=io.StringIO(newline="")
    writer=csv.DictWriter(csvout,list(raw_events[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(serial(raw_events))
    readme=f"""# BTC v4.0 M2 内生风险重置描述

在原 20/40/60% 回撤档分别复算状态及反例。BTC参考价覆盖 {inspections['BTC-REF']['complete_windows']} 段完整减半区间，现货覆盖 {inspections['BTCUSDT']['complete_windows']} 段。每段连续状态属于一次事件描述，跨阈值重叠且不当成独立市场。当前等级为 E2，MVRV 严格可用 0。

[冻结任务](protocol.json) · [结果与留一](results.json) · [事件CSV](evidence.csv) · [来源](data_manifest.json) · [复算](reproduction.md) · [局限](limitations.md) · [账本](research_ledger.md)
"""
    files={"README.md":readme.encode(),"results.json":document(report),"protocol.json":document(task),
           "evidence.csv":csvout.getvalue().encode(),"data_manifest.json":document(manifest),
           "reproduction.md":f"# 复算\n\n签出代码 {code} 后运行\n\n    {command}\n".encode(),
           "limitations.md":("# 局限\n\n"+"".join(f"- {x}\n" for x in limitations)).encode(),
           "research_ledger.md":("# 账本\n\n两根完成日线确认进入或退出。使用当时累计已知高点、水下持续时间、"
                                 "SMA365和已发生减半年龄。后90日再创新低用于事后误报核对。"
                                 "左截断、右截断和间断分别可追溯到CSV及原归档。".encode())}
    sealed,_=bundle(task,files,seal=True)
    output.mkdir(parents=True,exist_ok=False)
    for name,raw in sealed.items():
        (output/name).write_bytes(raw)
    print(document({asset:{key:[row["starts"] for row in cell["complete_window_results"]]
                             for key,cell in x["thresholds"].items()} for asset,x in inspections.items()}).decode(),end="")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("--code",required=True)
    args=cli.parse_args()
    if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()!=args.code:
        raise ValueError("use pinned code")
    run(args.archive,args.output,args.code)
