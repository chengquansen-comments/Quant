"""Construct the S0 historical episode inventory from pinned archives."""
import argparse
import csv
import io
import json
import math
import subprocess
from collections import Counter
from datetime import date, datetime, timedelta
from itertools import product
from pathlib import Path

from .contracts import document
from .evidence import bundle
from .gitstore import Snapshot
from .state import task_path
from .v4_m0 import BRANCH, CURRENT, PROJECT, V3, Inputs
from .v4_m1 import local_dates, records_from_catalog
from .v4_m2 import calendar

TASK = "v4-1-cycle-scenario-design"
RUN = "cycle-scenarios-v4-1-s0-01"
SPEC = "research_hub/v41_s0_design.json"
M1 = "a9ab7358a12671c92847b96bdbc2e3891380740e"
M2 = "2b4e690089d9778fd320036da1a250ce7438155b"
M3 = "930260efe6d0b727877fc1b2fb7ebfd2fe31f6c4"
RECENT = "aef672b602cc3787eba61cdb295865670e6a4f9e"
DAY = timedelta(days=1)
U = "unknown"
DFF = "data/local/market_research/classic_all_weather/risk-parity-v5_0_0/fred_dff.csv"


def capture(inputs, sha, task, run, name, scope):
    return inputs.fixed(sha, f"{task_path(PROJECT,task)}/runs/{run}/{name}", scope)


def rows(raw):
    return list(csv.DictReader(io.StringIO(raw.decode())))


def metrics(raw):
    return {item["experiment_id"]: item["metrics"] for item in json.loads(raw)["experiment_results"]}


def month(day):
    return day.year*12+day.month-1


