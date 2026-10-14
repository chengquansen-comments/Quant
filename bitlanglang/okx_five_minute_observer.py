#!/usr/bin/env python3
"""OKX 5m research observer, read-only. Never place or simulate orders.

Use the daily OKX observer snapshot as the SOLE watchlist source. Probe only
currently admitted symbols' SAME-VENUE USDT swaps and aligned closed 5m
trade/mark candles. The frozen historical 5m turn pattern is observed, not
licensed as an entry without independently certified daily buy setups.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys
import time

import okx_shadow_v1 as okx
import okx_p3_risk_audit_v1 as p3

VERSION = "bitlanglang-okx-5m-observer-v0.1"
FIVE_MS = okx.FIVE_MS
UTC = dt.timezone.utc
MAX_SNAPSHOT_AGE_MS = 30 * 3600 * 1000
MAX_BAR_SIGNAL_LAG_MS = 180 * 1000
MAX_CLOCK_SKEW_MS = 5 * 60 * 1000

class FiveMinuteError(ValueError):
    pass

def utc_iso(ms):
    return dt.datetime.fromtimestamp(ms / 1000, UTC).isoformat()

def load_snapshot(payload, now_ms):
    """Fail closed for prior/future/malformed full daily observational state."""
    if not isinstance(payload, dict) or payload.get("status") != "OKX_SHADOW_RESEARCH_ONLY":
        raise FiveMinuteError("DAILY_OKX_SNAPSHOT_MISSING_OR_FAILED")
    observed = dt.datetime.fromisoformat(payload["observed_at_utc"])
    if observed.tzinfo is None:
        raise FiveMinuteError("DAILY_OBSERVED_AT_WITHOUT_TIMEZONE")
    age = now_ms - int(observed.timestamp() * 1000)
    if not 0 <= age <= MAX_SNAPSHOT_AGE_MS:
        raise FiveMinuteError("DAILY_SNAPSHOT_STALE_OR_FUTURE")
    native = payload["native_data"]
    if native.get("market") != "OKX_NATIVE_ONLY":
        raise FiveMinuteError("DAILY_SNAPSHOT_SOURCE_MISMATCH")
    # At each UTC midnight the previously closed daily bar changes.
    # An apparently recent cached report MUST NOT authorize 5m scans based
    # on a day older than the last fully closed UTC daily candle.
    expected_closed_day = (dt.datetime.fromtimestamp(now_ms / 1000, UTC).date()
                           - dt.timedelta(days=1))
    if native.get("date_utc") != expected_closed_day.isoformat():
        raise FiveMinuteError("DAILY_SNAPSHOT_NOT_LATEST_CLOSED_UTC_DAY")
    season = native["market_season_original_md"]
    if type(season.get("new_long_permission")) is not bool:
        raise FiveMinuteError("DAILY_MARKET_GATE_INVALID")
    replay = native["active_spot_watchlist_30d"]
    if not replay.get("complete") or replay.get("replayed_utc_days") != 31:
        raise FiveMinuteError("DAILY_WATCHLIST_REPLAY_NOT_READY")
    pool = replay["latest_watchlist"]
    if not isinstance(pool, list) or len(pool) > 8:
        raise FiveMinuteError("DAILY_WATCHLIST_BOUND_INVALID")
    exported = native.get("five_minute_preconditions")
    if not isinstance(exported, dict) or exported.get("date_utc") != native["date_utc"]:
        raise FiveMinuteError("LATEST_CLOSED_DAY_THREE_HARD_GATE_MISSING")
    if type(exported.get("market_season_permission")) is not bool or (
        exported["market_season_permission"] != season["new_long_permission"]
    ):
        raise FiveMinuteError("FIVE_MINUTE_EXPORTED_SEASON_MISMATCH")
    symbols = set()
    qualified = []
    for item in pool:
        sym = item["symbol"]
        if sym in symbols or not sym.endswith("USDT"):
            raise FiveMinuteError("DAILY_WATCHLIST_DUPLICATE_OR_SYMBOL_INVALID")
        symbols.add(sym)
        admission = dt.date.fromisoformat(item["admission_day"])
        observed_day = dt.date.fromisoformat(native["date_utc"])
        if admission > observed_day:
            raise FiveMinuteError("FUTURE_ADMISSION_IN_WATCHLIST")
        gates = item.get("latest_three_hard_gates")
        if (item.get("latest_three_hard_gates_day_utc") != native["date_utc"] or
                not isinstance(gates, dict)):
            raise FiveMinuteError("WATCHLIST_CURRENT_DAY_THREE_HARD_GATE_MISSING")
        passed = all(gates.get(f"hard{i}") == "PASS" for i in (1, 2, 3))
        if type(gates.get("all_three")) is not bool or gates["all_three"] != passed:
            raise FiveMinuteError("THREE_HARD_GATES_STATUS_INCONSISTENT")
        if passed and season["new_long_permission"]:
            qualified.append(item)
    declared = exported.get("eligible_symbols")
    if not isinstance(declared, list) or declared != [x["symbol"] for x in qualified]:
        raise FiveMinuteError("FIVE_MINUTE_ELIGIBLE_LIST_MISMATCH")
    if exported.get("eligible_symbol_count") != len(qualified):
        raise FiveMinuteError("FIVE_MINUTE_ELIGIBLE_COUNT_MISMATCH")
    return season["new_long_permission"], qualified, native["date_utc"], len(pool)

def make_skip_report(snapshot, now_ms):
    permission, qualified, daily_day, total_pool = load_snapshot(snapshot, now_ms)
    if qualified:
        return None
    reason = "MARKET_SEASON_NOT_PERMITTED" if not permission else "NO_WATCHLIST_SYMBOL_PASSED_ALL_THREE"
    return {
        "version": VERSION, "status": "SKIPPED_PRECONDITIONS",
        "observed_at_utc": utc_iso(now_ms),
        "daily_watchlist_as_of_utc": daily_day,
        "market_spring_summer_research_permission": permission,
        "watchlist_size": total_pool,
        "five_minute_qualified_symbol_count": 0,
        "five_minute_scan_started": False,
        "exchange_api_requests_during_5m_scan": 0,
        "skip_reason": reason,
        "on_time_for_new_signal": False,
        "five_minute_turn_observations": [],
        "candidates": [], "failures": [],
        "trade_signal_count": 0, "shadow_trade_count": 0,
        "eligible_for_order": False, "permitted_real_order": False,
        "binance_paper_ledger_touched": False,
    }

def decode_aligned_pair(client, inst, server_ms, count=7):
    """Read consecutive CLOSED 5m candles, match exact trade/mark timestamps."""
    if type(count) is not int or not 7 <= count <= 8:
        raise FiveMinuteError("INVALID_5M_ALIGNED_BAR_COUNT")
    trade = okx.decode_candles(
        client.get("/api/v5/market/candles", instId=inst, bar="5m", limit=12),
        FIVE_MS, server_ms=server_ms)
    mark = okx.decode_candles(
        client.get("/api/v5/market/mark-price-candles", instId=inst, bar="5m", limit=12),
        FIVE_MS, mark=True, server_ms=server_ms)
    last_open = server_ms // FIVE_MS * FIVE_MS - FIVE_MS
    wanted = [last_open - i * FIVE_MS for i in range(count-1, -1, -1)]
    if any(ts not in trade or ts not in mark for ts in wanted):
        raise FiveMinuteError("MISSING_OR_STALE_ALIGNED_5M_BARS")
    return [trade[t] for t in wanted], [mark[t] for t in wanted]

def confirmed_turn(trade7):
    """Same closed-candle order as frozen altcoin_historical_v1.find_turn.

    Two older higher lows -> local low -> three successive non-lower lows ->
    separate bullish breakout candle closing above the prior candle high.
    No next-candle open is known or imputed.
    """
    if len(trade7) != 7:
        raise FiveMinuteError("TURN_NEEDS_7_CLOSED_CANDLES")
    if any(trade7[i + 1]["t"] - trade7[i]["t"] != FIVE_MS for i in range(6)):
        raise FiveMinuteError("TURN_CANDLE_DISCONTINUITY")
    low = trade7[2]["l"]
    if low > min(trade7[0]["l"], trade7[1]["l"]):
        return None
    if not all(trade7[i]["l"] >= low for i in (3, 4, 5)):
        return None
    last = trade7[6]
    if not (last["c"] > last["o"] and last["c"] > trade7[5]["h"]):
        return None
    return {"turn_low": low, "confirmation_closed_at_utc": utc_iso(last["t"] + FIVE_MS),
            "confirmation_trade_close": last["c"],
            "requires_next_bar_open_for_execution_model": True}

def daily_buy_point_link(snapshot, symbol, daily_day):
    """Link P1 as-of daily research states, never promote them to true MD labels.

    A missing/stale P1 row cannot authorize a combined signal, but must not
    change the earlier season+three-hard-gate requirement for polling 5m.
    """
    data = snapshot["native_data"].get("three_buy_points_research", {})
    if not isinstance(data,dict):
        raise FiveMinuteError("DAILY_BUY_POINT_TABLE_INVALID")
    item = data.get(symbol)
    if item is None:
        return {"status":"P1_BUY_POINT_NOT_AVAILABLE","research_candidate_types":[],
                "confirmed_original_md":False}
    if not isinstance(item,dict) or item.get("symbol") != symbol or (
            item.get("day_utc") != daily_day):
        raise FiveMinuteError("P1_BUY_POINT_SYMBOL_OR_DATE_MISMATCH")
    if item.get("status")=="DATA_INSUFFICIENT_FAIL_CLOSED":
        return {"status":"P1_EVIDENCE_INSUFFICIENT","research_candidate_types":[],
                "confirmed_original_md":False}
    if item.get("version") != "okx-buy-point-states-v1.0":
        raise FiveMinuteError("P1_BUY_POINT_VERSION_INVALID")
    if item.get("confirmed_original_md_buy_point") is not False or (
            item.get("eligible_for_order") is not False):
        raise FiveMinuteError("P1_UNAUTHORIZED_TRADE_APPROVAL")
    states = item.get("states")
    expected = ["BUY1_LAUNCH_RETEST","BUY2_FIRST_SECOND_PULLBACK",
                "BUY3_SECOND_WAVE_BOX"]
    if not isinstance(states,list) or [x.get("buy_point") for x in states
                                      if isinstance(x,dict)] != expected:
        raise FiveMinuteError("P1_THREE_BUY_POINT_STATES_INVALID")
    if any(x.get("confirmed_original_md") is not False or
           x.get("eligible_for_trade") is not False for x in states):
        raise FiveMinuteError("P1_STATE_UNAUTHORIZED_TRADE_APPROVAL")
    types = [x["buy_point"] for x in states if x.get("state")=="RESEARCH_CANDIDATE"]
    if item.get("research_candidate_types") != types:
        raise FiveMinuteError("P1_RESEARCH_CANDIDATE_LIST_MISMATCH")
    return {"status":"P1_RESEARCH_CANDIDATE" if types else "P1_NO_RESEARCH_BUY_POINT",
            "research_candidate_types":types,
            "states":[{"buy_point":x["buy_point"],"state":x["state"],
                       "reason":x.get("reason")} for x in states],
            "confirmed_original_md":False}

def scan(client, snapshot, now_ms=None, previous=None):
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    # BEFORE making any exchange request, skip if season or any of the
    # independent daily leader prerequisites is missing for EVERY symbol.
    skip = make_skip_report(snapshot, now_ms)
    if skip is not None:
        return skip
    anchor = client.server_ms()
    if abs(anchor - now_ms) > MAX_CLOCK_SKEW_MS:
        raise FiveMinuteError("OKX_CLOCK_SKEW_GT_5_MIN")
    market_permission, watchlist, daily_day, total_pool = load_snapshot(snapshot, anchor)
    last_bar = (anchor // FIVE_MS) * FIVE_MS - FIVE_MS
    if last_bar < 0:
        raise FiveMinuteError("NEGATIVE_BAR_TIME")
    close_ms = last_bar + FIVE_MS
    lag_ms = anchor - close_ms
    prior_ms = previous.get("latest_closed_bar_ms") if isinstance(previous, dict) else None
    if prior_ms is not None and (not isinstance(prior_ms, int) or prior_ms > last_bar):
        raise FiveMinuteError("PREVIOUS_5M_BAR_IS_FROM_FUTURE_OR_INVALID")
    missed = max(0, (last_bar - prior_ms) // FIVE_MS - 1) if prior_ms is not None else None
    repeat = prior_ms == last_bar
    fresh = lag_ms <= MAX_BAR_SIGNAL_LAG_MS and not repeat
    _, _, swaps = client.instruments()
    candidates = []
    failures = []
    for item in watchlist:
        sym = item["symbol"]
        inst = swaps.get(sym)
        if inst is None:
            candidates.append({"symbol": sym, "status": "NO_ACTIVE_USDT_SWAP",
                               "five_minute_turn_confirmed": False,
                               "eligible_for_order": False})
            continue
        try:
            trade8, mark8 = decode_aligned_pair(client, inst, anchor, count=8)
            trade7, mark7 = trade8[1:], mark8[1:]
            turn = confirmed_turn(trade7)
            daily_link = daily_buy_point_link(snapshot, sym, daily_day)
            combined = bool(turn and daily_link["research_candidate_types"] and fresh)
            # Independent prior confirmation can be assessed only AFTER the
            # separate successor 5m candle has CLOSED. That successor's open
            # is an observed historical reference, NEVER an executable fill.
            p3_audit = {"status":"SKIPPED_NO_P1_CANDIDATE_OR_FRESH_5M_CONFIRMATION",
                        "eligible_for_trade":False}
            if daily_link["research_candidate_types"] and fresh:
                earlier_turn = confirmed_turn(trade8[:7])
                if earlier_turn:
                    raw_daily = client.get("/api/v5/market/candles",
                                           instId=inst,bar="1Dutc",limit=100)
                    swap_daily = okx.decode_candles(raw_daily,okx.DAY_MS,
                                                    server_ms=anchor)
                    wanted_daily = [okx.pit.dayts(
                        dt.date.fromisoformat(daily_day)-dt.timedelta(days=k))
                        for k in range(89,-1,-1)]
                    if any(t not in swap_daily for t in wanted_daily):
                        p3_audit={"status":"REJECTED",
                                  "rejection_reason":"MISSING_90_COMPLETE_SAME_SWAP_DAILY_BARS",
                                  "eligible_for_trade":False}
                    else:
                        p3_audit=p3.audit(
                            sym,inst,trade8[:7],trade8[7],mark8[7],
                            [swap_daily[t] for t in wanted_daily],daily_day)
                elif turn:
                    p3_audit={"status":"WAIT_NEXT_5M_BAR_CLOSE",
                              "eligible_for_trade":False}
                else:
                    p3_audit={"status":"WAIT_ORIGINAL_5M_TURN",
                              "eligible_for_trade":False}
            candidates.append({
                "symbol": sym, "native_swap_id": inst,
                "daily_buy_point": daily_link,
                "combined_daily_5m_research_observation": combined,
                "p3_closed_bar_risk_audit":p3_audit,
                "status": ("TURN_CONFIRMED_RESEARCH_ONLY" if turn else "NO_CONFIRMED_TURN"),
                "five_minute_turn_confirmed": bool(turn),
                "turn_evidence": turn,
                "latest_trade_close": trade7[-1]["c"],
                "latest_mark_close": mark7[-1]["c"],
                "trade_mark_last_close_diff_pct": round(
                    100 * (trade7[-1]["c"] / mark7[-1]["c"] - 1), 5),
                "closed_bar_count_aligned": 7,
                "data_sha256_trade": okx.compact_provenance({x["t"]: x for x in trade7}),
                "data_sha256_mark": okx.compact_provenance({x["t"]: x for x in mark7}),
                "eligible_for_order": False})
        except (ValueError, OSError, TypeError, KeyError) as exc:
            failures.append({"symbol": sym, "error": type(exc).__name__ + ": " + str(exc)[:130]})
    good = not failures
    technical = [x["symbol"] for x in candidates if x["five_minute_turn_confirmed"]]
    combined = [x["symbol"] for x in candidates
                if x.get("combined_daily_5m_research_observation",False)]
    geometries = [x["symbol"] for x in candidates
                  if x.get("p3_closed_bar_risk_audit",{}).get("status")==
                  "HISTORICAL_RISK_GEOMETRY_PASS_NOT_EXECUTABLE"]
    return {
        "version": VERSION,
        "status": "OKX_5M_RESEARCH_ONLY" if good else "FAIL_CLOSED_PARTIAL_5M_DATA",
        "source": "OKX_USDT_SWAP_TRADE_AND_MARK_PUBLIC_ONLY",
        "observed_at_utc": utc_iso(anchor),
        "daily_watchlist_as_of_utc": daily_day,
        "latest_closed_bar_ms": last_bar,
        "latest_closed_bar_utc": utc_iso(close_ms),
        "latest_bar_observation_lag_ms": lag_ms,
        "on_time_for_new_signal": fresh,
        "repeated_bar": repeat,
        "missed_5m_intervals_since_previous": missed,
        "market_spring_summer_research_permission": market_permission,
        "watchlist_size": total_pool,
        "five_minute_qualified_symbol_count": len(watchlist),
        "five_minute_scan_started": True,
        "five_minute_turn_observations": technical,
        "combined_daily_5m_research_observations": combined,
        "p3_retrospective_risk_geometry_pass_observations":geometries,
        "daily_5m_research_overlap_only_not_original_md_signal": True,
        "candidates": candidates,
        "failures": failures,
        "daily_three_setups_certified": False,
        "next_bar_execution_open_verified": False,
        "entry_targets_and_mark_stop_verified": False,
        "trade_signal_count": 0,
        "shadow_trade_count": 0,
        "eligible_for_order": False,
        "permitted_real_order": False,
        "binance_paper_ledger_touched": False,
        "hard_stop_reasons": [
            "GITHUB_ACTIONS_SCHEDULE_IS_BEST_EFFORT_NOT_5M_SLA",
            "DAILY_THREE_BUY_SETUPS_NOT_IN_5M_FEED",
            "NEXT_BAR_OPEN_REFERENCE_ONLY_KNOWN_RETROSPECTIVELY",
            "P3_SWAP_RESISTANCE_GEOMETRY_NOT_LIVE_ORDER_FILLS",
            "NO_APPROVAL_FOR_PAPER_OR_LIVE_ORDERS",
        ],
    }

def render(result):
    rows = [
        "# Bit浪浪｜OKX 5分钟只读监控",
        "",
        f"状态：**{result['status']}**；观测时间：{result.get('observed_at_utc', '未获取')}。",
        "",
        f"- 最新完整5分钟K线收盘：{result.get('latest_closed_bar_utc', '未验证')}",
        f"- 本次完整K线延迟：{result.get('latest_bar_observation_lag_ms', '未验证')} ms；允许新信号：{result.get('on_time_for_new_signal', False)}",
        f"- 较上次漏掉5分钟周期：{result.get('missed_5m_intervals_since_previous', '首次采集')}",
        f"- 原文春夏研究许可：{'通过' if result.get('market_spring_summer_research_permission') else '未通过'}",
        f"- 观察池：{result.get('watchlist_size', 0)}只；当日三项均通过且春夏许可通过：{result.get('five_minute_qualified_symbol_count', 0)}只；观察到5分钟拐点：{len(result.get('five_minute_turn_observations', []))}只",
        f"- 日线P1研究买点与5分钟同时满足（非交易信号）：{len(result.get('combined_daily_5m_research_observations', []))}只",
        f"- P3下一根已收盘K线风险几何通过（事后研究，不可执行）：{len(result.get('p3_retrospective_risk_geometry_pass_observations', []))}只",
        "",
        "| 币种 | 5分钟观测 | K线/Mark证据 |",
        "|---|---|---|",
    ]
    for row in result.get("candidates", []):
        detail = "已对齐7根完整K线" if row.get("closed_bar_count_aligned") == 7 else "不满足"
        buy=row.get("daily_buy_point",{})
        if buy:
            detail += "；日线P1："+buy.get("status","未验证")
        p3_status=row.get("p3_closed_bar_risk_audit",{}).get("status")
        if p3_status:
            detail += "；P3："+p3_status
        rows.append(f"| {row['symbol']} | {row['status']} | {detail} |")
    rows += [
        "",
        "**NO TRADE：5分钟止跌仅为必要确认，并非独立买点。**",
        "P3可用下一根**已经收盘**K线历史开盘价计算风险几何；真实下一根开盘可执行价、Mark止损单、两档止盈及费率未实盘验证。",
        "GitHub Actions定时可能延迟/漏跑，过期信号绝不回补成模拟成交。",
        "本程序只读公开行情；不触碰原Binance HALTED账本，不调用真实下单接口。",
    ]
    if result.get("status") == "SKIPPED_PRECONDITIONS":
        rows.append("**SKIPPED：市场季节或最新完整日三项硬指标未通过，未发起任何5分钟API请求。**")
        rows.append("跳过原因：" + result.get("skip_reason", "unknown"))
    elif result.get("status") == "SKIPPED_DATA_NOT_READY":
        rows.append("**SKIPPED：UTC日线尚未准备好，5分钟扫描未启动；不能复用旧日线。**")
        rows.append("跳过原因：" + result.get("skip_reason", "unknown"))
    for item in result.get("failures", []):
        rows.append(f"- 数据失败 {item['symbol']}：{item['error']}")
    if "error" in result:
        rows.append("- 采集阻塞：" + result["error"])
    return "\n".join(rows) + "\n"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--gate-only", action="store_true",
                        help="Check cached daily season + independent three gates; do not call OKX")
    parser.add_argument("--previous")
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    destination = pathlib.Path(args.out_dir)
    destination.mkdir(parents=True, exist_ok=True)
    try:
        snapshot = json.loads(pathlib.Path(args.snapshot).read_text(encoding="utf8"))
        previous = (json.loads(pathlib.Path(args.previous).read_text(encoding="utf8"))
                    if args.previous and pathlib.Path(args.previous).is_file() else None)
        if args.gate_only:
            now_ms = int(time.time() * 1000)
            skip = make_skip_report(snapshot, now_ms)
            if skip is None:
                season, qualified, day, pool_count = load_snapshot(snapshot, now_ms)
                gate = {"status":"GATE_READY","daily_day_utc":day,
                        "market_spring_summer_research_permission":season,
                        "watchlist_size":pool_count,
                        "eligible_symbols":[x["symbol"] for x in qualified],
                        "eligible_count":len(qualified)}
                (destination/"gate.json").write_text(
                    json.dumps(gate,ensure_ascii=False,sort_keys=True,indent=2)+"\n",
                    encoding="utf8")
                print("BITLANGLANG_GATE_READY",gate["eligible_symbols"])
                return
            report = skip
        else:
            report = scan(okx.OKXShadow(), snapshot, previous=previous)
    except Exception as exc:
        known_midnight_gap = (
            args.gate_only and isinstance(exc, FiveMinuteError) and
            str(exc) in ("DAILY_SNAPSHOT_NOT_LATEST_CLOSED_UTC_DAY",
                         "DAILY_SNAPSHOT_STALE_OR_FUTURE"))
        report = {
            "version": VERSION,
            "status": "SKIPPED_DATA_NOT_READY" if known_midnight_gap else "FAIL_CLOSED",
            "error": type(exc).__name__ + ": " + str(exc)[:250],
            "skip_reason": str(exc)[:150] if known_midnight_gap else None,
            "five_minute_scan_started": False,
            "exchange_api_requests_during_5m_scan": 0,
            "observed_at_utc": utc_iso(int(time.time() * 1000)),
            "eligible_for_order": False, "permitted_real_order": False,
            "trade_signal_count": 0, "shadow_trade_count": 0,
            "binance_paper_ledger_touched": False,
        }
    (destination / "five_minute.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf8")
    (destination / "five_minute.md").write_text(render(report), encoding="utf8")
    print("BITLANGLANG_FIVE_MINUTE", report["status"],
          "candidates", len(report.get("candidates", [])),
          "turns", len(report.get("five_minute_turn_observations", [])))
    sys.exit(0 if report["status"] in ("OKX_5M_RESEARCH_ONLY",
                                      "SKIPPED_PRECONDITIONS",
                                      "SKIPPED_DATA_NOT_READY") else 3)

if __name__ == "__main__":
    main()
