"""Regenerate the descriptive P0–P2 evidence. Uses Python 3.10+ stdlib only."""

import argparse
import csv
from datetime import date, timedelta
from hashlib import sha256
from io import StringIO
from itertools import combinations
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
PROTOCOL = json.loads((ROOT / "protocol.json").read_text(encoding="utf-8"))
MODULES = PROTOCOL["modules"]
CUTOFF = date.fromisoformat(PROTOCOL["publication_cutoff_ny_date"])
PROTOCOL_SHA = "37a929197424cd8c9d1e2895304fe26d55f4557f8c71de1e9372166702ce2448"
PRIOR_DIR = "docs/research/ai-all-weather/2026-12-10-clock-validation"
PRIOR_INPUTS = {
    "assets/universe.csv": ("frozen-universe.csv", "b8173d4d76a72b3fedc31fb1e067536b849920a812a7932fdea53328b4f08336"),
    "assets/holdings-overlap.csv": ("frozen-holdings-overlap.csv", "42db54cec57955d0199c8082c4bd814f1efd9d8da78682c091525ed251b77a84"),
    "evidence/industry-observations.csv": ("frozen-observation-extract.csv", "f4aed70ff0c0a65ebd8888ddc2eae911f294621da87b6517bf15d7d2802c15db"),
}
EXTRACT = {
    ("NVDA", "revenue_yoy"): (0, "demand", "芯片供应商公司整体收入，仅作景气代理"),
    ("NVDA", "fcf_margin"): (0, "profit", "芯片供应商公司整体FCF率，仅作现金流代理"),
    ("DOE-LBNL", "data_center_electricity_model"): (1, "demand", "美国所有机房模型估算，不对应单独辖区"),
    ("CBRE", "data_center_vacancy"): (2, "utilization", "北美八个主要市场"),
    ("CBRE", "colo_small_lease_yoy"): (2, "price", "北美八个主要市场250–500kW"),
    ("AWS", "segment_sales_yoy"): (3, "demand", "AWS分部全服务收入"),
    ("AWS", "aws_p5_h100_on_demand_price_event"): (3, "price", "AWS P5 H100固定规格按需调整，非模型服务价格"),
    ("MSFT", "azure_yoy"): (3, "demand", "Azure不同披露定义，分段使用"),
    ("MSFT", "cash_capex_intensity"): (3, "unit_cost", "发行人整体资本开支，不能代表单位模型成本"),
    ("MSFT", "fcf_margin"): (3, "profit", "发行人整体现金流率，不能代表云或模型利润"),
    ("Census", "btos_business_use"): (4, "demand", "美国BTOS采用调查，保留题干变化"),
    ("Census", "btos_expected_use"): (4, "demand", "美国BTOS预期调查，与实际采用分开"),
    ("CRWD", "arr"): (6, "demand", "安全公司全业务ARR，不等于AI治理支出"),
    ("PANW", "ngs_arr"): (6, "demand", "安全公司NGS ARR含并购，非同店口径"),
    ("CRWD", "fcf_margin"): (6, "profit", "安全公司整体FCF率，非AI治理利润"),
}


def rows(name):
    with (EVIDENCE / name).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def write(directory, name, records):
    with (directory / name).open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def available(day):
    return date.fromisoformat(day) + timedelta(days=1)


def eligible(row):
    return available(row["published"]) <= CUTOFF


def extract_prior(repo):
    for path, (name, digest) in PRIOR_INPUTS.items():
        revision = f'{PROTOCOL["prior_evidence_commit"]}:{PRIOR_DIR}/{path}'
        raw = subprocess.check_output(["git", "-C", str(repo), "show", revision])
        assert sha256(raw).hexdigest() == digest, revision
        if name != "frozen-observation-extract.csv":
            (EVIDENCE / name).write_bytes(raw)
            continue
        source = csv.DictReader(StringIO(raw.decode("utf-8-sig")))
        selected = []
        for row in source:
            key = (row["entity"], row["series"])
            if key not in EXTRACT or not eligible(row):
                continue
            module, metric, scope = EXTRACT[key]
            selected.append(dict(module=module, metric=metric, scope=scope, **row))
        write(EVIDENCE, name, selected)