def first(index):
    return date(index//12,index%12+1,1)


def event(id_,kind,start,stop,detail):
    return {"event_id":id_,"kind":kind,"start":start,"stop":stop,"detail":detail}


def segment(ordered,kind,prefix):
    events=[]
    for index,direction in sorted(ordered.items()):
        if direction is None:
            continue
        start,stop=first(index+1),first(index+2)-DAY
        previous=events[-1] if events else None
        if previous and previous["detail"]["direction"]==direction and previous["stop"]==start-DAY:
            previous["stop"]=stop
            previous["detail"]["month_count"]+=1
        else:
            events.append(event(f"{prefix}-{len(events)+1:02}",kind,start,stop,
                                {"direction":direction,"month_count":1}))
    return events


def month_tapes(inputs, csv_bytes, checksums):
    # The exact selected rows came from the M1 monthly audit. Retrieve their
    # observed values from the unchanged local M1 source keys.
    original,_,_,_=records_from_catalog(inputs)
    original.update(local_dates(inputs))
    dff_rows=rows(inputs.read(DFF))
    if any(checksums.get(p)!=h for p,h in inputs.local.items()):
        raise ValueError("the M1 local source digests no longer match")
    values={k:{(d.isoformat(),v):n for d,v,n,_,_ in records} for k,records in original.items()}
    table,coverage={},Counter()
    for row in rows(csv_bytes):
        if row["mode"]!="P":
            continue
        slots=table.setdefault(month(date.fromisoformat(row["month_end"])),{})
        if row["status"]=="fresh":
            name=row["series"]
            key=(row["observation"],row["vintage"])
            slots[name]={"value":values[name][key],"observation":key[0],"vintage":key[1],
                         "public_cutoff_proxy_utc":row["public_utc"]}
            coverage[name]+=1
    proxy={}
    for i,current in table.items():
        older=table.get(i-3,{})
        if all(k in current and k in older for k in ("DGS10","USD")):
            rate=current["DGS10"]["value"]-older["DGS10"]["value"]
            fx=math.log(current["USD"]["value"]/older["USD"]["value"])
            direction="improving" if rate<0 and fx<0 else "deteriorating" if rate>0 and fx>0 else None
            proxy[i]={"direction":direction,"dgs10_pct_points":rate,"usd_log_change":fx,
                      "basis":"M1 public-as-of, 3-month endpoint sign check",
                      "current":{k:current[k] for k in ("DGS10","USD")},
                      "three_months_prior":{k:older[k] for k in ("DGS10","USD")}}
    dff={}
    for row in dff_rows:
        d=date.fromisoformat(row["observation_date"])
        if row["DFF"] and (d+DAY).month!=d.month:
            dff[month(d)]=float(row["DFF"])
    moves={}
    for i,value in dff.items():
        if i-1 in dff:
            diff=round(value-dff[i-1],7)
            moves[i]={"delta_pct_points":diff,"direction":"loosening" if diff<=-.25 else "tightening" if diff>=.25 else None}
    events=segment({i:r["direction"] for i,r in proxy.items()},"financial_public_proxy","FIN")
    events+=segment({i:r["direction"] for i,r in moves.items()},"policy_dff_archive","DFF")
    return table,proxy,moves,dict(coverage),events


def halving_windows(daily,halvings):
    edges=[min(daily),*(date.fromisoformat(d) for d in halvings),max(daily)+DAY]
    return [event(f"HALV-{i}","btc_halving_interval",a,b-DAY,
                  {"window":"left_truncated" if i==0 else "right_truncated" if i==4 else "complete",
                   "actual_halving_day":a.isoformat() if i else None,
                   "first_day_for_new_phase":(a+DAY).isoformat() if i else None,
                   "reference_observations":sum(x is not None for d,x in daily.items() if a<=d<b)})
            for i,(a,b) in enumerate(zip(edges,edges[1:]))]


def drawdown_events(items):
    clusters,seen=[],set()
    for row in sorted(items,key=lambda r:(r["start"],r["end"],r["asset"],r["threshold"],int(r["episode_id"]))):
        a,b=date.fromisoformat(row["start"]),date.fromisoformat(row["end"])
        identity=f"{row['asset']}/{row['threshold']}/{row['episode_id']}"
        if identity in seen or b<a:
            raise ValueError("invalid M2 episode key or range")
        seen.add(identity)
        detail={"key":identity,"start":row["start"],"end":row["end"],"end_reason":row["end_reason"],
                "followup":row["followup"],"new_low_day":row["new_low_day"] or None,
                "lowest_completed_close_ex_post":float(row["lowest_close"]),
                "known_entry_drawdown":float(row["dd_at_entry"])}
        if clusters and a<=clusters[-1]["stop"]:
            clusters[-1]["stop"]=max(clusters[-1]["stop"],b)
            clusters[-1]["detail"]["members"].append(detail)
        else:
            clusters.append(event(f"DD-{len(clusters)+1:02}","btc_drawdown_cluster",a,b,{"members":[detail]}))
    if sum(len(g["detail"]["members"]) for g in clusters)!=len(items):
        raise ValueError("membership mapping does not cover all original episodes")
    return clusters


def nber_events(macro):
    notice={x["turning_month"]:x["announced_on"] for x in macro["announcement_delay"]}
    out=[]
    for row in macro["chronology"]["post_1945_recessions"]:
        a,b=(date.fromisoformat(row[k]+"-01") for k in ("peak","trough"))
        out.append(event("NBER-"+row["peak"],"nber_retrospective",a,first(month(b)+1)-DAY,
                         {**row,"peak_announced":notice.get(row["peak"]),"trough_announced":notice.get(row["trough"]),
                          "time_precision":"calendar_month","label_usage":"retro_only"}))
    return out


def decorate(events,daily,monthly,finance,moves,near,halvings):
    output=[]
    for e in sorted(events,key=lambda e:(e["start"],e["kind"],e["event_id"])):
        start,stop=e["start"],e["stop"]
        idx=month(start+DAY)-1
        btc=daily.get(start)
        lane=monthly.get(idx,{})
        contexts=[g["event_id"] for g in halvings if g["start"]<=stop and start<=g["stop"]]
        nber=[g["event_id"] for g in events if g["kind"]=="nber_retrospective" and
              g["event_id"]!=e["event_id"] and g["start"]<=stop and start<=g["stop"]]
        grade="E1-retrospective" if e["kind"] in ("nber_retrospective","policy_dff_archive") else "E2-descriptive"
        output.append({
            "event_id":e["event_id"],"kind":e["kind"],"start":start.isoformat(),"end_inclusive":stop.isoformat(),
            "date_precision":"month" if e["kind"]=="nber_retrospective" else "utc_day_window",
            "btc_intervals_overlapped":contexts,"btc_known_halving_age":btc["age"] if btc else None,
            "as_of_btc_archive":{"drawdown":btc["dd"],"underwater_days":btc["water"],"sma365_log_ratio":btc["sma_log_ratio"]} if btc else None,
            "as_of_valuation_strict":U,"macro_completed_month":first(idx).isoformat()[:7],
            "macro_activity_public":{k:lane[k] for k in ("GDP","CPI") if k in lane} or U,
            "macro_policy_actual":U,"policy_expectations":U,
            "macro_finance_public":finance.get(idx) or U,"macro_finance_strict":U,
            "B_btc_risk":U,"C_repair":U,"capitulation":U,
            "capitulation_archive_receipt_days":[d for d in near if start.isoformat()<=d<=stop.isoformat()],
            "information_at_cutoff":{"btc":"original time-gated daily archive proxy" if btc else U,"macro":"M1 selected public versions only"},
            "retrospective":{"nber_overlaps":nber,"dff_change":moves.get(idx),"event_detail":e["detail"]},
            "counterexample_or_gap":"90日内再创新低按成员保存；深回撤不确认低风险。" if e["kind"]=="btc_drawdown_cluster"
                else "证据时钟缺项和事件重合可否定简单同步假设。",
            "source_ids":{"btc":"v3-frozen","event_family":e["kind"],"context":"v4-M1/M2/M3-frozen"},
            "evidence_grade":grade,
        })
    return output


def scenario_matrix(scope,events):
    dimensions=scope["dimensions"]
    partial=Counter()
    matched={}
    for e in events:
        macro=e["macro_finance_public"]
        a=macro.get("direction") if isinstance(macro,dict) else None
        if a:
            partial[a]+=1
        if a and e["B_btc_risk"]!=U and e["C_repair"]!=U:
            matched.setdefault((a,e["B_btc_risk"],e["C_repair"]),[]).append(e["event_id"])
    scenarios=[]
    for a,b,c in product(dimensions["A"],dimensions["B"],dimensions["C"]):
        scenarios.append({
            "scenario_id":f"{a}-{b}-{c}","A":a,"B":b,"C":c,
            "mechanism":[("融资与需求环境改善" if a=="improving" else "融资约束增加"),
                         ("估值与行为风险已经释放" if b=="low" else "估值或拥挤风险仍待释放"),
                         ("新增买方有合格确认" if c=="present" else "合格完整记录未显示确认")],
            "observable_conditions":{"A":"利率与美元同向变化且版本合规","B":"独立估值/行为代理达到相应高低",
                                     "C":"独立合规修复代理，完整负向证据方可记无"},
            "theoretical_path":"有确认时核查持续及反转" if c=="present" else "等待确认，反弹可能再次失败",
            "historical_full_matches":matched.get((a,b,c),[]),"shared_A_partial_anchor_count":partial[a],
            "support":"A的方向锚共享在相同方向四格；这不是该格的独立联合支持。",
            "counterevidence":"M2 退出后再低、M3无严格共同窗，单轴难以解释联合状态。",
            "transition":"新周期满足三轴独立时点后转换，缺失则回到未知。",
            "failure":"版次断裂、主导事件剔除后支持消失或多轴由同一价格重复编码。",
            "missing":"独立BTC估值/行为与修复时点；历史空位留空。","probability":None})
    full=sum(len(x) for x in matched.values())
    return scenarios,{"partial_A_anchors":dict(partial),"at_least_one_unknown":len(events)-full,"full":full}


def program(inputs, code):
    scope=json.loads(inputs.fixed(code,SPEC,"运行前冻结的事件、时钟、情景和压力测试方案"))
    original=json.loads(inputs.fixed(V3,f"{CURRENT}/artifacts/protocol.json","旧时钟、减半与回撤分层"))
    prices=json.loads(inputs.fixed(V3,f"{CURRENT}/artifacts/btc_prices.json","BTC两个原冻结价格档案"))
    daily=calendar(prices["BTC-REF"],original["halvings"])
    m1=capture(inputs,M1,"v4-m1-macro-clock-and-mechanism","multiscale-v4-m1-01","results.json","M1宏观时点与事件结果")
    m1_data=metrics(m1)
    m1_rows=capture(inputs,M1,"v4-m1-macro-clock-and-mechanism","multiscale-v4-m1-01","evidence.csv","M1逐月公开/接收选版")
    m2_rows=capture(inputs,M2,"v4-m2-btc-reset-description","multiscale-v4-m2-01","evidence.csv","M2全部20/40/60%回撤随访")
    m2_data=metrics(capture(inputs,M2,"v4-m2-btc-reset-description","multiscale-v4-m2-01","results.json","M2事前规则与各折反例"))
    m3_data=metrics(capture(inputs,M3,"v4-m3-recovery-clock-preregistration","multiscale-v4-m3-01","results.json","M3载荷、接收时点与旧风险证据"))
    ld=json.loads(inputs.fixed(RECENT,"research_hub/projects/crypto-cycle-surface/research/risk-lens-transfer-v1/results.json",
                               "原价格趋势两档案的负面对照"))
    monthly,fin,moves,monthly_counts,macro_events=month_tapes(inputs,m1_rows,m1_data["candidate-freeze"]["local_source_sha256"])
    halvings=halving_windows(daily,original["halvings"])
    raw=rows(m2_rows)
    clusters=drawdown_events(raw)
    nber_data=m1_data["cycle-mechanism"]
    economic=nber_events(nber_data)
    all_events=halvings+clusters+economic+macro_events
    # The final monthly proxy may start in December, but the audited archive
    # cannot classify events after the frozen 9 December BTC cutoff.
    cutoff=date.fromisoformat(scope["archive_cutoff"])
    events=[]
    for e in all_events:
        if e["start"]>cutoff:
            continue
        if e["stop"]>cutoff:
            e["stop"]=cutoff
            e["detail"]["archive_end_censored"]=True
        events.append(e)
    near=[x["date"] for x in m3_data["receipt-audit"]["bar_nearby_rows"]]
    records=decorate(events,daily,monthly,fin,moves,near,halvings)
    scenarios,coverage=scenario_matrix(scope,records)
    repeat=[e["event_id"] for e in clusters if any(m["followup"]=="new_low" for m in e["detail"]["members"])]
    partial=[e["event_id"] for e in records if e["kind"]=="btc_drawdown_cluster" and
             isinstance(e["macro_finance_public"],dict) and e["macro_finance_public"]["direction"]=="deteriorating" and
             e["as_of_btc_archive"] and e["as_of_btc_archive"]["drawdown"]>=.6]
    # Preserve negative and missing cases, even when no candidate matches an
    # intended joint situation.
    evidence={
        "inventory_counts":dict(Counter(e["kind"] for e in records)),"m2_event_member_rows":len(raw),
        "m2_event_member_strata":{"/".join(k):sum(x["asset"]==k[0] and x["threshold"]==k[1] for x in raw)
                                   for k in sorted({(r["asset"],r["threshold"]) for r in raw})},
        "m2_complete_ref_60_each":m2_data["cycle-description"]["records"]["BTC-REF"]["thresholds"]["0.6"]["complete_window_results"],
        "new_low_cluster_ids":repeat,"deep_and_financial_tightening_cluster_anchors":partial,
        "nber_complete_cycles_inside_btc":nber_data["chronology"]["complete_trough_cycles_in_btc_reference_window"],
        "open_nber_post_2020_overlay":{"halvings":["2020-05-11","2024-04-20"],"reference_trough":"2020-04",
                                      "scope":"both fall after latest trough in the frozen label archive; no verified policy or causal regime equivalence"},
        "historical_policy_expectations_with_clock":0,"economic_activity_labels":"NBER separate from GDP/CPI as of.",
        "public_coverage_anchor_counts":monthly_counts,"records":records,
        "source_local_digests":inputs.local,
    }
    pressure=[]
    anchors=[["HALV-3","HALV-4"],repeat,
             [x["event_id"] for x in records if x["kind"]=="btc_drawdown_cluster" and x["capitulation_archive_receipt_days"]],
             [x["event_id"] for x in macro_events if x["kind"]=="policy_dff_archive" and x["detail"]["direction"]=="loosening"],
             partial,[x["event_id"] for x in macro_events if x["kind"]=="financial_public_proxy"]]
    event_ids={x["event_id"] for x in records}
    for raw_p, linked in zip(scope["stress"],anchors,strict=True):
        id_,name,changed,held,history,weakness,measures=raw_p
        pressure.append({"id":id_,"scenario":name,"changes":changed,"holds_fixed":held,"archive_link":history,
                         "linked_event_ids":[x for x in linked if x in event_ids],
                         "failure_mode":weakness,"future_measures":measures,"executed":False,
                         "limits":"历史链接只作索引；不推断发生概率、预测增量、预期收益或最优敞口。"})
    routes=[]
    for name,known,source,missing,maturity in scope["routes"]:
        routes.append({"input":name,"current":known,"reusable":known,"potential_source":source,
                       "version_clock_requirements":missing,"first_possible_maturity":maturity,
                       "cost_permission":"待核；本轮仅设计，若付费、增量留存或独立前瞻须另行授权。",
                       "independent_cycle_constraint":"合法版本重构只改善覆盖；新增档案不能快速创造独立四年或八年事件。"})
    take={
        "event-matrix":evidence,
        "scenario-design":{"cases":scenarios,"coverage":coverage,"counterexamples":scope["counterexamples"],
                           "pressure_design":pressure,"capitulation_separate":True},
        "evidence-rebuild":{"routes":routes,
                            "capture_schema":["source","series","observation_start_utc","observation_end_utc","version",
                                              "source_release_utc","first_received_utc","raw_sha256","commit_id","visible_at_utc"],
                            "clock_grades":["public-as-of","strict-as-of","archive-only","independent-forward"],
                            "authorization_required":["any backfill acquisition","forward collection","paid source"],
                            "collection_started":False},
        "next-gates":{"design":scope["next_gates"],"prior_365":"CLOSED_8_OF_12","M1_complete_cycles_required":2,
                      "M3_separated_complete_required":[32,2],"M3_economic_improvement_min":0.05,
                      "negative_trend_effects":{key:[x["relative_improvement"] for x in value] for key,value in ld["scopes"].items()},
                      "independent_forward":0,"effect_fitted":False},
    }
    return take


def write_pack(inputs, output, code, task, data):
    command=f"python -B -m research_hub.v41_s0 H:/Quant <empty-output-dir> --code {code}"
    manifest={"sources":list(inputs.pinned.values()),"data_window":"BTC到2026-12-09；宏观沿M1冻结月末；NBER战后事后周期。",
              "assets":["BTC-REF","BTCUSDT","NBER","DGS10","USD","DFF","GDP","CPI"],"visibility":"E1/E2描述；公开版本、严格接收、事后标签分列；独立前瞻0。"}
    limits=["M1公共方向只作三月符号观察，不验证 M-C 分数或严格历史金融状态。",
            "深回撤只说明累计价格位置。90日新低反例是未来档案标签，无法当实时估值或市场底部。",
            "同一BTC行情、回撤阈值、连续时段及宏观覆盖窗口彼此依赖，全部情景保持未分配概率。",
            "DFF为已见观察代理，NBER为事后经济活动标签；当前没有对齐政策期货与公告来判断领先。",
            "固定压力测试只设计；未来输入补齐也需真实独立周期、前瞻与合规时钟。"]
    full_event_data=data["event-matrix"]
    compact={key:value for key,value in full_event_data.items() if key!="records"}
    compact["complete_event_matrix"]={"file":"evidence.csv","json_column":"full_event_json","rows":len(full_event_data["records"])}
    result_metrics={**data,"event-matrix":compact}
    report={**{k:task[k] for k in ("protocol_version","project_id","task_id","task_version")},
            "run_id":RUN,"code_commit":code,"data_manifest":manifest,
            "experiment_results":[{"experiment_id":x["experiment_id"],"outcome":"冻结档案描述或协议设计完成",
                                    "metrics":result_metrics[x["experiment_id"]]} for x in task["experiments"]],
            "baseline_results":["保留纯回撤、SMA365偏离、水下、四年减半先验及固定96月安慰剂。",
                                "Vol30、Down30、EWMA和已失败的价格趋势对照留至合规未来设计。"],
            "failed_experiments":["v3 365日8<12已结案；M1宏观严格共同和BTC完整NBER同窗为0。",
                                  "M2描述不能确认风险底部；M3严格共同0、合格完整折1，正式效果未准入。"],
            "robustness_results":["M2全事件而非筛成功个案；合并跨阈值/交易所同日重叠并保留成员。",
                                  "最低风险、出清、修复、政策预期没有合规时点时保留未知；不估概率。"],
            "limitations":limits,"evidence_refs":[r["ref"] for r in manifest["sources"]],
            "reproduction_command":command}
    evidence=data["event-matrix"]
    matrix=data["scenario-design"]
    counts=evidence["inventory_counts"]
    rows_out=io.StringIO(newline="")
    writer=csv.writer(rows_out,lineterminator="\n")
    writer.writerow(("kind","id","start","end_inclusive","btc_halving_intervals","dd","fin_a","btc_risk_b","repair_c",
                     "capitulation","nber_retro_context","m2_members","evidence_grade","full_event_json"))
    for r in evidence["records"]:
        fin=r["macro_finance_public"]
        members=r["retrospective"]["event_detail"].get("members",[])
        writer.writerow((r["kind"],r["event_id"],r["start"],r["end_inclusive"],"|".join(r["btc_intervals_overlapped"]),
                         (r["as_of_btc_archive"] or {}).get("drawdown"),
                         fin.get("direction") if isinstance(fin,dict) else U,r["B_btc_risk"],r["C_repair"],
                         r["capitulation"],"|".join(r["retrospective"]["nber_overlaps"]),
                         "|".join(m["key"] for m in members),r["evidence_grade"],
                         json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True)))
    readme=f"""# BTC v4.1 S0 多尺度周期情景

{TASK}/v1，运行 {RUN}。只读固定档案。事件矩阵、八格情景、六项压力设计和逐项证据补齐路线见下列产物。

- 记录 {counts['btc_halving_interval']} 个减半日期窗，包括三段完整与两端截断。M2 的 {evidence['m2_event_member_rows']} 条20/40/60%原事件全部映射到 {counts['btc_drawdown_cluster']} 个重叠连通段。两行情源为同一市场，连通段也未宣称独立。
- 宏观分列 {counts.get('nber_retrospective',0)} 个战后 NBER 事后衰退、{counts.get('policy_dff_archive',0)} 段 DFF 观察代理及 {counts.get('financial_public_proxy',0)} 段公共金融方向代理。BTC 同窗完整 NBER 周期为 {evidence['nber_complete_cycles_inside_btc']}。
- 八种情景中确认有三轴联合历史事件的格子为 {sum(bool(r['historical_full_matches']) for r in matrix['cases'])}。B 内生估值与 C 修复均保持未知；A 的公开方向或现金市场回看不能补齐。保留 {len(evidence['new_low_cluster_ids'])} 个含原随访再低反例的重叠连通段。
- 压力测试只设计。S1仅在正式Planning Task和限定历史复核范围内进行，新增数据、前瞻及正式效果另行授权或验收。

[Task 协议](protocol.json) · [情景、压力和覆盖摘要](results.json) · [逐事件完整矩阵 CSV](evidence.csv) · [来源](data_manifest.json) · [复算](reproduction.md) · [局限](limitations.md) · [研究账本](research_ledger.md)
"""
    ledger="""# S0 研究账本

12 月 5 日原文将活动、投降和方向区分，0.9 为专有分数实例，且有早到、晚到和其他误报。12 月 7 日讨论低风险增加投入、中性区与现金储备，也保留反弹后更低价的路径。12 月 8 日分开技术资本形成、货币政策、流动性和人类行为，提出经济周期可能跨两次 BTC 四年波动。相关内容均有冻结锚点及反例，属于研究命题。

同一市场的回撤事件做连通合并；独立坐标未确认时保留空格。事件的已知截面、事后低点和缺失分开。DFF 月末动作代理及 NBER 事后标签只作机制索引。两次减半位于最后一条 NBER 谷底之后的开放区间，这只是档案的共窗事实。

[12月5日第11–31行](https://github.com/chengquansen-comments/Quant/blob/684ef04b0603795e9346810d1030267bbb66d239/docs/research/cowen/cowen1205.md#L11-L31) · [12月7日第21–96与301–339行](https://github.com/chengquansen-comments/Quant/blob/684ef04b0603795e9346810d1030267bbb66d239/docs/research/cowen/cowen1207.md#L21-L96) · [12月8日第281–303、316–449与630–664行](https://github.com/chengquansen-comments/Quant/blob/684ef04b0603795e9346810d1030267bbb66d239/docs/research/cowen/cowen1208.md#L630-L664)

S1 须在固定全集下验证机制能否被反例推翻。M1 至少两段完整周期及 M3 的 32 标签、2 完整折、5% 与统计门槛继续生效。原 365 日保持结案；真实独立前瞻为 0。
"""
    files={"README.md":readme.encode(),"results.json":document(report),"protocol.json":document(task),
           "evidence.csv":rows_out.getvalue().encode(),"data_manifest.json":document(manifest),
           "reproduction.md":f"# 复算\n\n签出代码 {code}、准备 Python、DuckDB、Research Hub 依赖。以原冻结本机归档运行\n\n    {command}\n\n脚本逐项对照本地宏观源与 M1 哈希。evidence.csv 的 full_event_json 列含每一事件的完整结构化记录，包含成员、可见时点与事后标签。".encode(),
           "limitations.md":("# 局限\n\n"+"".join(f"- {x}\n" for x in limits)).encode(),"research_ledger.md":ledger.encode()}
    verified,_=bundle(task,files,seal=True)
    output.mkdir(parents=True,exist_ok=False)
    for name,raw in verified.items():
        (output/name).write_bytes(raw)
    print(document({"counts":counts,"members":evidence["m2_event_member_rows"],"new_low":len(evidence["new_low_cluster_ids"]),
                    "alignment":matrix["coverage"],"results_bytes":len(files["results.json"])}).decode(),end="")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--code",required=True)
    args=parser.parse_args()
    if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()!=args.code:
        raise ValueError("use pinned audit code")
    inputs=Inputs(args.archive)
    snapshot=Snapshot("origin",BRANCH)
    task=snapshot.read(f"{task_path(PROJECT,TASK)}/task.json")
    if not task or task["author"]!="chatgpt-planning" or task["objective_version"]!="v4.1":
        raise ValueError("formal Planning Task missing")
    for link in task["source_refs"]:
        sha,path=link.split("/blob/",1)[1].split("/",1)
        inputs.fixed(sha,path,"固定规划和既有研究裁决")
    write_pack(inputs,args.output,args.code,task,program(inputs,args.code))
