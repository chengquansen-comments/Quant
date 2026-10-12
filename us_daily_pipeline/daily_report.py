#!/usr/bin/env python3
"""Source-gated US daily evidence. Missing original rules NEVER imply zero opportunities."""
import csv
import datetime as dt
import hashlib
import json
import pathlib
import sys
import strategy_engine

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
    output_dir = root / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    data = inspect_data(output_dir)
    registry = read_json(root / "strategy_registry.json")
    source = inspect_source(registry, root)
    bars={item["symbol"]:strategy_engine.load_bars(output_dir/(item["symbol"]+".csv")) for item in data["symbols"]}
    statuses=[]
    for spec in registry["strategies"]:
        for item in data["symbols"]:
            entry=strategy_engine.analyze(spec,bars[item["symbol"]])
            entry["symbol"]=item["symbol"]
            statuses.append(entry)
    observed_turtle=sum(1 for x in statuses if x["strategy_id"]=="03_turtle" and
                        x["evidence"].get("breakout_20_high_crossed"))
    report = {
        "date": data["date"], "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "data": data, "source": source, "strategy_count": len(registry["strategies"]),
        "signal_status": "OBSERVATIONS_ONLY_NO_EXECUTABLE_TRADES",
        "turtle_20_price_observations":observed_turtle,
        "confirmed_signals": 0, "backtest_status": "BLOCKED_UNVERIFIED_RULES",
        "orders_enabled": False,
    }
    (output_dir / "daily_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (output_dir / "strategy_results.json").write_text(json.dumps(statuses, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# 美股十大交易系统日报｜" + data["date"], "",
        "**原始MD十套规则已定位；可计算条件仅作价格观察，其余需人工确认。禁止将观察等同买卖信号。**", "",
        "- 数据源：Alpaca SIP",
        "- 对应美东交易日：" + data["date"],
        "- 通过数据完整性核验的标的：" + str(data["symbol_count"]),
        "- 原始MD状态：" + source["status"],
        "- 已核验规则：" + str(source["verified"]) + "/10",
        "- 海龟20日价格触及观察："+str(observed_turtle)+"只（非可执行交易信号）。",
        "- 正式交易信号：尚不能完整确认；不是“今日无交易机会”。",
        "- 真实资金交易：未启用；完整策略回测：未启用。", "",
        "## 十套策略状态", "",
        "| 策略 | 状态 | 原因 |", "|---|---|---|",
    ]
    for spec in registry["strategies"]:
        lines.append("| " + spec["name"] + " | "+("价格观察" if spec["id"]=="03_turtle" else "待人工确认")+" | "+("20/55日入场与10/20日退出价位；非成交信号" if spec["id"]=="03_turtle" else "原文条件缺少可重复的量化定义")+" |")
    lines.extend(["", "## 海龟原文价位观察（非交易指令）", "",
                  "| 标的 | 20日上破 | 55日上破 | 10日下破 | 20日下破 |", "|---|---|---|---|---|"])
    for item in statuses:
        if item["strategy_id"]=="03_turtle":
            e=item["evidence"]
            yn=lambda k: "是" if e.get(k) else "否"
            lines.append("| "+item["symbol"]+" | "+yn("breakout_20_high_crossed")+" | "+yn("breakout_55_high_crossed")+" | "+yn("reverse_10_low_crossed")+" | "+yn("reverse_20_low_crossed")+" |")
    lines.extend(["", "## 最新日K数据", "",
                  "| 标的 | 日K数量 | 最新日期 | 收盘价 |", "|---|---:|---|---:|"])
    for item in data["symbols"]:
        lines.append("| " + item["symbol"] + " | " + str(item["bars"]) + " | " + item["date"] +
                     " | " + format(item["close"], ".4f") + " |")
    lines.extend(["", "## 阻断项", "",
        "原始MD已存档并核验；但部分原文没有给出可执行的阈值、结构确认、成交及仓位规则。",
        "各策略经过独立可重复测试和历史验证后才能解除对应信号门禁。",
        "禁止自行添加止损、仓位、参数、过滤器、买卖确认条件。", ""])
    (output_dir / "daily_report.md").write_text("\n".join(lines), encoding="utf-8")
    print("US_DAILY_REPORT " + json.dumps({
        "date": data["date"], "data_status": "PASS", "source_status": source["status"],
        "strategies": 10, "confirmed_signals": 0,
        "signal_status": report["signal_status"],"turtle_20_observations":observed_turtle}, ensure_ascii=False), flush=True)
    return report

if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        print("US_DAILY_REPORT_FAILED " + str(exc), file=sys.stderr, flush=True)
        sys.exit(2)
