#!/usr/bin/env python3
"""Source-gated US daily evidence. Missing original rules NEVER imply zero opportunities."""
import csv
import datetime as dt
import hashlib
import json
import pathlib
import sys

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
            if item.get("implementation_status") != "VERIFIED_EXECUTABLE":
                raise ValueError("SOURCE_GATE_FAILED: unimplemented strategy " + item["id"])
    count = sum(bool(x.get("verified")) for x in strategies)
    return {"status": "MAPPING_INCOMPLETE" if count < 10 else "EXECUTION_TESTS_REQUIRED",
            "sha256": fingerprint, "verified": count}

def run(root=ROOT):
    output_dir = root / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    data = inspect_data(output_dir)
    registry = read_json(root / "strategy_registry.json")
    source = inspect_source(registry, root)
    # Fail closed even when all ten rules are mapped: mapping alone is not a
    # tested strategy interpreter, and MUST NOT be reported as a trading signal.
    statuses = [{"strategy_id": spec["id"], "strategy_name": spec["name"],
                 "symbol": item["symbol"], "date": data["date"],
                 "status": "NOT_VERIFIED", "tradable": False,
                 "entry": None, "exit": None, "stop": None,
                 "reason": "缺少已经核验和独立测试的原始MD策略执行器"}
                for spec in registry["strategies"] for item in data["symbols"]]
    report = {
        "date": data["date"], "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "data": data, "source": source, "strategy_count": len(registry["strategies"]),
        "signal_status": "BLOCKED_UNVERIFIED_STRATEGY_RULES",
        "confirmed_signals": 0, "backtest_status": "BLOCKED_UNVERIFIED_RULES",
        "orders_enabled": False,
    }
    (output_dir / "daily_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (output_dir / "strategy_results.json").write_text(json.dumps(statuses, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# 美股十大交易系统日报｜" + data["date"], "",
        "**当前仅行情数据通过验收；原文规则不可验证，禁止输出买卖信号。**", "",
        "- 数据源：Alpaca SIP",
        "- 对应美东交易日：" + data["date"],
        "- 通过数据完整性核验的标的：" + str(data["symbol_count"]),
        "- 原始MD状态：" + source["status"],
        "- 已核验规则：" + str(source["verified"]) + "/10",
        "- 正式信号：不可验证；不是“今日无交易机会”。",
        "- 真实资金交易：未启用；完整策略回测：未启用。", "",
        "## 十套策略状态", "",
        "| 策略 | 状态 | 原因 |", "|---|---|---|",
    ]
    for spec in registry["strategies"]:
        lines.append("| " + spec["name"] + " | NOT_VERIFIED | 原始MD规则未完成来源及执行验收 |")
    lines.extend(["", "## 最新日K数据", "",
                  "| 标的 | 日K数量 | 最新日期 | 收盘价 |", "|---|---:|---|---:|"])
    for item in data["symbols"]:
        lines.append("| " + item["symbol"] + " | " + str(item["bars"]) + " | " + item["date"] +
                     " | " + format(item["close"], ".4f") + " |")
    lines.extend(["", "## 阻断项", "",
        "提供原始 source/top_10_trading_systems.md；逐条引用原文，冻结规则，人工核对含糊条件。",
        "各策略经过独立可重复测试和历史验证后才能解除对应信号门禁。",
        "禁止自行添加止损、仓位、参数、过滤器、买卖确认条件。", ""])
    (output_dir / "daily_report.md").write_text("\n".join(lines), encoding="utf-8")
    print("US_DAILY_REPORT " + json.dumps({
        "date": data["date"], "data_status": "PASS", "source_status": source["status"],
        "strategies": 10, "confirmed_signals": 0,
        "signal_status": report["signal_status"]}, ensure_ascii=False), flush=True)
    return report

if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        print("US_DAILY_REPORT_FAILED " + str(exc), file=sys.stderr, flush=True)
        sys.exit(2)
