#!/usr/bin/env python3
"""Source-gated US daily evidence. Missing original rules NEVER imply zero opportunities."""
import csv
import datetime as dt
import hashlib
import json
import pathlib
import sys
import strategy_engine
import supplemental_research

ROOT = pathlib.Path(__file__).resolve().parent
EXPECTED_IDS = (
    "01_sepa", "02_price_action", "03_turtle", "04_ema", "05_wyckoff",
    "06_macd_divergence", "07_bollinger_squeeze", "08_fibonacci",
    "09_macd_rsi", "10_mean_reversion",
)

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def inspect_data(output_dir):
    audit = read_json(output_dir / "alpaca_audit.json")
    if audit.get("status") != "PASS" or audit.get("provider") != "alpaca" or audit.get("feed") != "sip":
        raise ValueError("DATA_GATE_FAILED: valid Alpaca SIP PASS audit required")
    records = audit.get("symbols", [])
    if not records or len({x["symbol"] for x in records}) != len(records):
        raise ValueError("DATA_GATE_FAILED: no symbols or duplicate symbols")
    dates = set()
    symbols = []
    for item in records:
        symbol = item["symbol"]
        if not symbol or not symbol.replace(".", "").replace("-", "").isalnum():
            raise ValueError("DATA_GATE_FAILED: invalid symbol name")
        with (output_dir / (symbol + ".csv")).open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != ["date", "open", "high", "low", "close", "volume"]:
                raise ValueError("DATA_GATE_FAILED: unexpected CSV schema " + symbol)
            rows = list(reader)
        if len(rows) != item["bars"] or len(rows) < 220:
            raise ValueError("DATA_GATE_FAILED: insufficient bars " + symbol)
        row_dates = [dt.date.fromisoformat(x["date"]) for x in rows]
        if row_dates != sorted(set(row_dates)):
            raise ValueError("DATA_GATE_FAILED: dates out of order or duplicated " + symbol)
        for row in rows:
            o, h, l, c, v = (float(row[k]) for k in ("open", "high", "low", "close", "volume"))
            if not (0 < l <= min(o, c) <= max(o, c) <= h and v >= 0):
                raise ValueError("DATA_GATE_FAILED: invalid OHLCV " + symbol)
        if rows[-1]["date"] != item["date"]:
            raise ValueError("DATA_GATE_FAILED: audit/CSV date mismatch " + symbol)
        if abs(float(rows[-1]["close"]) - float(item["close"])) > 0.0000001:
            raise ValueError("DATA_GATE_FAILED: audit/CSV close mismatch " + symbol)
        dates.add(item["date"])
        symbols.append({"symbol": symbol, "bars": len(rows), "date": item["date"], "close": float(item["close"])})
    if len(dates) != 1:
        raise ValueError("DATA_GATE_FAILED: inconsistent latest trading date")
    return {"status": "PASS", "date": next(iter(dates)), "source": "Alpaca SIP",
            "symbol_count": len(symbols), "symbols": symbols, "audit_generated_utc": audit.get("generated_utc")}

def inspect_source(registry, root):
    if registry.get("schema_version") != "1.0":
        raise ValueError("SOURCE_GATE_FAILED: unsupported registry schema")
    strategies = registry.get("strategies", [])
    if tuple(x.get("id") for x in strategies) != EXPECTED_IDS:
        raise ValueError("SOURCE_GATE_FAILED: expected ten ordered unique strategies")
    rel = pathlib.PurePosixPath(registry.get("source_path", ""))
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("SOURCE_GATE_FAILED: invalid primary source path")
    path = root / rel
    if not path.is_file():
        if any(x.get("verified") for x in strategies):
            raise ValueError("SOURCE_GATE_FAILED: verified rules without original MD")
        return {"status": "PRIMARY_SOURCE_MISSING", "sha256": None, "verified": 0}
    raw = path.read_bytes()
    fingerprint = hashlib.sha256(raw).hexdigest()
    if registry.get("source_sha256") != fingerprint:
        if any(x.get("verified") for x in strategies):
            raise ValueError("SOURCE_GATE_FAILED: original MD hash mismatch")
        return {"status": "SOURCE_PRESENT_UNMAPPED", "sha256": fingerprint, "verified": 0}
    original = raw.decode("utf-8")
    for item in strategies:
        if item.get("verified"):
            quote = item.get("source_quote")
            if not isinstance(quote, str) or len(quote.strip()) < 8 or quote not in original:
                raise ValueError("SOURCE_GATE_FAILED: unverifiable quote " + item["id"])
            if item.get("implementation_status") not in ("VERIFIED_EXECUTABLE", "VERIFIED_PARTIAL_MANUAL"):
                raise ValueError("SOURCE_GATE_FAILED: invalid implementation status " + item["id"])
    count = sum(bool(x.get("verified")) for x in strategies)
    return {"status": "MAPPING_INCOMPLETE" if count < 10 else "PRIMARY_SOURCE_MAPPED",
            "sha256": fingerprint, "verified": count}

