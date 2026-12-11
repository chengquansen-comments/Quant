"""BTC v4 M1. Audit release clocks and cycle windows without fitting effects."""
import argparse
import csv
import io
import json
import math
import subprocess
from calendar import monthrange
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

from .contracts import document
from .evidence import bundle
from .gitstore import Snapshot
from .state import task_path
from .v4_m0 import BRANCH, CURRENT, LIMIT, NEW_INPUTS, OLD_INPUTS, PROJECT, V3, Inputs, nber, sha

TASK = "v4-m1-macro-clock-and-mechanism"
RUN = "multiscale-v4-m1-01"
NY = ZoneInfo("America/New_York")
FIRST = date(1990, 1, 1)
LAST = date(2026, 11, 30)
AGE = {"GDP": 165, "CPI": 75, "DGS10": 10, "USD": 10, "WALCL": 14}
REPORTS = {
    "2001-03": "2001-11-26", "2001-11": "2003-07-17",
    "2007-12": "2008-12-01", "2009-06": "2010-09-20",
    "2020-02": "2020-06-08", "2020-04": "2021-07-19",
}


def utc(v):
    return datetime.fromtimestamp(v / 1000, timezone.utc) if v is not None else None


def midnight_next(vintage):
    day = date.fromisoformat(vintage) + timedelta(days=1)
    return datetime.combine(day, time(), NY).astimezone(timezone.utc)


def months(first, last):
    cursor = first
    while cursor <= last:
        end = cursor.replace(day=monthrange(cursor.year, cursor.month)[1])
        yield end
        cursor = end + timedelta(days=1)


def local_dates(inputs):
    gdp = json.loads(inputs.read(f"{NEW_INPUTS}/gdp_vintage.json"))["observations"]
    cpi = [row for part in json.loads(inputs.read(f"{OLD_INPUTS}/CPIAUCNS_initial.json"))
           for row in part["response"]["observations"]]
    out = {}
    for name, rows in (("GDP", gdp), ("CPI", cpi)):
        observations = {}
        for row in rows:
            if row["value"] == ".":
                continue
            item = (date.fromisoformat(row["date"]), row["realtime_start"], float(row["value"]), None, None)
            key = item[0]
            if key not in observations or item[1] < observations[key][1]:
                observations[key] = item
        out[name] = list(observations.values())
    return out


def records_from_catalog(inputs):
    path = "data/local/data_center/normalized/manifest.json"
    snapshot = json.loads(inputs.read(path))
    receipts = json.loads(inputs.read("data/local/data_center/checkpoints/honghao2027/committed.json"))
    base = inputs.repo / "data/local/data_center"
    with duckdb.connect(":memory:") as db:
        db.read_parquet([str(base / p) for p in snapshot["files"]["observations"]]).create_view("obs")
        rows = db.execute("""
            select series,observation_time,vintage_start,value,published_at,collected_at,available_at,raw_ref
            from obs where source = 'honghao2027_alfred' and quality='PASS'
              and visibility='ALFRED_DATE_ONLY_CONSERVATIVE'
              and series in ('HH2027__DGS10','HH2027__DTWEXBGS','HH2027__WALCL')
              and collected_at <= ?
            order by series,observation_time,vintage_start,collected_at,revision,raw_ref
        """, [LIMIT]).fetchall()
    inputs.read(path)
    names = {"HH2027__DGS10": "DGS10", "HH2027__DTWEXBGS": "USD", "HH2027__WALCL": "WALCL"}
    result, delta, seen = {name: [] for name in names.values()}, {name: set() for name in names.values()}, {}
    earliest = {}
    for series, obs, vintage, value, published, collected, available, raw_ref in rows:
        name = names[series]
        key = (name, obs, vintage)
        if key in seen and seen[key] != value:
            raise ValueError("unresolved values on an identical observation and vintage")
        if key in seen or value is None or not math.isfinite(value):
            continue
        seen[key] = value
        day = utc(obs).date()
        release = midnight_next(vintage)
        committed = receipts.get(raw_ref)
        local = utc(max(collected, available or 0, committed)) if collected and available and committed else None
        result[name].append((day, vintage, value, utc(collected), local))
        original = utc(published)
        delta[name].add(int((release - original).total_seconds()) if original else None)
        if name not in earliest or release < earliest[name]["release"]:
            earliest[name] = {"release": release, "new_york_utc": release.isoformat(),
                              "archived_publication_utc": original.isoformat() if original else None,
                              "vintage": vintage, "observation": day.isoformat()}
    for record in earliest.values():
        record.pop("release")
    return result, earliest, {key: sorted(v, key=str) for key, v in delta.items()}, snapshot["generation"]


