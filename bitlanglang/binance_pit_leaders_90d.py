#!/usr/bin/env python3
"""One historical day's PIT top-10 followup: original three gates, 90-day bars.

The leaderboard is loaded from the independently validated 760-symbol audit.
For historical months, fetch Binance Vision monthly Spot 1d ZIP+CHECKSUM.
For the target month, use already closed UTC daily ZIP+CHECKSUM, to avoid
waiting for the next month's monthly release. Never fabricate or forward fill
missing candles. Existing historical_pit_universe_v1.reconstruct() computes
all three frozen proxy gates; this adapter cannot certify a 30d warmed
watchlist, market trading-status history, or any live/paper trade.
"""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, pathlib, urllib.error, urllib.parse
import binance_archive_audit as archive
import binance_full_pit_archive as full
import historical_pit_universe_v1 as pit

DAYS=90
MAX_MONTHS=5
VERSION="bitlanglang-pit-leader-90d-v1"
UTC=dt.timezone.utc

def months(start,end):
    current=start.replace(day=1)
    final=end.replace(day=1)
    while current<=final:
        yield current.year,current.month
        if current.month==12:current=current.replace(year=current.year+1,month=1)
        else:current=current.replace(month=current.month+1)

def historical_month(symbol,year,month,download):
    name=f"{symbol}-1d-{year}-{month:02d}.zip"
    uri=(archive.BASE+"data/spot/monthly/klines/"
         +urllib.parse.quote(symbol,safe="")+"/1d/"
         +urllib.parse.quote(name,safe=""))
    try:manifest=download(uri+".CHECKSUM")
    except urllib.error.HTTPError as e:
        if e.code!=404:raise
        try:download(uri)
        except urllib.error.HTTPError as v:
            if v.code==404:return [],{"month":f"{year}-{month:02d}","status":"DOUBLE_404"}
            raise
        raise ValueError("MONTHLY_CHECKSUM_MISSING_BUT_ZIP_EXISTS")
    raw=download(uri)
    sha=archive.verify_checksum(raw,manifest,name)
    bars=pit.parse_archive(raw,symbol,(year,month))
    # Verify exact calendrical boundaries, even if frozen monthly parser accepts
    # files with badly labelled month or nan timestamps.
    if any(dt.datetime.fromtimestamp(b["t"]/1000,UTC).year!=year
           or dt.datetime.fromtimestamp(b["t"]/1000,UTC).month!=month for b in bars):
        raise ValueError("ARCHIVE_MONTH_CANDLE_OUTSIDE_EXPECTED_MONTH")
    return bars,{"month":f"{year}-{month:02d}","status":"PASS",
                 "zip_sha256":sha,"daily_bars":len(bars)}

def history(symbol,day,download):
    day_obj=dt.date.fromisoformat(day)
    start=day_obj-dt.timedelta(days=DAYS-1)
    wanted_months=list(months(start,day_obj))
    if len(wanted_months)>MAX_MONTHS:raise ValueError("90DAY_SPAN_TOO_MANY_MONTHS")
    all_candles={};sources=[]
    for y,m in wanted_months:
        if (y,m)==(day_obj.year,day_obj.month):
            beginning=max(start,dt.date(y,m,1))
            current=beginning
            while current<=day_obj:
                item=full.audited_day(symbol,current.isoformat(),download)
                sources.append({"daily":current.isoformat(),"status":item["status"],
                                "zip_sha256":item.get("archive_sha256")})
                if item["status"]=="PASS":
                    t=item["open_time_ms"]
                    if t in all_candles:raise ValueError("DUPLICATE_90D_CANDLE")
                    all_candles[t]=item["candle"]
                current+=dt.timedelta(days=1)
        else:
            bars,proof=historical_month(symbol,y,m,download)
            sources.append(proof)
            for b in bars:
                t=b["t"]
                if t in all_candles:raise ValueError("DUPLICATE_MONTH_90D_CANDLE")
                all_candles[t]=b
    stamps=[pit.dayts(start+dt.timedelta(days=i)) for i in range(DAYS)]
    exact={t:all_candles[t] for t in stamps if t in all_candles}
    missing=[(start+dt.timedelta(days=i)).isoformat() for i,t in enumerate(stamps)
             if t not in all_candles]
    return exact,{"status":"PASS_90D" if not missing else "INSUFFICIENT_90D",
                  "symbol":symbol,"date_utc":day,"first_day":str(start),
                  "last_day":day,"verified_bars":len(exact),"missing_days":missing,
                  "sources":sources}

