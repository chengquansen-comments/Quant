"""Read-only S2 preparation inventory; no fetching, fitting or storage writes."""
import argparse
import csv
import gzip
import io
import json
import math
import re
import subprocess
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import duckdb

from research_hub.v4_m0 import Inputs, check_older, sha
from research_hub.v4_m1 import midnight_next

ROOT="data/local/data_center"
V3="2a195c634d5675f2c3118ef23464d6354fe0f03c"
M1="a9ab7358a12671c92847b96bdbc2e3891380740e"
M3="930260efe6d0b727877fc1b2fb7ebfd2fe31f6c4"
S1="acffe132b737d17fd2cdd80181e6e43d4ddda809"
RECENT="aef672b602cc3787eba61cdb295865670e6a4f9e"
REMOTE_TAPE="data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery"
COIN="data/local/market_research/aiyuan_btc_cycle_aligned_inputs/coinmetrics.csv"
P="research_hub/projects/crypto-cycle-surface/tasks"
SIP="data/local/market_research/classic_all_weather"
DAY=86_400_000


def rows(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def stamp(x):
    return datetime.fromtimestamp(x/1000,timezone.utc).isoformat() if x is not None else None


def span(dates,cadence):
    days=sorted(set(dates))
    if not days:
        return {"observations":0,"first":None,"last":None,"calendar_missing_fraction":None}
    first,last=days[0],days[-1]
    target=None
    if cadence=="daily":
        target=(date.fromisoformat(last)-date.fromisoformat(first)).days+1
    elif cadence=="monthly":
        a,b=map(date.fromisoformat,(first,last))
        target=(b.year-a.year)*12+b.month-a.month+1
    elif cadence=="quarterly":
        a,b=map(date.fromisoformat,(first,last))
        target=((b.year-a.year)*12+b.month-a.month)//3+1
    return {"observations":len(days),"first":first,"last":last,"expected_periods":target,
            "calendar_missing_fraction":1-len(days)/target if target else None}


def ref(inputs,commit,task,run,name,reason):
    return inputs.fixed(commit,f"{P}/{task}/runs/{run}/{name}",reason)


def frozen_metrics(raw):
    return {r["experiment_id"]:r["metrics"] for r in json.loads(raw)["experiment_results"]}


def source_files(inputs,limit):
    manifest_path=ROOT+"/normalized/manifest.json"
    contents=inputs.read(manifest_path)
    for name in ("control.json","checkpoints/scheduler_stop.json"):
        if (inputs.repo/ROOT/name).is_file():
            inputs.read(ROOT+"/"+name)
    manifest=json.loads(contents)
    receipts=json.loads(inputs.read(ROOT+"/checkpoints/honghao2027/committed.json"))
    names=["CapMVRVCur","CapRealUSD","RealizedCap","ThermoCap","ThermalCap","SplyPrft","SupplyInProfit","LTH","STH",
           "openInterest","open_interest","taker_buy","liquidation","funding_rate","DGS2","DGS10","DTWEXBGS","NFCI",
           "BAMLH0A0HYM2","WALCL","WTREGEN","RRPONTSYD","TREAST","INDPRO","UNRATE","PAYEMS","OPHNFB"]
    upper={name.upper() for name in names}
    with duckdb.connect(":memory:") as db:
        for typ in ("observations","bars"):
            files=[str(inputs.repo/ROOT/f) for f in manifest["files"][typ]]
            db.read_parquet(files).create_view(typ)
        inventory=db.execute("select source,series,count(*) from observations group by 1,2 order by 1,2").fetchall()
        holdings=db.execute("""
         select source,series,instrument_id,observation_time,value,vintage_start,published_at,
                available_at,collected_at,quality,visibility,revision,raw_ref from observations
         where (source='binance' and instrument_id='binance:usdm:BTCUSDT')
            or source like 'honghao2027_%' or source in ('fred','cboe')
         order by source,series,observation_time,collected_at,revision,raw_ref
        """).fetchall()
        spot=db.execute("""
         select session,open_time,close_time,quote_volume,collected_at,available_at,quality,raw_ref,revision
         from bars where source='binance' and market='spot' and symbol='BTCUSDT' and interval='1d'
             and close_time<=? and collected_at<=?
         order by session,collected_at,revision,raw_ref
        """,[limit,limit]).fetchall()
    groups=defaultdict(list)
    for r in holdings:
        name=r[1].removeprefix("HH2027__").upper()
        keep=name in upper or "ASSETS" in name or name in {"M2SL","VIX"} or r[0].startswith("honghao2027_sec") or r[0]=="honghao2027_ecb_fx"
        if keep and r[3]<=limit and r[8] is not None and r[8]<=limit:
            groups[r[:3]].append(r)
    stats={}
    for (src,name,ins),rec in groups.items():
        valid=[r for r in rec if r[4] is not None and r[9]=="PASS"]
        days=[stamp(r[3])[:10] for r in valid]
        declared="monthly" if any(k in name for k in ("M2","M3")) and "BAML" not in name else "unknown_calendar"
        strict=[max(r[7],r[8],receipts[r[12]]) for r in valid if r[7] and r[8] and r[12] in receipts]
        pub=[r[6] for r in valid if r[6]]
        settlement_gaps=None
        if name=="funding_rate" and valid:
            eight_hours=DAY//3
            timed={int(round(r[3]/eight_hours)) for r in valid if abs(r[3]-round(r[3]/eight_hours)*eight_hours)<=1000}
            if timed:
                expected=max(timed)-min(timed)+1
                settlement_gaps={"expected_8h_slots":expected,"observed_slots":len(timed),
                                 "nominal_missing_fraction":1-len(timed)/expected,
                                 "off_grid_rows":sum(abs(r[3]-round(r[3]/eight_hours)*eight_hours)>1000 for r in valid),
                                 "interpretation":"按8小时参考时钟，非8小时合约结算安排须另核。"}
        stats[f"{src}/{name}/{ins}"]={
            **span(days,declared),"rows":len(rec),"valid_rows":len(valid),"invalid_row_fraction":1-len(valid)/len(rec),
            "funding_nominal_grid_check":settlement_gaps,
            "unique_timestamps":len({r[3] for r in valid}),"contained_published_field_rows":len(pub),
            "min_recorded_published_or_proxy":stamp(min(pub,default=None)),
            "first_local_received":stamp(min((r[8] for r in valid),default=None)),
            "receipt_join_rows_at_audit_cutoff":sum(x<=limit for x in strict),
            "first_commit_gated":stamp(min(strict,default=None)),
            "distinct_source_vintage_dates":len({r[5] for r in valid if r[5]}),
            "visibility":sorted({r[10] for r in rec if r[10]}),
        }
    inputs.read(manifest_path)
    return manifest,inventory,stats,spot,rows_spot(inputs,spot,receipts)


def rows_spot(inputs,spot,receipts):
    cache={}
    good={}
    for day,_,end,qty,received,available,quality,raw,rev in spot:
        if quality!="PASS" or qty is None or qty<=0:
            continue
        good.setdefault(day,(end,received,available,raw,rev,qty))
    taker_days=set()
    matched_quote=set()
    for day,(end,_,_,ref,_,qty) in good.items():
        if ref not in cache:
            rel=ROOT+"/"+ref.replace(chr(92),"/")
            try:
                raw=inputs.read(rel)
            except FileNotFoundError:
                cache[ref]={}
            else:
                obj=json.loads(gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw)
                payload=obj.get("payload",[])
                cache[ref]={int(r[6]):r for r in payload if isinstance(r,list) and len(r)>7}
        match=cache[ref].get(end)
        if not match or not math.isclose(float(match[7]),qty,rel_tol=1e-10):
            continue
        matched_quote.add(day)
        if len(match)>10 and match[10] not in (None,"") and 0<=float(match[10])<=qty*(1+1e-10):
            taker_days.add(day)
    near=[(day,stamp(rec[1])) for day,rec in good.items()
          if rec[0]<=rec[1] and rec[2] and max(rec[1],rec[2])<=rec[0]+900000]
    return {"session_span":span(good,"daily"),"matches_raw_quote":span(matched_quote,"daily"),
            "taker_quote_field_matches":span(taker_days,"daily"),"close_plus15m_near":near,
            "first_received":stamp(min(x[1] for x in good.values())),
            "exact_pub_records":0,"normalization_receipt_rows_in_matching_registry":sum(x[3] in receipts for x in good.values()),
            "revision_ids":len({x[4] for x in good.values()}),"vendor_first_release":None}


def onchain(inputs):
    raw=inputs.fixed(V3,COIN,"BTC 冻结Coin Metrics社区档案")
    contents=rows(raw)
    def valid(x):
        try:
            return math.isfinite(float(x))
        except (TypeError,ValueError):
            return False

    names={"mvrv":["CapMVRVCur"],"realized":["CapRealUSD","CapRealizedUSD"],
           "thermal":["ThermoCap","ThermalCap","RevAllTimeUSD","IssTotUSD","FeeTotUSD"],
           "supply":["SplyPrft","SplyLoss","SplyPctPrft"],"holders":["CapRealUSDSTH","CapRealUSDLTH"],
           "whale":["FlowInExNtv","FlowOutExNtv","FlowInExUSD","FlowOutExUSD"],
           "participation":["AdrActCnt","TxCnt","TxTfrCnt"]}
    index={}
    for key,aliases in names.items():
        direct={f:span([r["time"][:10] for r in contents if valid(r.get(f))],"daily")
                for f in aliases if f in contents[0]}
        index[key]={"fields":direct,"fields_not_in_this_file":[f for f in aliases if f not in contents[0]],
                    "first_published_verified":None,"received_for_historical_rows_verified":None,
                    "normalization_commit_verified":None,"revisions_verified":False}
    center=[r["time"][:10] for r in contents if all(valid(r.get(k)) and float(r[k])>0
                                                    for k in ("CapMVRVCur","CapMrktCurUSD","SplyCur"))]
    index["realized"]["implied_from_intersection"]=span(center,"daily")
    return index


def prospect_bounds(m1,m1_csv,m3,more):
    by=defaultdict(set)
    for r in rows(m1_csv):
        if r["mode"]=="P" and r["status"]=="fresh":
            d=date.fromisoformat(r["month_end"])
            by[r["series"]].add(d.year*12+d.month-1)
    both=by["USD"] & by["DGS10"]
    transform=[i for i in sorted(both) if {i-j for j in range(4)}<=both]
    c=m3["support-count"]["windows"]
    strata=c["30/joint_archive"]["threshold_sides"]
    ref=[x for x in more["horizons"] if x["scope"]=="c-reference-support-only" and x["horizon_days"]==30][0]
    return {
        "bounds_are_feasibility_arithmetic_not_effects":True,
        "btc":{"complete_reference_halving_intervals":3,"complete_binance_spot_halving_intervals":1,
               "extra_same_market_source_adds_independent_market_cycles":0,"nber_complete_joint_cycles":0},
        "macro":{"m1_all_public_strict":m1["cycle-mechanism"]["common_windows"],
                 "financial_two_public_months":len(both),"financial_3month_contiguous_transform_points":len(transform),
                 "financial_remaining_after_60_observed_training_points":max(len(transform)-60,0),
                 "required_complete_macro_cycles":2},
        "market":{"current_strict":c["30/joint_strict_first_public"],"current_archive":c["30/joint_archive"],
                  "existing_venue_parent_upper_bound":c["30/parent"],"reference_archive_sensitivity_30d":ref,
                  "deep":next(x for x in strata if x["threshold"]==0.6 and x["side"]=="ge"),
                  "forward_arithmetic":{"C1_warmup_plus_first_maturity_days":60+32,
                                        "C2_warmup_plus_first_maturity_days":22+32,
                                        "C1_earliest_32nd_mature_separated_days":60+32+31*31,
                                        "C2_earliest_32nd_mature_separated_days":22+32+31*31},
                  "minimum":{"separated":32,"complete_folds":2,"increment":0.05}},
        "old_365_closed":True,"independent_forward":0,
        "constraint":"预注册历史折固定。未来的数据或额外行情源不能使2016年前开始的旧Binance折出现真实训练数据，不能把同市场替换算新增独立事件。"
    }


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("quant_root",type=Path);ap.add_argument("output",type=Path);ap.add_argument("--code",required=True)
    args=ap.parse_args()
    if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()!=args.code:
        raise ValueError("require the pinned audit commit")
    scope_path=Path(__file__).with_name("audit_scope.json")
    scope=json.loads(scope_path.read_bytes())
    limit=int(datetime.fromisoformat(scope["cutoff_utc"]).timestamp()*1000)
    inputs=Inputs(args.quant_root)
    manifest,series,observations,_,quote=source_files(inputs,limit)
    cm=onchain(inputs)
    older=check_older(inputs)
    m1=frozen_metrics(ref(inputs,M1,"v4-m1-macro-clock-and-mechanism","multiscale-v4-m1-01","results.json","M1公开与严格覆盖"))
    m1rows=ref(inputs,M1,"v4-m1-macro-clock-and-mechanism","multiscale-v4-m1-01","evidence.csv","M1逐月完整性")
    m3=frozen_metrics(ref(inputs,M3,"v4-m3-recovery-clock-preregistration","multiscale-v4-m3-01","results.json","M3原始载荷及准入"))
    more=json.loads(inputs.fixed(RECENT,"research_hub/projects/crypto-cycle-surface/research/sample-support-v1/results.json","同市场主窗与参考档上界"))
    s1=frozen_metrics(ref(inputs,S1,"v4-1-s1-historical-scenario-review","cycle-scenarios-v4-1-s1-01","results.json","S1反例与证据等级"))
    ids={key:[] for key in ("banks","fx","yields","credit","tga","rrp","funding","expectations","activity","capex","productivity")}
    for key in observations:
        k=key.lower()
        for target,patterns in {"banks":["walcl","total_assets","eurosystem_assets"],"fx":["dtwex","ecb_fx"],
             "yields":["dgs2","dgs10"],"credit":["baml","nfci"],"tga":["wtregen","treast"],"rrp":["rrpontsyd"],
             "funding":["funding_rate"],"expectations":["fedfund","dff"],"activity":["indpro","unrate","payems"],
             "capex":["honghao2027_sec"],"productivity":["ophnfb"]}.items():
            if any(x in k for x in patterns):
                ids[target].append(key)
    base={}
    for candidate in scope["candidates"]:
        key=candidate["id"]
        sources=ids.get(key,[])
        extra={}
        if key in cm:
            extra=cm[key]
        if key in ("quote","taker"):
            chosen=quote["matches_raw_quote" if key=="quote" else "taker_quote_field_matches"]
            extra={"coverage":chosen,"first_received":quote["first_received"],
                   "close_plus15m_near_count":len(quote["close_plus15m_near"]),
                   "exact_pub_records":quote["exact_pub_records"],
                   "normalization_receipt_rows_in_matching_registry":quote["normalization_receipt_rows_in_matching_registry"],
                   "revision_ids":quote["revision_ids"]}
        if key=="funding":
            extra={k:m3["receipt-audit"][k] for k in ("funding_rows","funding_match_rows","funding_nearby_count","first_funding_received","funding_commit_qualified_ticks")}
        if key=="activity":
            extra={"frozen_initial_archives":older,
                   "monthly_public_proxy_clocks":{k:m1["clock-audit"]["series"][k]["first_public_proxy"]
                                                  for k in ("GDP","CPI")}}
        if key=="expectations":
            extra=older["DFF政策利率"]
        if key=="capex":
            extra={"meaning":"已登记公司申报、成本及存货是披露旁证；未核实统一CAPEX量表或原点可查序列。"}
        if key=="banks":
            extra=m1["clock-audit"]["series"]["WALCL"]
        where=bool(sources or any(x.get("observations",0)>0 for x in extra.get("fields",{}).values())
                   or extra.get("observations",0)>0 or key in ("mvrv","realized","thermal","quote","taker","funding","activity","expectations"))
        base[key]={"presence":"本轮已发现相关直接或代理数据" if where else "本轮核验范围内未找到目标本机数据",
                   "normalized_sources":{p:observations[p] for p in sources},"archives_or_proxy":extra,
                   "timestamp_interpretation":"published若为代理或结算不作精确首发；receipt聚合仅证明该批首次可见，不证明整段历史已有真实接收。",
                   "strict_claim":"没有按各历史决策点同时证明首版、真实接收及提交的新增样本。"}
    reg=inputs.read("internal/quant/factorhub/catalog.go").decode("utf-8")
    result={"version":scope["version"],"code_commit":args.code,"cutoff_utc":scope["cutoff_utc"],
            "registry_factor_definitions":len(set(re.findall(r'\bdef\("([a-z0-9_.-]+)"',reg))),
            "data_center_generation":manifest["generation"],"inventory_series_count":len(series),
            "all_candidates":[{**x,**base[x["id"]]} for x in scope["candidates"]],
            "catalog_spot_evidence":quote,"source_sha256_local":inputs.local,
            "fixed_git_sources":list(inputs.pinned.values()),"bounds":prospect_bounds(m1,m1rows,m3,more),
            "s1_closed_reference":s1["mechanism-falsification"]["base"],"scope":"only feasibility, no new feeds or fit"}
    args.output.mkdir(parents=True,exist_ok=False)
    (args.output/"inventory.json").write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+"\n",
                                              encoding="utf-8",newline="\n")
    columns=("priority","id","name","cadence","provisional_grade","presence","source_documents","cost","complexity","value","limit","data_detail_json")
    with (args.output/"inventory.csv").open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=columns,extrasaction="ignore",lineterminator="\n")
        writer.writeheader()
        for x in scope["candidates"]:
            b=base[x["id"]]
            writer.writerow({**x,"source_documents":" | ".join(x["source_documents"]),**b,
                             "data_detail_json":json.dumps(b,ensure_ascii=False,sort_keys=True,separators=(",",":"))})
    print(json.dumps({"rows":len(scope["candidates"]),"spot":quote,"macro":result["bounds"]["macro"],
                      "mvrv":cm["mvrv"],"therm":cm["thermal"]},ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