def monthly_origins(series):
    outputs, coverage = [], {}
    for name, rows in series.items():
        prepared = []
        revisions = {}
        for obs, vintage, value, collected, local in rows:
            publish = midnight_next(vintage)
            operational = max(publish, local) if local and collected else None
            prepared.append((obs, publish, vintage, value, collected, operational))
            revisions.setdefault(obs, set()).add(vintage)
        impact = {key: {"available": [], "before_first": 0, "stale": 0} for key in ("public-as-of", "strict-as-of")}
        for month in months(FIRST, LAST):
            cutoff = datetime.combine(month + timedelta(days=1), time(0, 15), timezone.utc)
            for mode, phase in (("public-as-of", 1), ("strict-as-of", 5)):
                choice = max((r for r in prepared if r[0] <= month and r[phase] and r[phase] <= cutoff),
                             key=lambda r: (r[0], r[1]), default=None)
                if not choice:
                    impact[mode]["before_first"] += 1
                    outputs.append((month, name, mode[0].upper(), "", "", "", "", "", "", "", "none"))
                    continue
                obs, publish, vintage, value, collected, operational = choice
                age = (month - obs).days
                status = "fresh" if age <= AGE[name] else "stale"
                if status == "fresh":
                    impact[mode]["available"].append(month.isoformat()[:7])
                else:
                    impact[mode]["stale"] += 1
                known = sum(r[0] == obs and r[phase] and r[phase] <= cutoff for r in prepared if r[phase] is not None)
                outputs.append((month, name, mode[0].upper(), obs, vintage, publish.strftime("%Y-%m-%d %H:%M"),
                                collected.strftime("%Y-%m-%d %H:%M") if collected else "",
                                operational.strftime("%Y-%m-%d %H:%M") if operational else "",
                                age, known, status))
        coverage[name] = {"age_limit_days": AGE[name], "distinct_local_observation_dates": len(revisions),
                          "observed_first": min(revisions).isoformat(), "observed_last": max(revisions).isoformat(),
                          "first_public_proxy": min(row[1] for row in prepared).isoformat(),
                          "clock": impact}
    return outputs, coverage


def full_cycles(macro, points):
    troughs = [entry["trough"] for entry in macro["post_1945_recessions"]]
    return [[a, b] for a, b in zip(troughs, troughs[1:])
            if {m.isoformat()[:7] for m in months(date.fromisoformat(a+"-01"),
                                                  date.fromisoformat(b+"-01")-timedelta(days=1))} <= points]


def event_archives(inputs, prices):
    sample = {}
    lock = json.loads(inputs.read(f"{NEW_INPUTS}/manifest.json"))
    for asset in ("SPY", "TLT", "GLD", "DBC"):
        path = f"{NEW_INPUTS}/{asset}.json"
        raw = inputs.read(path)
        if sha(raw) != lock["files"][f"{asset}.json"]["sha256"]:
            raise ValueError("event price source differs from its archive")
        market = json.loads(raw)["chart"]["result"][0]
        dates = [utc(x * 1000).date() for x in market["timestamp"]]
        series = market["indicators"]
        sample[asset] = (dict(zip(dates, series["quote"][0]["close"], strict=True)),
                         dict(zip(dates, series["adjclose"][0]["adjclose"], strict=True)))
    sample["BTC-REF"] = ({date.fromisoformat(day): value for day, value in prices["BTC-REF"].items()}, {})
    result = {}
    for first, last in (("2001-03", "2001-11"), ("2007-12", "2009-06"), ("2020-02", "2020-04")):
        def closing(tape, month):
            return max(((day, val) for day, val in tape.items() if day.isoformat().startswith(month) and val and val > 0),
                       default=(None, None))
        grouped = {}
        for asset, (cash, adjusted) in sample.items():
            output = {}
            for label, tape in (("price_return", cash), ("adjusted_close_total_return_proxy", adjusted)):
                a, b = closing(tape, first), closing(tape, last)
                output[label] = {"first": str(a[0]), "last": str(b[0]), "return": b[1] / a[1] - 1} if a[1] and b[1] else None
            grouped[asset] = output
        result[first + "/" + last] = grouped
    return result