def observations():
    public = rows("public-observations.csv")
    past = rows("frozen-observation-extract.csv")
    normalized = [dict(module=item["module"], metric=item["metric"], entity=item["entity"],
                       series=item["series"], scope=item["scope"], period=item["period"],
                       published=item["published"], available=available(item["published"]).isoformat(),
                       value=item["value"], unit=item["unit"], type=item.get("type", item.get("kind")),
                       original_basis=item.get("basis", ""), source=item["source"],
                       prior_source_sha256=item.get("evidence_sha256", ""))
                  for item in public + past]
    assert all(eligible(row) for row in normalized)
    return sorted(normalized, key=lambda row: (row["module"], row["published"], row["series"], row["period"]))


def data_matrix(observed):
    gaps = rows("module-gaps.csv")
    result = []
    for module, name in enumerate(MODULES):
        for metric in PROTOCOL["economic_metrics"]:
            found = [row for row in observed if row["module"] == str(module) and row["metric"] == metric]
            result.append(dict(module=name, metric=metric, observation_count=len(found),
                               first_publication=min((row["published"] for row in found), default=""),
                               latest_publication=max((row["published"] for row in found), default=""),
                               series=" | ".join(sorted({f'{row["entity"]}.{row["series"]}' for row in found})),
                               coverage_and_gap=gaps[module][metric],
                               stage_blocker=gaps[module]["critical_missing"]))
    return result


def half_year(day):
    return f"{day.year}H{1 if day.month <= 6 else 2}"


def local_timeline(observed):
    result = []
    for year in range(2022, 2027):
        for half in (1, 2):
            period = f"{year}H{half}"
            for module, name in enumerate(MODULES):
                seen = [row for row in observed if row["module"] == str(module)
                        and half_year(date.fromisoformat(row["available"])) == period]
                row = dict(module=name, knowledge_half_year=period, information_asof="",
                           observed_period="", demand_diagnostic="", supply_diagnostic="",
                           formal_state="未知", descriptive_status="缺可比的双侧观察",
                           published_indicators_in_half=len(seen), detail="")
                if module == 2:
                    vacancy = [item for item in seen if item["series"] == "data_center_vacancy"]
                    if vacancy:
                        last = vacancy[-1]
                        row.update(information_asof=last["available"], observed_period=last["period"],
                                   supply_diagnostic=f'空置率 {float(last["value"]):g}%')
                    growth = next((item for item in seen if item["series"] == "h1_net_absorption_yoy_publisher"), None)
                    if growth and vacancy and last["period"][:7] == "2026-06":
                        assert float(growth["value"]) > 5 and float(last["value"]) <= 2
                        row.update(demand_diagnostic=f'同次发布披露净吸纳同比 +{growth["value"]}%',
                                   descriptive_status="需求扩张与供给紧张（单次发布口径）",
                                   detail="对应2026H1。同口径前一年半年度首发绝对值未独立确认，未计为正式观测。")
                if module == 1:
                    shortfall = [item for item in seen if item["series"] == "ucap_shortfall"]
                    if shortfall:
                        last = shortfall[-1]
                        forecast = next((item for item in seen if item["period"] == last["period"]
                                         and item["series"] == "projected_peak_load_increase"), None)
                        row.update(information_asof=last["available"], observed_period=last["period"],
                                   supply_diagnostic=f'含FRR可靠性缺口 {last["value"]} MW',
                                   descriptive_status="远期容量缺口",
                                   detail="远期拍卖域，未以预测负荷补成已实现同口径需求状态。")
                        if forecast:
                            row.update(demand_diagnostic=f'拍卖使用的预测峰值负荷增加 {forecast["value"]} MW',
                                       descriptive_status="远期拍卖预测需求扩张与容量紧张")
                result.append(row)
    return result


def state_pairs(timeline):
    states = {module: {item["knowledge_half_year"]: item["formal_state"] for item in timeline
                       if item["module"] == module and item["formal_state"] != "未知"} for module in MODULES}
    return [dict(left=left, right=right, paired_formal_periods=len(states[left].keys() & states[right].keys()),
                 state_association="", status="不可识别，缺同频跨期变化")
            for left, right in combinations(MODULES, 2)]


