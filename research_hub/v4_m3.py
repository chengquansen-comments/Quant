"""BTC v4 M3. Audit raw trade-clock provenance and no-fit matched sample support."""
import argparse
import csv
import gzip
import io
import json
import math
import subprocess
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import duckdb

from .contracts import document
from .evidence import bundle
from .gitstore import Snapshot
from .state import task_path
from .v4_m0 import BRANCH, CURRENT, LIMIT, MINUTES15, PROJECT, V3, Inputs, sha, stamp

TASK = "v4-m3-recovery-clock-preregistration"
RUN = "multiscale-v4-m3-01"
SCOPE = "research_hub/v4_m3_scope.json"
D = 86_400_000
EIGHT = D // 3


def payload(inputs, raw_ref, cache):
    if raw_ref not in cache:
        path = "data/local/data_center/" + raw_ref.replace(chr(92), "/")
        try:
            data = inputs.read(path)
        except FileNotFoundError:
            cache[raw_ref] = (None, None)
        else:
            uncompressed = gzip.decompress(data) if data.startswith(b"\x1f\x8b") else data
            record = json.loads(uncompressed)
            cache[raw_ref] = (record.get("payload"), sha(data))
    return cache[raw_ref]


def clocks(inputs, scope):
    path = "data/local/data_center/normalized/manifest.json"
    m = json.loads(inputs.read(path))
    receipts = json.loads(inputs.read("data/local/data_center/checkpoints/honghao2027/committed.json"))
    root = inputs.repo / "data/local/data_center"
    with duckdb.connect(":memory:") as db:
        for k in ("observations", "bars"):
            db.read_parquet([str(root / x) for x in m["files"][k]]).create_view(k)
        quotes = db.execute("""
          select session,open_time,close_time,quote_volume,collected_at,available_at,raw_ref
          from bars where source='binance' and market='spot' and symbol='BTCUSDT'
            and interval='1d' and quality='PASS' and quote_volume>0 and close_time<=? and collected_at<=?
          order by session,collected_at,raw_ref
        """,[LIMIT,LIMIT]).fetchall()
        rates = db.execute("""
          select observation_time,value,published_at,collected_at,available_at,raw_ref from observations
          where source='binance' and series='funding_rate' and instrument_id='binance:usdm:BTCUSDT'
            and quality='PASS' and value is not null and observation_time<=? and collected_at<=?
          order by observation_time,collected_at,raw_ref
        """,[LIMIT,LIMIT]).fetchall()
    inputs.read(path)
    cache = {}
    funding_rows, bar_rows, confirmed_funding, confirmed_bars = [], [], set(), set()
    volume_dates = set()
    settlements = set()
    for session,opening,closing,value,received,available,raw_ref in quotes:
        raw, checksum = payload(inputs,raw_ref,cache)
        found = isinstance(raw,list) and any(isinstance(r,list) and len(r)>7 and
            int(r[0])==opening and int(r[6])==closing and math.isclose(float(r[7]),value,rel_tol=1e-10) for r in raw)
        if found:
            volume_dates.add(session)
        nearby = bool(received and available and closing<=received and max(received,available)<=closing+MINUTES15)
        commit=receipts.get(raw_ref)
        strict=bool(found and nearby and commit and max(received,available,commit)<=closing+MINUTES15)
        if strict:
            confirmed_bars.add(session)
        bar_rows.append({"date": session,"raw_match":bool(found),"nearby":nearby,"joined_commit":stamp(commit),
                         "raw_hash": checksum,"close":stamp(closing),"received":stamp(received),
                         "first_public":None,"strict":strict})
    for when,value,published,received,available,raw_ref in rates:
        raw, checksum = payload(inputs,raw_ref,cache)
        found = isinstance(raw,list) and any(isinstance(r,dict) and
                    int(r.get("fundingTime",-1))==when and r.get("fundingRate") is not None and
                    math.isclose(float(r["fundingRate"]),value,rel_tol=1e-10,abs_tol=1e-14) for r in raw)
        scheduled = ((when+EIGHT//2)//EIGHT)*EIGHT
        aligns = abs(scheduled-when)<=scope["funding"]["settlement_tolerance_ms"]
        if found and aligns:
            settlements.add(scheduled)
        nearby = bool(received and available and when<=received and max(received,available)<=when+MINUTES15)
        commit = receipts.get(raw_ref)
        strict = bool(found and aligns and nearby and commit and max(received,available,commit)<=when+MINUTES15)
        if strict:
            confirmed_funding.add(scheduled)
        funding_rows.append({"when":stamp(when),"normalized_publish_proxy":stamp(published),"received":stamp(received),
                             "joined_commit":stamp(commit),"raw_hash":checksum,"raw_match":bool(found),
                             "aligned_eight_hour":aligns,"nearby":nearby,"first_public":None,"strict":strict})
    return {
        "generation":m["generation"],"bar_rows":len(bar_rows),"funding_rows":len(funding_rows),
        "bar_match_rows":sum(x["raw_match"] for x in bar_rows),
        "funding_match_rows":sum(x["raw_match"] for x in funding_rows),
        "first_funding_received":min(x["received"] for x in funding_rows if x["received"]),
        "bar_nearby_rows":[x for x in bar_rows if x["nearby"]],
        "funding_nearby_count":sum(x["nearby"] for x in funding_rows),
        "bars_traced_sha256":sha(document(bar_rows)),"funding_traced_sha256":sha(document(funding_rows)),
        "quotes_matching_raw":len(volume_dates),"funding_ticks_matching_settlement":len(settlements),
        "bars_commit_qualified_days":len(confirmed_bars),"funding_commit_qualified_ticks":len(confirmed_funding),
    }, (volume_dates,settlements),(confirmed_bars,confirmed_funding)


def groups(indices, horizon):
    picked=[]
    for i in indices:
        if not picked or i-picked[-1]>=horizon+1:
            picked.append(i)
    return len(picked)


def feature_masks(dates, usable, scope):
    quote,funding=usable
    complete_funding = set()
    for current in dates:
        ms=(date.fromisoformat(current)-date(1970,1,1)).days*D
        if all(ms+j*EIGHT in funding for j in range(1,4)):
            complete_funding.add(current)
    days_v,days_f=scope["quote_volume"]["past_complete_days"],scope["funding"]["past_complete_days"]
    volume=[i for i in range(days_v,len(dates)) if all(d in quote for d in dates[i-days_v:i+1])]
    # Two consecutive confirmed changes need one more daily settlement group.
    rate=[i for i in range(days_f+1,len(dates)) if all(d in complete_funding for d in dates[i-days_f-1:i+1])]
    return set(volume),set(rate)


def calculate(factors, protocol, scope, sets):
    daily=list(csv.DictReader(io.StringIO(factors.decode())))
    dates=[r["utc_session"] for r in daily]
    if any(date.fromisoformat(b)-date.fromisoformat(a)!=timedelta(days=1) for a,b in zip(dates,dates[1:])):
        raise ValueError("calendar not aligned")
    keys={x for row in protocol["C"]["models"].values() for x in row} | {"close"}
    opens=protocol["validation"]["fold_starts"]
    complete=protocol["validation"]["complete_test_folds"]
    valid=set(i for i,r in enumerate(daily) if all(r[k] for k in keys))
    archive,strict=map(lambda v: feature_masks(dates,v,scope),sets)
    masks={"parent":valid,"quote_archive":valid&archive[0],"funding_archive":valid&archive[1],
           "joint_archive":valid&archive[0]&archive[1],"joint_commit_proxy":valid&strict[0]&strict[1],
           "joint_strict_first_public":set()}
    outputs={}
    for h in [scope["main_horizon"],*scope["sensitivity_horizons"]]:
        priced=set(i for i in range(len(daily)-h-1) if all(x["close"] for x in daily[i:i+h+2]))
        for key, supported in masks.items():
            folds,eligible=[],[]
            candidate=supported&priced
            for start,end in zip(opens,[*opens[1:],None],strict=True):
                left=dates.index(start); right=dates.index(end) if end else len(dates)
                train=sum(i in candidate for i in range(max(0,left-2*h-1)))
                test=[i for i in range(left,max(left,right-h-1)) if i in candidate]
                active=test if train>=protocol["validation"]["stats"]["minimum_n"] else []
                eligible.extend(active)
                folds.append({"start":start,"complete":start in complete,"mature_train":train,"mature_test":len(test),
                              "scored":len(active),"separated":groups(active,h),"first":active[0] if active else None,
                              "last":active[-1] if active else None})
            sides=[]
            for threshold in scope["bands"]:
                episode_by_d={}
                last=None
                for i,row in enumerate(daily):
                    side = float(row["drawdown"])>=threshold if row["drawdown"] else None
                    if side!=last:
                        start=i
                        last=side
                    if side is not None:
                        episode_by_d[i]=(side,start)
                for side in (False,True):
                    points=[i for i in eligible if i in episode_by_d and episode_by_d[i][0]==side]
                    durations=Counter(episode_by_d[i][1] for i in points)
                    big=max(durations,key=lambda j:(durations[j],-j),default=None)
                    folds_s=[sum(dates[i]>=d['start'] and (j+1==len(opens) or dates[i]<opens[j+1]) for i in points)
                             for j,d in enumerate(folds)]
                    max_fold=max(range(len(folds)),key=lambda j:folds_s[j])
                    fold_start=opens[max_fold]
                    fold_end=opens[max_fold+1] if max_fold+1<len(opens) else "9999-12-31"
                    sides.append({"threshold":threshold,"side":"ge" if side else "lt","origins":len(points),
                                  "separated":groups(points,h),"events":len(durations),
                                  "largest_event_start":dates[big] if big is not None else None,
                                  "largest_event_share":durations[big]/len(points) if big is not None else None,
                                  "without_max_event":groups([i for i in points if episode_by_d[i][1]!=big],h),
                                  "without_max_fold":groups([i for i in points if not fold_start<=dates[i]<fold_end],h)})
            outputs[f"{h}/{key}"]={"total":len(eligible),"separated":groups(eligible,h),
                                    "complete_folds":sum(f["complete"] and f["separated"]>=2 for f in folds),
                                    "folds":folds,"threshold_sides":sides}
    old=outputs["30/parent"]
    if (old["total"],old["separated"],old["complete_folds"]) != (2342,77,1):
        raise ValueError("original C support did not reproduce")
    return outputs


def run(repo,out,code):
    store=Snapshot("origin",BRANCH)
    task=store.read(f"{task_path(PROJECT,TASK)}/task.json")
    if not task or task["author"]!="chatgpt-planning":
        raise ValueError("formal M3 Task missing")
    inputs=Inputs(repo)
    for link in task["source_refs"]:
        commit,path=link.split("/blob/",1)[1].split("/",1)
        inputs.fixed(commit,path,"Planning 固定依赖")
    scope=json.loads(inputs.fixed(code,SCOPE,"作用域与窗口预冻结"))
    protocol=json.loads(inputs.fixed(V3,f"{CURRENT}/artifacts/protocol.json","原 C 标签、训练与折界"))
    data=inputs.fixed(V3,f"{CURRENT}/factors/BTCUSDT.csv","BTCUSDT冻结公开日因子")
    clock,archive,strict=clocks(inputs,scope)
    window=calculate(data,protocol,scope,(archive,strict))
    limits=["M0的近钟记录需要相同版本首次公开与提交可见证据；归档可读性不能替代。",
            "资金费结算及标准化的发布时间字段只是时间代理，真实接收与规范化凭证另列。",
            "20/40/60 按生成日线的连续事件汇总。同一市场、阈值与重复区间彼此相关，前瞻0。",
            "本轮只做准入与协议，未拟合候选、算效果、补采或形成价格和仓位。"]
    manifest={"sources":list(inputs.pinned.values()),"data_window":"原C冻结到2026-12-09；现有活动清单UTC口径。",
              "assets":["BTCUSDT spot","BTCUSDT USD-M funding"],"visibility":"档案、近钟与严格可用分列。E2；独立前瞻0。"}
    metrics={"receipt-audit":{**clock,"local_source_sha256":inputs.local},
             "support-count":{"windows":window,"formal_effect_eligible":False,"independent_forward":0},
             "preregistration":scope}
    command=f"python -B -m research_hub.v4_m3 H:/Quant <empty-output-dir> --code {code}"
    report={**{k:task[k] for k in ("protocol_version","project_id","task_id","task_version")},
            "run_id":RUN,"code_commit":code,"data_manifest":manifest,"experiment_results":[
                {"experiment_id":x["experiment_id"],"outcome":"准入审计完成；正式效果受阻","metrics":metrics[x["experiment_id"]]}
                for x in task["experiments"]],
            "baseline_results":["波动率、下行波动率与EWMA是三个强对照；保留原价格趋势负面证据。"],
            "failed_experiments":["严格时点和成熟共同样本不足，正式30日效果未启动。"],
            "robustness_results":["逐阈值双侧、独立时间区间及删最大事件和验证折，并报告7/90日敏感性。"],
            "limitations":limits,"evidence_refs":[r["ref"] for r in manifest["sources"]],"reproduction_command":command}
    csvout=io.StringIO(newline="")
    writer=csv.writer(csvout,lineterminator="\n")
    writer.writerow(("window","scope_or_fold","side","mature_or_origins","separated","complete_folds_or_events",
                     "max_event_share","without_max_event","without_max_fold"))
    for key,row in window.items():
        writer.writerow((key,"all","",row["total"],row["separated"],row["complete_folds"],"","",""))
        for f in row["folds"]:
            writer.writerow((key,f["start"],"",f["scored"],f["separated"],f["complete"],"","",""))
        for f in row["threshold_sides"]:
            writer.writerow((key,f["threshold"],f["side"],f["origins"],f["separated"],f["events"],
                             f["largest_event_share"],f["without_max_event"],f["without_max_fold"]))
    for event in clock["bar_nearby_rows"]:
        writer.writerow(("nearby_quote",event["date"],event["raw_match"],event["close"],event["received"],
                         event["joined_commit"],event["first_public"],event["raw_hash"],event["strict"]))
    rows=window["30/joint_archive"]; actual=window["30/joint_strict_first_public"]
    readme=f"""# BTC v4.0 M3 出清与修复准入

本机冻结快照现货成交额近钟 {len(clock['bar_nearby_rows'])} 日，资金费近钟 {clock['funding_nearby_count']}/{clock['funding_rows']} 个。逐行回勘原行情载荷和规范化时点。严格首版共同原点 {actual['total']}；档案共同有 {rows['total']} 个可评分原点及 {rows['separated']} 个分离标签，结果保持档案等级。

[冻结任务](protocol.json) · [结构化证据](results.json) · [逐折及阈值证据](evidence.csv) · [数据清单](data_manifest.json) · [复算](reproduction.md) · [局限](limitations.md) · [候选账本](research_ledger.md)
"""
    files={"README.md":readme.encode(),"results.json":document(report),"protocol.json":document(task),
           "evidence.csv":csvout.getvalue().encode(),"data_manifest.json":document(manifest),
           "reproduction.md":f"# 复算\n\n签出 {code}，用原本机冻结 manifest 和原始载荷运行。\n\n    {command}\n".encode(),
           "limitations.md":("# 局限\n\n"+"".join(f"- {x}\n" for x in limits)).encode(),
           "research_ledger.md":("# 候选账本\n\nC1只研究下一完成时点之前已知的成交额异常，C2单独研究资金费回归中性。"
                                 "结算时点按8小时桶绑定原始载荷并保留1秒最大容差。原C三强基线、30日主期限、7/90仅敏感性。"
                                 "正式拟合申请需通过32标签、2完整折、5%经济门槛与独立时点，并由Planning批准。".encode())}
    sealed,_=bundle(task,files,seal=True)
    out.mkdir(parents=True,exist_ok=False)
    for name,raw in sealed.items():
        (out/name).write_bytes(raw)
    print(document({"m30_archive":rows["total"],"m30_spans":rows["separated"],"m30_strict":actual["total"],
                    "nearby_quotes":len(clock["bar_nearby_rows"]),"exact_quote_rows":clock["bar_match_rows"],
                    "exact_funding_rows":clock["funding_match_rows"]}).decode(),end="")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--code",required=True)
    a=p.parse_args()
    if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()!=a.code:
        raise ValueError("use pinned code")
    run(a.archive,a.output,a.code)