def verify_leaders(merged,download=archive.retrieve,now=None):
    now=now or dt.datetime.now(UTC)
    day=merged.get("asof_day_utc")
    if (merged.get("status")!="HISTORICAL_RANK_OBSERVATIONAL_ONLY"
        or merged.get("original_P2_full_market_rank_certified") is not False
        or not isinstance(day,str) or dt.date.fromisoformat(day)>=now.date()-dt.timedelta(days=1)
        or merged.get("historical_archived_symbols_checked",0)<300
        or merged.get("unexpected_data_errors")!=0):
        raise ValueError("UNVERIFIED_FULL_ARCHIVED_PIT_RANK_SOURCE")
    expected=merged.get("observed_market_top10_symbols")
    if (not isinstance(expected,list) or len(expected)!=10
        or len(set(expected))!=10 or "BTCUSDT" in expected
        or "ETHUSDT" in expected
        or any(not archive.valid_symbol(s) for s in expected)):
        raise ValueError("UNVERIFIED_TOP10_SYMBOLS")
    symbols=["BTCUSDT"]+expected
    observations=[];data={}
    for sym in symbols:
        candles,evidence=history(sym,day,download)
        observations.append(evidence)
        data[sym]=candles
        if sym=="BTCUSDT" and evidence["status"]!="PASS_90D":
            raise ValueError("BTC_90D_UNAVAILABLE_NO_GATE_CHECK")
        stamp=pit.dayts(dt.date.fromisoformat(day))
        prev=stamp-archive.DAY_MS
        if prev not in candles or stamp not in candles:
            raise ValueError("LEADER_MISSING_LAST_TWO_CLOSED_DAILY_BARS_"+sym)
    snap=pit.reconstruct(data,dt.date.fromisoformat(day))
    actual=[r["symbol"] for r in snap["original_market_top10"]]
    if actual!=expected:raise ValueError("FROZEN_PIT_RANK_ORDER_PARITY_FAILED")
    evidence={r["symbol"]:r for r in observations}
    leaders=[]
    for row in snap["original_market_top10"]:
        symbol=row["symbol"]
        leaders.append({"rank":row["rank"],"symbol":symbol,
                        "daily_return_pct":row["pct_utc_24h_close_to_close"],
                        "history_status":evidence[symbol]["status"],
                        "history_verified_days":evidence[symbol]["verified_bars"],
                        "history_missing_days":evidence[symbol]["missing_days"],
                        "gate":row["leader_gate"]})
    return {"version":VERSION,
            "status":"PIT_90D_LEADER_GATES_OBSERVED_NOT_TRADABLE",
            "day_utc":day,"archived_roster_sha256":merged["roster_sha256"],
            "source_original_pit_rank_count":merged["ranked_count"],
            "ranking_reproduced_identically":True,
            "frozen_ranking_and_gate_function":"historical_pit_universe_v1.reconstruct",
            "btc_90d_verified":True,
            "leaders":leaders,"archive_proofs":observations,
            "historical_point_in_time_active_membership_certified":False,
            "watchlist_30d_warmup_reconstructed":False,
            "original_P2_full_market_rank_certified":False,
            "eligible_for_live_paper_entries":False,
            "never_retroactively_enter_missed_5m_bars":True}

def markdown(report):
    parts=["# Bit浪浪｜历史PIT前十与90日三门槛复核","",
           "历史收盘日："+report["day_utc"],
           "状态：**"+report["status"]+"**","",
           "|排名|币种|UTC日涨幅|90日K线|三门槛代理结果|",
           "|---:|---|---:|---|---|"]
    for r in report["leaders"]:
        gate=r["gate"]
        gates=("未形成有效门槛验证" if r["history_status"]!="PASS_90D"
               else "①"+str(bool(gate.get("hard1_good_daily_structure")))+
                    " ②"+str(bool(gate.get("hard2_first_wave_volume")))+
                    " ③"+str(bool(gate.get("hard3_relative_strength"))))
        parts.append(f'|{r["rank"]}|{r["symbol"]}|{r["daily_return_pct"]:+.2f}%|'
                     f'{r["history_verified_days"]}/90|{gates}|')
    parts+=["","原历史PIT排序及三门槛函数未修改。",
            "**重要：三门槛是项目既有历史研究代理，不包含完整历史可交易状态、30日观察池预热、次日5分钟触发及最新Funding。所有结果仅作研究观察，禁止用于自动交易。**"]
    return "\n".join(parts)+"\n"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source-file",required=True)
    p.add_argument("--out-dir",required=True)
    args=p.parse_args()
    output=pathlib.Path(args.out_dir);output.mkdir(parents=True,exist_ok=True)
    try:
        merged=json.loads(pathlib.Path(args.source_file).read_text(encoding="utf8"))
        report=verify_leaders(merged)
        passed=True
    except Exception as exc:
        report={"version":VERSION,"status":"FAIL_CLOSED",
                "error":type(exc).__name__+": "+str(exc)[:250],
                "original_P2_full_market_rank_certified":False,
                "eligible_for_live_paper_entries":False}
        passed=False
    (output/"leaders_90d_audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf8")
    (output/"leaders_90d_audit.md").write_text(markdown(report) if passed
          else "# Bit浪浪90日门槛验证未通过\n\n"+report["error"]+"\n",encoding="utf8")
    print("BITLANGLANG_PIT_LEADERS_90D",report["status"],report.get("error",""))
    raise SystemExit(0 if passed else 3)

if __name__=="__main__":main()