def run(root=ROOT):
    """Produce labeled research candidates; never authorize live orders."""
    output_dir=root/"output"
    output_dir.mkdir(parents=True,exist_ok=True)
    data=inspect_data(output_dir)
    registry=read_json(root/"strategy_registry.json")
    source=inspect_source(registry,root)
    research=[]
    assumptions_status="SOURCE_NOT_VERIFIED"
    config_digest=None
    labeled_counts={"原文明确":0,"原文示例":0,"新增假设":0}
    config_path=root/"supplemental_assumptions_v1.json"
    if source["status"]=="PRIMARY_SOURCE_MAPPED":
        if not config_path.is_file():
            raise ValueError("ASSUMPTION_GATE_FAILED: versioned parameter file missing")
        raw=config_path.read_bytes()
        config_digest=hashlib.sha256(raw).hexdigest()
        assumptions=json.loads(raw)
        if assumptions.get("status")!="UNVALIDATED_NO_LIVE_ORDERS":
            raise ValueError("ASSUMPTION_GATE_FAILED: research-only config expected")
        for entry in assumptions["strategies"].values():
            for record in entry["parameters"].values():
                label=record.get("tag")
                if label not in labeled_counts:
                    raise ValueError("ASSUMPTION_GATE_FAILED: untagged parameter")
                labeled_counts[label]+=1
        for item in data["symbols"]:
            bars=strategy_engine.load_bars(output_dir/(item["symbol"]+".csv"))
            for x in supplemental_research.evaluate_all(registry,bars,assumptions):
                x["symbol"]=item["symbol"]
                research.append(x)
        assumptions_status="ASSISTANT_SUPPLEMENTED_UNVALIDATED"
    else:
        research=[{"strategy_id":spec["id"],"strategy_name":spec["name"],
                   "date":data["date"],"symbol":item["symbol"],"status":"NOT_VERIFIED",
                   "research_candidate":False,"direction":None,"evidence":{},
                   "missing_required_evidence":["原始MD来源校验失败"],
                   "confirmed_trade_signal":False,"orders_enabled":False}
                  for item in data["symbols"] for spec in registry["strategies"]]
    if len(research)!=len(data["symbols"])*10:
        raise ValueError("OUTPUT_GATE_FAILED: missing strategy evaluation")
    if any(x["confirmed_trade_signal"] or x["orders_enabled"] for x in research):
        raise ValueError("OUTPUT_GATE_FAILED: unauthorized trading signal")
    (output_dir/"strategy_results.json").write_text(json.dumps(research,ensure_ascii=False,indent=2),encoding="utf-8")
    candidates=[x for x in research if x["research_candidate"]]
    (output_dir/"research_candidates.json").write_text(json.dumps(candidates,ensure_ascii=False,indent=2),encoding="utf-8")
    count=len(candidates)
    turtle=sum(x["strategy_id"]=="03_turtle" and x["evidence"].get("turtle20_touch",False) for x in research)
    report={"date":data["date"],"generated_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
        "data":data,"source":source,"strategy_count":10,"assumption_status":assumptions_status,
        "assumption_version":"assistant_supplement_v1.0","assumption_sha256":config_digest,
        "parameter_source_counts":labeled_counts,"research_candidate_count":count,
        "confirmed_signals":0,"turtle_20_price_observations":turtle,
        "backtest_status":"NOT_VALIDATED_INDEPENDENTLY",
        "signal_status":"RESEARCH_ONLY_NO_LIVE_ORDERS","orders_enabled":False}
    (output_dir/"daily_audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=["# 美股十大交易系统日报｜"+data["date"],"",
        "**研究候选版：新增阈值均标注【新增假设】，不是原文固定规则，未经独立样本外回测，不是买卖建议。**","",
        "- 数据源：Alpaca SIP；美东完整交易日："+data["date"],
        "- 标的："+str(data["symbol_count"])+"；原文核验："+str(source["verified"])+"/10",
        "- 研究参数版本：assistant_supplement_v1.0；配置SHA256："+str(config_digest or "缺失"),
        "- 参数标签：【原文明确】"+str(labeled_counts["原文明确"])+"项；【原文示例】"+
          str(labeled_counts["原文示例"])+"项；【新增假设】"+str(labeled_counts["新增假设"])+"项。",
        "- 研究候选："+str(count)+"；正式交易信号：**0（未开放）**。",
        "- 研究候选为筛选结果，不代表已验证Alpha或可以下单。","",
        "## 十套策略研究状态","","| 策略 | 研究候选数量 | 数据局限 |","|---|---:|---|"]
    for spec in registry["strategies"]:
        matches=[x for x in candidates if x["strategy_id"]==spec["id"]]
        limit=("需财报及机构持仓" if spec["id"]=="01_sepa" else
               "需订单流" if spec["id"]=="02_price_action" else
               "需供需结构" if spec["id"]=="05_wyckoff" else "新增阈值未验证")
        lines.append("| "+spec["name"]+" | "+str(len(matches))+" | "+limit+" |")
    lines.extend(["","## 今日研究候选（非交易指令）","",
                  "| 标的 | 策略 | 方向 | 策略状态 | 未验证证据 |",
                  "|---|---|---|---|---|"])
    mapping={x["id"]:x["name"] for x in registry["strategies"]}
    if candidates:
        for x in candidates[:80]:
            missing="、".join(x["missing_required_evidence"]) or "新增参数尚未经样本外检验"
            lines.append("| "+x["symbol"]+" | "+mapping[x["strategy_id"]]+" | "+
                         str(x["direction"])+" | "+x["status"]+" | "+missing.replace("|","/")+" |")
    else:
        lines.append("| — | — | — | 暂无研究候选；不能等同无交易机会 | — |")
    lines.extend(["","## 海龟原文价位观察（非成交）","",
                  "| 标的 | 20日高点上破 | 55日高点上破 | 10日低点下破 | 20日低点下破 |",
                  "|---|---|---|---|---|"])
    for x in research:
        if x["strategy_id"]!="03_turtle":continue
        e=x["evidence"]
        y=lambda k:"是" if e.get(k,False) else "否"
        lines.append("| "+x["symbol"]+" | "+y("turtle20_touch")+" | "+y("turtle55_touch")+
                     " | "+y("turtle10_exit_touch")+" | "+y("turtle20_exit_touch")+" |")
    lines.extend(["","## 参数与来源声明","",
        "全部参数及标签：supplemental_assumptions_v1.json；唯一原文：source/top_10_trading_systems.md。",
        "每项参数的tag：原文明确、原文示例、新增假设；计算入口：supplemental_research.py。",
        "SEPA需真实财报及机构持仓；价格行为需订单流；威科夫需供需结构。当前只能提供价格代理。",
        "日线高低价突破不是实际盘中成交；禁止把多策略重复命中当作独立机会。",
        "不自动下单、不宣称策略胜率或Alpha；回测与样本外研究尚待完成。","",
        "## 行情审计","","| 标的 | 日K数量 | 最新日期 | 收盘价 |","|---|---:|---|---:|"])
    for item in data["symbols"]:
        lines.append("| "+item["symbol"]+" | "+str(item["bars"])+" | "+item["date"]+" | "+format(item["close"],".4f")+" |")
    (output_dir/"daily_report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print("US_DAILY_REPORT "+json.dumps({"date":data["date"],"status":"PASS",
        "source":source["status"],"research_candidates":count,
        "confirmed_trade_signals":0,"assumption_sha256":config_digest},ensure_ascii=False),flush=True)
    return report

if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        print("US_DAILY_REPORT_FAILED " + str(exc), file=sys.stderr, flush=True)
        sys.exit(2)
