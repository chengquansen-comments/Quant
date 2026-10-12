#!/usr/bin/env python3
"""Sharded Alpaca US-equity discovery & historical SIP collector.

This is a CURRENT asset snapshot. It is NEVER a point-in-time historical
constituent database or survivorship-bias-free retrospective universe.
Shards are deterministic via immutable asset id. No orders or prediction.
"""
import csv
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

ROOT=pathlib.Path(__file__).resolve().parent
OUT=ROOT/"output"/"universe"
STOCK_EXCHANGES={"NYSE","NASDAQ","AMEX","ARCA","BATS","NYSEARCA"}
MARKET_DATA_BASE="https://data.alpaca.markets"
ASSET_BASES=("https://paper-api.alpaca.markets","https://api.alpaca.markets")
SYMBOL_REGEX=re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,14}$")
MIN_LOOKBACK_BARS=220

def request_json(url,key,secret,max_attempts=4):
    req=urllib.request.Request(url,headers={
        "APCA-API-KEY-ID":key,"APCA-API-SECRET-KEY":secret,
        "accept":"application/json"})
    for retry in range(max_attempts):
        try:
            with urllib.request.urlopen(req,timeout=40) as handle:
                return json.load(handle)
        except urllib.error.HTTPError as exc:
            if exc.code in (401,403):
                raise PermissionError("ALPACA_HTTP_"+str(exc.code)) from None
            if exc.code in (429,500,502,503,504) and retry<max_attempts-1:
                time.sleep(min(2**retry,8))
                continue
            raise RuntimeError("ALPACA_HTTP_"+str(exc.code)) from None
    raise RuntimeError("ALPACA_RETRY_EXHAUSTED")

def fetch_assets(key,secret):
    errors=[]
    for base in ASSET_BASES:
        url=base+"/v2/assets?"+urllib.parse.urlencode({"asset_class":"us_equity"})
        try:
            assets=request_json(url,key,secret)
            if not isinstance(assets,list) or not assets:
                raise ValueError("empty or invalid Alpaca assets listing")
            return assets,base
        except PermissionError as exc:
            errors.append(base+":"+str(exc))
    raise RuntimeError("ALPACA_ASSET_PERMISSION_FAILED "+",".join(errors))