def run(repo, output, code):
    inputs = Inputs(repo)
    store = Snapshot("origin", BRANCH)
    task = store.read(f"{task_path(PROJECT,TASK)}/task.json")
    if not task or task["author"] != "chatgpt-planning":
        raise ValueError("formal Planning M1 task required")
    for link in task["source_refs"]:
        left, right = link.split("/blob/", 1)[1].split("/", 1)
        inputs.fixed(left, right, "冻结 Planning 依赖")
    p = json.loads(inputs.fixed(V3, f"{CURRENT}/artifacts/btc_prices.json", "BTC UTC 冻结价格"))
    macro = nber(inputs, date.fromisoformat(min(p["BTC-REF"])))
    series, prior_clocks, offset, generation = records_from_catalog(inputs)
    series.update(local_dates(inputs))
    columns, coverage = monthly_origins(series)
    clock = {"origins": len(list(months(FIRST,LAST))), "month_close": "下月首日00:15 UTC",
             "series": coverage, "normalized_snapshot": generation, "source_clock_reference": prior_clocks,
             "ny_minus_archived_seconds": offset,
             "walcl_reconciliation": "相同日期级档案的 America/New_York 次日午夜比原 America/Chicago 次日午夜早一小时。均为代理时间，无小时级真实发布凭证。"}
    overlap = {}
    for tier in ("public-as-of", "strict-as-of"):
        for scope, names in (("activity_growth_inflation", ("GDP", "CPI")),
                             ("financial_conditions", ("DGS10", "USD")), ("joint_four", ("GDP", "CPI", "DGS10", "USD"))):
            points = set.intersection(*(set(coverage[n]["clock"][tier]["available"]) for n in names))
            overlap[f"{tier}/{scope}"] = {"available_months": len(points), "first": min(points,default=None),
                                          "last": max(points,default=None), "complete_trough_cycles": full_cycles(macro, points)}
    announcements = [{"turning_month": m, "announced_on": day,
                      "elapsed_months": (int(day[:4]) - int(m[:4])) * 12 + int(day[5:7]) - int(m[5:7])}
                     for m, day in REPORTS.items()]
    funding = list(csv.DictReader(io.StringIO(inputs.read("data/local/market_research/classic_all_weather/risk-parity-v5_0_0/fred_dff.csv").decode())))
    policy = {"DFF_observation_count": len(funding), "first": funding[0]["observation_date"], "last": funding[-1]["observation_date"],
              "grade": "仅现有归档，政策时点与市场预期单独处理"}
    macro_evidence = {"chronology": macro, "announcement_delay": announcements, "common_windows": overlap,
                      "policy_availability": policy, "event_archive_returns": event_archives(inputs, p),
                      "event_windows": "每个 NBER 峰月最后可得收盘到谷月最后可得收盘；已知事后事件；绝不回填至历史输入。"}
    design = {
        "A": {"formula": "月原点距 1990-01 模 96，固定单锚点的盲日历对照", "missing": "无需填充，不拟合锚点"},
        "B": {"formula": "季初版实际GDP折年环比正/负；初版未季调CPI同比的三次发布方向另轴",
              "switch": "报价在下月首日00:15之前；只有增长/CPI各自的该截止可见最新输入参与，缺数保持未知。",
              "correction": "同一观测不在当时可见版本之间混用；初版硬保留。"},
        "C": {"formula": "DGS10 三月变化与广义美元三月对数变化；在训练内扩展60个月起步做样本均值与标准差标准化，等权。",
              "switch": "金融条件收紧方向取同号，零为预拟阈值；按月更新，过龄或标准差零返回未知",
              "limit": "单轴为对照，WALCL不并入；先得到实际两个宏观周期和真实时点证据后才申请效果。"},
        "clock_max_age_days": AGE, "local_source_sha256": inputs.local, "effect_fitted": False,
    }
    metrics = {"clock-audit": clock, "cycle-mechanism": macro_evidence, "candidate-freeze": design}
    limitations = [
        "公开版本代理通过保守纽约日期构造，没有局部时、分钟级首发凭证。",
        "季度 GDP 将报告观察期起始日作为资料龄基准；CPI 初版与 GDP 都欠缺历史本机接收收据。",
        "跨资产复核使用既有收盘价与供应商复权收盘代理，价差不当作实际成交或完整现金流账本。",
        "NBER 宏观经济活动标签事后才发布，也不等于货币政策、金融条件或BTC内生周期。",
        "M1只审核与设计，未拟合、交易、补采或启动独立前瞻。",
    ]
    manifest = {"sources": list(inputs.pinned.values()), "data_window": "1990-01至2026-11决策月，NBER事后标签及已冻结跨资产档案。",
                "assets": ["BTC-REF","SPY","TLT","GLD","DBC","GDP","CPI","DGS10","USD","WALCL"],
                "visibility": "public-as-of 有保守版本，strict-as-of 另需当时接收与提交。事件收益仅 archive。"}
    command = f"python -B -m research_hub.v4_m1 H:/Quant <empty-output-dir> --code {code}"
    payload = {**{key:task[key] for key in ("protocol_version","project_id","task_id","task_version")},
               "run_id":RUN, "code_commit":code, "data_manifest":manifest,
               "experiment_results":[{"experiment_id":x["experiment_id"],"outcome":"完成时点或机制审计","metrics":metrics[x["experiment_id"]]}
                                     for x in task["experiments"]],
               "baseline_results":["固定96月安慰剂、真实增长/CPI分轴、有限DGS10与美元连续候选。"],
               "failed_experiments":["严格共同窗无法支持两个完整可比较周期，正式效果不可申请。原365日结案。"],
               "robustness_results":["记录完整NBER日期和宣布延迟；严格/public、跨资产价与复权口径分别输出。"],
               "limitations":limitations, "evidence_refs":[r["ref"] for r in manifest["sources"]], "reproduction_command":command}
    csvout = io.StringIO(newline="")
    writer = csv.writer(csvout, lineterminator="\n")
    writer.writerow(("month_end","series","mode","observation","vintage","public_utc","received_utc",
                     "operational_utc","age_days","visible_version_count","status"))
    writer.writerows(columns)
    a = overlap["public-as-of/activity_growth_inflation"]
    c = overlap["public-as-of/financial_conditions"]
    joint = overlap["public-as-of/joint_four"]
    strict = overlap["strict-as-of/joint_four"]
    readme = f"""# BTC v4.0 M1 宏观时钟与机制

\`{RUN}\`。按原 Planning Task 审计 {clock['origins']} 个决策月。GDP＋CPI 公开同窗 {a['available_months']} 月，DGS10＋广义美元 {c['available_months']} 月，四项公开共同窗 {joint['available_months']} 月，严格四项 {strict['available_months']} 月。BTC与NBER共同完整谷到谷为0。

逐月 CSV 的 P 代表 public-as-of，S 代表 strict-as-of。WALCL 的一小时差落在同一 vintage 日历转换。纽约次日午夜对应 04:00 UTC，当时芝加哥次日午夜对应 05:00 UTC。保守代理不能替代真实公布小时或本机接收。

[冻结任务](protocol.json) · [结构化结果](results.json) · [逐月证据](evidence.csv) · [清单](data_manifest.json) · [复算](reproduction.md) · [局限](limitations.md) · [经济机制与候选](research_ledger.md)
"""
    ledger = """# M1 研究账本

经济活动时钟依据季度 GDP 与月度 CPI 的初版公开时间；货币政策时钟分开登记实际政策利率与历史预期，现有 DFF 归档仅可描述。金融条件时钟使用期末可见收益率与美元版本。NBER 事后峰谷用于事件描述，正式公布滞后独立登记。固定八年日历只作安慰剂。

记录 2001、2007–09、2020 三段长跨资产事件。各列使用峰月末和谷月末收盘。价格与供应商复权价格代理分列；BTC 仅价格档案。范围仅支持历史比较，全球净流动性和 AI 延长仍缺时间一致的多国或技术资本形成证据。候选见 results.json，正式效果等待 Planning 且先满足至少两个完整可比周期的真实时点证据。

[NBER 原始公告档案](https://www.nber.org/research/business-cycle-dating/business-cycle-dating-committee-announcements) · [ALFRED 时间版本](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html)
"""
    files = {"README.md":readme.encode(), "results.json":document(payload), "protocol.json":document(task),
             "evidence.csv":csvout.getvalue().encode(), "data_manifest.json":document(manifest),
             "limitations.md":("# 局限\n\n"+"".join(f"- {x}\n" for x in limitations)).encode(),
             "reproduction.md":(f"# 复算\n\n在固定代码 {code} 及原本机归档上，用 Python、DuckDB 及 IANA 时区运行下列命令。\n\n    {command}\n\n比对数据摘要及封包摘要。").encode(),
             "research_ledger.md":ledger.encode()}
    sealed,_=bundle(task,files,seal=True)
    output.mkdir(parents=True,exist_ok=False)
    for name,raw in sealed.items():
        (output/name).write_bytes(raw)
    print(document({"months":clock["origins"],"public_joint":joint,"strict_joint":strict,"walcl":prior_clocks["WALCL"],
                    "public_financial":c,"public_activity":a,"csv_bytes":len(files["evidence.csv"])}).decode(),end="")


if __name__ == "__main__":
    app=argparse.ArgumentParser(description=__doc__)
    app.add_argument("archive",type=Path)
    app.add_argument("output",type=Path)
    app.add_argument("--code",required=True)
    args=app.parse_args()
    if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip() != args.code:
        raise ValueError("use the fixed audit commit")
    run(args.archive,args.output,args.code)