def aws_bridge():
    result = []
    prev_sales = prev_profit = prev_margin = None
    for row in sorted(rows("aws-quarterly.csv"), key=lambda item: item["period"]):
        assert eligible(row)
        sales, profit = int(row["sales_usd_m"]), int(row["op_income_usd_m"])
        margin = 100 * profit / sales
        result.append(dict(row, available=available(row["published"]).isoformat(),
                           operating_margin_pct=f"{margin:.4f}",
                           sales_qoq_pct=f"{100 * (sales / prev_sales - 1):.4f}" if prev_sales else "",
                           profit_qoq_pct=f"{100 * (profit / prev_profit - 1):.4f}" if prev_profit else "",
                           margin_change_pp=f"{margin - prev_margin:.4f}" if prev_margin is not None else "",
                           scope="AWS分部，未季调环比，只用于会计传导"))
        prev_sales, prev_profit, prev_margin = sales, profit, margin
    return result


def exposure_matrix():
    frozen = {row["symbol"]: row for row in rows("frozen-universe.csv")}
    rules = rows("exposure-rules.csv")
    assert len(rules) == len(frozen) == 30 and {row["symbol"] for row in rules} == frozen.keys()
    fields = ("index", "index_history", "sector_profile", "inception_floor", "first_quote", "last_quote",
              "holdings_dates", "holdings_nav_pct", "top10_pct", "issuer", "holdings_gap")
    return [dict(row, **{key: frozen[row["symbol"]][key] for key in fields}) for row in rules]


def test_gates(timeline):
    result = []
    for module, gap in zip(MODULES, rows("module-gaps.csv"), strict=True):
        formal = [row["formal_state"] for row in timeline if row["module"] == module and row["formal_state"] != "未知"]
        assert len(formal) < PROTOCOL["gates"]["repeated_local_states_min"]
        result.append(dict(module=module, formal_state_periods=len(formal), distinct_formal_states=len(set(formal)),
                           provisional_snapshots=sum(row["descriptive_status"].endswith("（单次发布口径）") for row in timeline if row["module"] == module),
                           matched_next_margin_periods=0, state_to_profit="未执行，门槛未满足",
                           profit_to_etf="未执行，前序及对应口径不足", adjusted_prediction="未执行",
                           missing=gap["critical_missing"]))
    return result


def generate(directory):
    assert sha256((ROOT / "protocol.json").read_bytes()).hexdigest() == PROTOCOL_SHA
    for name, digest in list(PRIOR_INPUTS.values())[:2]:
        assert sha256((EVIDENCE / name).read_bytes()).hexdigest() == digest
    measured = observations()
    profit = aws_bridge()
    measured.extend(dict(module="3", metric="profit", entity="AWS", series="segment_operating_margin",
                         scope="AWS分部全服务运营利润率", period=row["period"], published=row["published"],
                         available=row["available"], value=row["operating_margin_pct"], unit="percent",
                         type="issuer segment reconciliation", original_basis=row["scope"],
                         source=row["source"], prior_source_sha256="") for row in profit)
    timeline = local_timeline(measured)
    outputs = {"observations.csv": measured, "data-availability.csv": data_matrix(measured),
               "local-state-timeline.csv": timeline, "cross-module-state-coverage.csv": state_pairs(timeline),
               "profit-bridge.csv": profit, "etf-exposure.csv": exposure_matrix(),
               "profit-asset-gates.csv": test_gates(timeline)}
    for name, records in outputs.items():
        write(directory, name, records)
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare regenerated bytes and packaged hashes")
    parser.add_argument("--extract-prior", metavar="GIT_REPO", type=Path, help="Re-extract frozen inputs from pinned Git objects")
    args = parser.parse_args()
    if args.extract_prior:
        extract_prior(args.extract_prior)
    if args.check:
        with TemporaryDirectory() as tmp:
            regenerated = generate(Path(tmp))
            for name in regenerated:
                assert (Path(tmp) / name).read_bytes() == (EVIDENCE / name).read_bytes(), name
        manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
        for name, entry in manifest["files"].items():
            raw = (ROOT / name).read_bytes()
            assert len(raw) == entry["bytes"] and sha256(raw).hexdigest() == entry["sha256"], name
    else:
        regenerated = generate(EVIDENCE)
    print(", ".join(f"{name}={len(records)}" for name, records in regenerated.items()))


if __name__ == "__main__":
    main()