def prepare_universe(assets,shard_id,shard_count,symbol_cap=0):
    if not isinstance(shard_count,int) or shard_count<1 or shard_count>2048:
        raise ValueError("invalid shard_count")
    if not 0<=shard_id<shard_count:
        raise ValueError("shard_id out of range")
    if symbol_cap<0:
        raise ValueError("symbol_cap must be >=0")
    seen_ids=set()
    seen_symbols=set()
    selected=[]
    all_eligible=[]
    tally={"input_asset_records":len(assets),"active_records":0,
           "inactive_records":0,"excluded_otc_or_unknown_exchange":0,
           "excluded_nontradable":0,"excluded_invalid_symbol":0,
           "excluded_invalid_asset_id":0,"excluded_duplicate":0}
    for asset in assets:
        if not isinstance(asset,dict):
            continue
        status=asset.get("status")
        if status=="active":tally["active_records"]+=1
        else:tally["inactive_records"]+=1
        if asset.get("class",asset.get("asset_class"))!="us_equity":
            continue
        if status!="active":
            continue
        if not asset.get("tradable"):
            tally["excluded_nontradable"]+=1
            continue
        exchange=str(asset.get("exchange","")).upper()
        if exchange not in STOCK_EXCHANGES:
            tally["excluded_otc_or_unknown_exchange"]+=1
            continue
        symbol=str(asset.get("symbol","")).upper()
        if not SYMBOL_REGEX.fullmatch(symbol):
            tally["excluded_invalid_symbol"]+=1
            continue
        asset_id=str(asset.get("id",""))
        if not asset_id:
            tally["excluded_invalid_asset_id"]+=1
            continue
        if asset_id in seen_ids or symbol in seen_symbols:
            tally["excluded_duplicate"]+=1
            continue
        seen_ids.add(asset_id)
        seen_symbols.add(symbol)
        record={"asset_id":asset_id,"symbol":symbol,"exchange":exchange,
                "status":"active","tradable":True,
                "name":str(asset.get("name",""))[:300],
                "fractionable":bool(asset.get("fractionable",False))}
        all_eligible.append(record)
    all_eligible.sort(key=lambda r:(r["symbol"],r["asset_id"]))
    for record in all_eligible:
        shard=int(hashlib.sha256(record["asset_id"].encode()).hexdigest()[:16],16)%shard_count
        if shard==shard_id:
            selected.append(record)
    # The cap must not sample only alphabetically early symbols (e.g. A*)!
    # Hash-rank each asset within its stable shard, independently of ticker.
    selected.sort(key=lambda r:hashlib.sha256(("phase2-sample:"+r["asset_id"]).encode()).hexdigest())
    before_cap=len(selected)
    if symbol_cap:
        selected=selected[:symbol_cap]
    tally["eligible_current_assets"]=len(all_eligible)
    tally["eligible_in_shard_before_cap"]=before_cap
    tally["selected_in_shard_after_cap"]=len(selected)
    tally["shard_truncated_due_to_cap"]=bool(symbol_cap and before_cap>symbol_cap)
    tally["shard_fraction"]=(1/shard_count)
    snapshot_digest=hashlib.sha256(json.dumps(all_eligible,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return all_eligible,selected,tally,snapshot_digest

def _time_window(now,lookback_days):
    local=now.astimezone(ZoneInfo("America/New_York"))
    completed=local.date() if local.time()>=dt.time(17,0) else local.date()-dt.timedelta(days=1)
    end=now.astimezone(dt.timezone.utc)-dt.timedelta(minutes=30)
    start=local.date()-dt.timedelta(days=lookback_days)
    return start,completed,end

def fetch_bars(symbol,key,secret,now=None,lookback_days=650,fetcher=request_json):
    if not SYMBOL_REGEX.fullmatch(symbol):
        raise ValueError("invalid symbol")
    if lookback_days<30 or lookback_days>3650:
        raise ValueError("invalid historical lookback")
    now=now or dt.datetime.now(dt.timezone.utc)
    start,completed,end=_time_window(now,lookback_days)
    cursor=start
    end_date=end.date()
    results={}
    requests=0
    while cursor<=end_date:
        stop=min(cursor+dt.timedelta(days=29),end_date)
        cutoff=min(dt.datetime.combine(stop+dt.timedelta(days=1),dt.time.min,tzinfo=dt.timezone.utc),end)
        token=None
        pages=0
        while True:
            params={"symbols":symbol,"timeframe":"1Day","feed":"sip","adjustment":"split",
                    "start":dt.datetime.combine(cursor,dt.time.min,tzinfo=dt.timezone.utc).isoformat().replace("+00:00","Z"),
                    "end":cutoff.isoformat().replace("+00:00","Z"),"limit":"1000"}
            if token:params["page_token"]=token
            url=MARKET_DATA_BASE+"/v2/stocks/bars?"+urllib.parse.urlencode(params)
            response=fetcher(url,key,secret)
            requests+=1
            bars=response.get("bars",{}).get(symbol,[])
            if not isinstance(bars,list):
                raise ValueError("malformed Alpaca bars")
            for bar in bars:
                timestamp=dt.datetime.fromisoformat(bar["t"].replace("Z","+00:00"))
                date=timestamp.astimezone(ZoneInfo("America/New_York")).date()
                if date>completed:continue
                o,h,l,c,v=(float(bar[x]) for x in ("o","h","l","c","v"))
                if not (0<l<=min(o,c)<=max(o,c)<=h and v>=0):
                    raise ValueError("invalid OHLCV for "+symbol)
                tup=(o,h,l,c,v)
                prior=results.get(date.isoformat())
                if prior is not None and prior!=tup:
                    raise ValueError("conflicting overlapping bars for "+symbol)
                results[date.isoformat()]=tup
            token=response.get("next_page_token")
            if not token:break
            pages+=1
            if pages>100:raise RuntimeError("pagination limit reached")
        cursor=stop+dt.timedelta(days=1)
    rows=[[date,*values] for date,values in sorted(results.items())]
    return rows,requests,completed

def run(root=ROOT,env=None,fetch_assets_fn=fetch_assets,bars_fn=fetch_bars,now=None):
    env=dict(os.environ if env is None else env)
    key=env.get("APCA_API_KEY_ID");secret=env.get("APCA_API_SECRET_KEY")
    if not key or not secret:raise RuntimeError("MISSING_ALPACA_SECRETS")
    shard_id=int(env.get("US_UNIVERSE_SHARD_ID","0"))
    shards=int(env.get("US_UNIVERSE_SHARD_COUNT","64"))
    cap=int(env.get("US_UNIVERSE_SYMBOL_CAP","12"))
    lookback=int(env.get("US_UNIVERSE_LOOKBACK_DAYS","650"))
    assets,endpoint=fetch_assets_fn(key,secret)
    universe,selection,tally,digest=prepare_universe(assets,shard_id,shards,cap)
    now=now or dt.datetime.now(dt.timezone.utc)
    out=root/"output"/"universe"
    bars_dir=out/"bars"
    bars_dir.mkdir(parents=True,exist_ok=True)
    metadata_only=env.get("US_UNIVERSE_METADATA_ONLY","0")=="1"
    snapshot={"schema_version":"1.0","asof_observed_utc":now.isoformat(),
        "provider":"Alpaca assets v2","endpoint":endpoint,
        "universe_kind":"CURRENT_ACTIVE_ASSETS_SNAPSHOT_NOT_HISTORICAL_PIT",
        "survivorship_bias_free":False,"point_in_time_membership_available":False,
        "asset_id_and_symbol_are_current_asof_snapshot":True,
        "eligible_sha256":digest,"statistics":tally,"shard_id":shard_id,
        "shard_count":shards,"symbol_cap":cap,
        "selected_symbols":[x["symbol"] for x in selection],
        "coverage_limitations":["not past exchange constituents","inactive statuses lack effective dates",
        "nontradable, OTC and invalid symbols excluded","symbol changes require historical entity mapping",
        "assets listed today can be absent at an old historical date"]}
    (out/"universe_snapshot.json").write_text(json.dumps(snapshot,ensure_ascii=False,indent=2))
    # Capture even INACTIVE and non-tradable identities as-of API observation.
    # This is a real observed snapshot from now forward, not old historical PIT.
    full=[]
    for asset in assets:
        if not isinstance(asset,dict) or asset.get("class",asset.get("asset_class"))!="us_equity":
            continue
        full.append({"asset_id":str(asset.get("id","")),"symbol":str(asset.get("symbol","")),
            "name":str(asset.get("name",""))[:300],"status":str(asset.get("status","")),
            "exchange":str(asset.get("exchange","")),"tradable":bool(asset.get("tradable",False)),
            "fractionable":bool(asset.get("fractionable",False))})
    full.sort(key=lambda x:(x["asset_id"],x["symbol"]))
    if len(full)!=len(assets):
        raise ValueError("PIT_ARCHIVE_GATE_FAILED: unexpected non-equity records in US equity query")
    (out/"full_observed_assets.json").write_text(json.dumps(full,ensure_ascii=False,indent=2))
    (out/"current_eligible_assets.json").write_text(json.dumps(universe,ensure_ascii=False,indent=2))
    rows_audit=[]
    passed=0
    if metadata_only:
        selection=[]
    for n,asset in enumerate(selection,1):
        symbol=asset["symbol"]
        try:
            rows,requests,completed=bars_fn(symbol,key,secret,now=now,lookback_days=lookback)
            last=rows[-1][0] if rows else None
            if last is None or (completed-dt.date.fromisoformat(last)).days>7:
                state="STALE_OR_NO_BARS"
            elif len(rows)<MIN_LOOKBACK_BARS:
                state="INSUFFICIENT_HISTORY"
            else:
                state="PASS"
                passed+=1
            if rows:
                with (bars_dir/(symbol+".csv")).open("w",newline="",encoding="utf-8") as h:
                    writer=csv.writer(h)
                    writer.writerow(["date","open","high","low","close","volume"])
                    writer.writerows(rows)
            record={"symbol":symbol,"asset_id":asset["asset_id"],"status":state,
                    "bars":len(rows),"last_date":last,"requests":requests}
        except Exception as exc:
            record={"symbol":symbol,"asset_id":asset["asset_id"],"status":"FETCH_FAILED",
                    "error":type(exc).__name__+":"+str(exc)[:250]}
        rows_audit.append(record)
        print("US_UNIVERSE_SYMBOL "+json.dumps(record,ensure_ascii=False),flush=True)
    result={"status":"CENSUS_ONLY" if metadata_only else ("PASS_PARTIAL_COVERAGE" if rows_audit and passed else "NOT_USABLE"),
        "snapshot":snapshot,"requested_symbols":len(selection),
        "data_passed":passed,"symbol_results":rows_audit,"metadata_only":metadata_only,
        "historical_constituent_pit_verified":False,
        "true_oos_verified":False,"auto_trading_enabled":False,
        "validation_note":"PASS_PARTIAL_COVERAGE means some present-day symbols have sufficient bars, NOT a full market PIT sample."}
    (out/"universe_audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    lines=["# 当前美股全量目录与分片采集审计","",
        "**当前上市资产快照≠历史成分股时点库；不可宣称无幸存者偏差。**","",
        "- 资产来源："+endpoint+"/v2/assets",
        "- 资产快照时间（UTC）："+now.isoformat(),
        "- 可选的当前有效股票/ETF资产："+str(tally["eligible_current_assets"]),
        "- 非活跃记录（仅当下状态、没有退市日期）："+str(tally["inactive_records"]),
        "- 当前分片："+str(shard_id)+"/"+str(shards)+"；分片理论应抓："+str(tally["eligible_in_shard_before_cap"]),
        "- 本次上限："+str(cap)+"；本次实际抓取："+str(len(selection))+"；足够历史："+str(passed),
        "- 资产池SHA256："+digest,
        "- 结果："+result["status"],"",
        "| 标的 | 采集状态 | 日K数 | 最新交易日 | 请求数 |",
        "|---|---|---:|---|---:|"]
    for x in rows_audit:
        lines.append("| "+x["symbol"]+" | "+x["status"]+" | "+str(x.get("bars",0))+" | "+
                     str(x.get("last_date","—"))+" | "+str(x.get("requests",0))+" |")
    lines.extend(["","## 不可省略的限制","",
        "- 目前不具备官方过去每个交易日的完整上市与退市成分清单；本结果不允许回填过去后称为无偏。",
        "- 非活跃资产、历史更名、退市价格和生效日期均需独立供应商验证。",
        "- 分片未全抓或Symbol Cap触发时必须报告覆盖缺口。",
        "- 实际历史验证与前瞻OOS分别审计，不合并为单个通过状态。",
        "- 仅用于研究，无任何自动交易权限。",""])
    (out/"universe_report.md").write_text("\n".join(lines),encoding="utf-8")
    print("US_UNIVERSE_RESULT "+json.dumps({"status":result["status"],"all_asset_identities":len(full),"eligible":tally["eligible_current_assets"],
       "selected":len(selection),"data_passed":passed,"shard_truncated":tally["shard_truncated_due_to_cap"],
       "survivorship_bias_free":False,"metadata_only":metadata_only},ensure_ascii=False),flush=True)
    if not rows_audit and not metadata_only:
        raise RuntimeError("UNIVERSE_SHARD_EMPTY")
    if result["status"]=="NOT_USABLE":
        raise RuntimeError("UNIVERSE_SHARD_ALL_DATA_UNUSABLE")
    return result

if __name__=="__main__":
    try:run()
    except Exception as exc:
        print("US_UNIVERSE_FAILED "+type(exc).__name__+":"+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)
