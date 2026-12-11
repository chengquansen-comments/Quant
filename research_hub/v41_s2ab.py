"""BTC v4.1 S2-A/B: frozen local provenance and sample support, without effect fitting."""
import argparse
import csv
import gzip
import io
import json
import math
import subprocess
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import duckdb

from .contracts import document, validate
from .evidence import bundle
from .v4_m0 import CURRENT, GITHUB, Inputs, V3, sha, stamp
from .v4_m3 import D, EIGHT, calculate

ROOT = "data/local/data_center"
MANIFEST = f"{ROOT}/normalized/manifest.json"
REGISTRY = f"{ROOT}/checkpoints/honghao2027/committed.json"
SCOPE = "research_hub/v41_s2ab_scope.json"
EPOCH = date(1970, 1, 1)
BUFFER = 15 * 60 * 1000
FUND_ORIGIN = int(datetime(2019, 9, 10, tzinfo=timezone.utc).timestamp() * 1000)
NEARBY = "nearby"
# Codes combine independently, so a matching payload does not erase timing gaps.
REASONS = {
    "no_public": 1, "no_commit": 2, "late_receipt": 4, "no_receipt": 8,
    "no_payload": 16, "mismatch": 32, "definition": 64, "duplicate": 128,
    "no_direct_cap": 256, "version_conflict": 512, "missing_record": 1024,
    "no_revision_history": 2048, "incomplete_session": 4096,
}


def same(a, b):
    return math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-14)


def day_keys(lo, hi):
    return [(lo + timedelta(days=i)).isoformat() for i in range((hi - lo).days + 1)]


def day_ms(day):
    return (date.fromisoformat(day) - EPOCH).days * D


def finite(value):
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError, OverflowError):
        return None


def raw_file(inputs, ref, records, kind):
    if ref not in records:
        if not ref:
            records[ref] = (None, None, None, {})
        else:
            path = (inputs.repo / ROOT / ref.replace(chr(92), "/")).resolve()
            if not path.is_relative_to((inputs.repo / ROOT / "raw" / "binance").resolve()):
                raise ValueError("unexpected Binance payload path")
            try:
                contents = inputs.read(path.relative_to(inputs.repo).as_posix())
            except FileNotFoundError:
                records[ref] = (None, None, None, {})
            else:
                plain = gzip.decompress(contents) if contents.startswith(bytes((31, 139))) else contents
                digest = sha(plain)
                obj = json.loads(plain)
                params = obj.get("request", {})
                good_source = obj.get("source") == "binance" and params.get("symbol") == "BTCUSDT"
                endpoint = params.get("endpoint", "")
                valid = endpoint == ("/api/v3/klines" if kind == "s" else "fundingRate")
                by_clock = defaultdict(list)
                for item in obj.get("payload", []):
                    if kind == "s" and isinstance(item, list) and len(item) >= 8:
                        when = int(item[0])
                        if when >= 10**14:
                            when //= 1_000
                    elif kind == "f" and isinstance(item, dict) and "fundingTime" in item:
                        when = int(item["fundingTime"])
                    else:
                        continue
                    by_clock[when].append(item)
                records[ref] = (sha(contents), digest, bool(good_source and valid and
                                path.name.split(".")[0] == digest), dict(by_clock))
    return records[ref]


def known_rows(inputs, cutoff, manifest):
    root = inputs.repo / ROOT
    with duckdb.connect(":memory:") as db:
        for table in ("bars", "observations"):
            db.read_parquet([str(root / f) for f in manifest["files"][table]], filename=True).create_view(table)
        spot = db.execute("""
          select session,open_time,close_time,quote_volume,collected_at,available_at,
                 raw_ref,revision,quality,filename,instrument_id
          from bars where source='binance' and market='spot' and symbol='BTCUSDT'
            and interval='1d' and close_time<=? and (collected_at<=? or collected_at is null)
          order by session,collected_at nulls last,revision,raw_ref
        """, [cutoff, cutoff]).fetchall()
        funding = db.execute("""
          select observation_time,value,published_at,collected_at,available_at,raw_ref,
                 revision,quality,unit,filename
          from observations where source='binance' and series='funding_rate'
            and instrument_id='binance:usdm:BTCUSDT' and observation_time<=?
            and (collected_at<=? or collected_at is null)
          order by observation_time,collected_at nulls last,revision,raw_ref
        """, [cutoff, cutoff]).fetchall()
        direct = db.execute("""
          select source,series,instrument_id,count(*) from observations
          where upper(replace(replace(series, '_', ''), '-', ''))
                in ('CAPREALUSD','CAPREALIZEDUSD','REALIZEDCAP','REALIZEDCAPUSD')
            and lower(instrument_id) like '%btc%' and observation_time<=?
            and (collected_at<=? or collected_at is null)
          group by 1,2,3 order by 1,2,3
        """, [cutoff, cutoff]).fetchall()
    inputs.read(MANIFEST)
    return spot, funding, direct


def audit_market(inputs, scope, cutoff):
    snapshot = inputs.read(MANIFEST)
    registry = inputs.read(REGISTRY)
    m = json.loads(snapshot)
    if (sha(snapshot) != scope["manifest_sha256"] or m["generation"] != scope["data_generation"]
            or sha(registry) != scope["frozen_receipt_registry_sha256"]):
        raise ValueError("frozen manifest generation or receipt registry differs")
    receipts = json.loads(registry)
    spot, funding, direct = known_rows(inputs, cutoff, m)
    records = {}
    by_kind = {"s": defaultdict(list), "f": defaultdict(list)}
    files = set()
    for kind, rows in (("s", spot), ("f", funding)):
        for row in rows:
            if kind == "s":
                key, opened, close, value, received, visible, ref, rev, quality, file, instrument = row
                unit, proxy = "USDT", None
                lookup, complete = opened, close + 1
                deadline = day_ms(key) + D + BUFFER
                grid = None
            else:
                key, value, proxy, received, visible, ref, rev, quality, unit, file = row
                lookup = opened = complete = key
                grid = (key + EIGHT // 2) // EIGHT * EIGHT
                deadline = ((grid - 1) // D + 1) * D + BUFFER
                instrument = "binance:usdm:BTCUSDT"
            files.add(Path(file).resolve().relative_to(inputs.repo).as_posix())
            raw_sha, canonical_sha, envelope_ok, index = raw_file(inputs, ref, records, kind)
            items = index.get(lookup, [])
            match = False
            taker_ok = None
            timestamp_unit = None
            if items and envelope_ok:
                item = items[0]
                if kind == "s":
                    timestamp_unit = "us" if int(item[0]) >= 10**14 else "ms"
                    raw_end = int(item[6]) // (1000 if timestamp_unit == "us" else 1)
                    raw_amount = finite(item[7])
                    match = (instrument == "binance:spot:BTCUSDT" and opened == day_ms(key)
                             and raw_end == close == opened + D - 1 and raw_amount is not None
                             and value is not None and value > 0 and same(raw_amount, value))
                    taker = finite(item[10]) if len(item) > 10 else None
                    taker_ok = match and taker is not None and 0 <= taker <= raw_amount * (1 + 1e-10)
                else:
                    timestamp_unit = "ms"
                    raw_amount = finite(item.get("fundingRate"))
                    match = (item.get("symbol") == "BTCUSDT" and unit == "ratio" and value is not None
                             and raw_amount is not None and same(raw_amount, value))
            match = bool(match and quality == "PASS" and len(items) == 1)
            if kind == "s":
                taker_ok = bool(taker_ok and match)
            # The store's metadata lacks a vendor vintage/first-public receipt. Its
            # FIRST_OBSERVED flag, the funding settlement proxy and the frozen
            # manifest's membership cannot prove the missing clocks.
            first_public = None
            receipt_candidate = receipts.get(ref)
            commit = None  # This receipt registry is scoped to honghao2027, not Binance.
            issues = ["no_public", "no_commit"]
            if not items:
                issues.append("no_payload")
            elif not match:
                issues.append("mismatch")
            if kind == "s" and (quality == "INCOMPLETE_OFFICIAL_SESSION" or close != opened + D - 1):
                issues.append("incomplete_session")
            if kind == "s" and not taker_ok or kind == "f" and unit != "ratio":
                issues.append("definition")
            if len(items) > 1:
                issues.append("duplicate")
            if received is None or visible is None:
                issues.append("no_receipt")
            elif not complete <= received <= deadline or not received <= visible <= deadline:
                issues.append("late_receipt")
            classification = "C" if match else "D"
            group = by_kind[kind][key]
            if group and rev != group[-1]["revision"]:
                issues.append("version_conflict")
            elif group:
                issues.append("duplicate")
            nearby_deadline = deadline if kind == "s" else lookup + BUFFER
            nearby = bool(received is not None and visible is not None and
                          complete <= received <= visible <= nearby_deadline)
            group.append({"kind":kind,"key":key,"instrument":instrument,"unit":unit,
                          "status":classification,"issues":issues,"matched":match,"taker_matched":taker_ok,
                          "normalized_quality":quality,
                          "observation_start_utc":stamp(opened),"observation_completed_utc":stamp(complete),
                          "cutoff_utc":stamp(deadline),"settlement_public_proxy_utc":stamp(proxy),
                          "first_public_same_version_utc":first_public,"received_utc":stamp(received),
                          "normalized_row_available_proxy_utc":stamp(visible),
                          "normalization_commit_utc":commit,"foreign_registry_candidate":stamp(receipt_candidate),
                          "manifest_generation_at_audit_cutoff":m["generation"],
                          "first_manifest_visible_utc":None,"normalized_file":Path(file).name,
                          "revision":rev,"previous_normalized_revision":group[-1]["revision"] if group else None,
                          "provider_previous_version":None,"raw_file_sha256":raw_sha,"raw_canonical_sha256":canonical_sha,
                          "raw_timestamp_unit":timestamp_unit,NEARBY:nearby,
                          "raw_rows_with_key":len(items),"settlement_slot_ms":grid,
                          "settlement_deviation_ms":key-grid if grid is not None else None})
    for f in sorted(files):
        inputs.read(f)
    spot_groups, funds = by_kind["s"], by_kind["f"]
    expected = day_keys(date.fromisoformat(min(spot_groups)), date.fromisoformat(max(spot_groups)))
    missing = [day for day in expected if day not in spot_groups]
    for day in missing:
        spot_groups[day] = [{"kind":"s","key":day,"status":"D","issues":["missing_record"],
                             "matched":False,"taker_matched":False,NEARBY:False}]
    matched_spot = {d for d, g in spot_groups.items() if any(row["matched"] for row in g)}
    matched_taker = {d for d, g in spot_groups.items() if any(row["taker_matched"] for row in g)}
    matched_funding = {t for t, g in funds.items() if any(row["matched"] for row in g)}
    slots = {r["settlement_slot_ms"] for t in matched_funding for r in funds[t]
             if r["matched"] and abs(r["settlement_deviation_ms"]) <= 1000}
    gaps = Counter(b-a for a,b in zip(sorted(matched_funding), sorted(matched_funding)[1:]))
    observed_near = {d for d, g in spot_groups.items() if any(r[NEARBY] and r["matched"] for r in g)}
    if observed_near != set(scope["nearby_spot_dates"]):
        raise ValueError(f"frozen near-close dates did not reproduce: {sorted(observed_near)}")
    near = [r for d in sorted(observed_near) for r in spot_groups[d]]
    summary = {
        "generation":m["generation"],"expected_spot_days":len(expected),"missing_spot_days":missing,
        "spot_days_without_a_matched_complete_payload":[
            {"session":d,"records":spot_groups[d]} for d in expected if d not in matched_spot],
        "market_normalized_rows":{"spot":len(spot),"funding":len(funding)},
        "matched_distinct_keys":{"quote":len(matched_spot),"taker":len(matched_taker),"funding":len(matched_funding)},
        "keys_with_extra_versions_or_duplicates":{"spot":sum(len(g)>1 for g in spot_groups.values()),
                                                  "funding":sum(len(g)>1 for g in funds.values())},
        "raw_groups":len(records),"raw_spot_timestamp_units":dict(Counter(
            row["raw_timestamp_unit"] for g in spot_groups.values() for row in g if row["matched"])),
        "funding_actual_spacing_ms":{str(k):v for k,v in sorted(gaps.items())},
        "funding_min_max_actual_spacing_ms":[min(gaps),max(gaps)],
        "funding_max_nominal_deviation_ms":max(abs(t-(t+EIGHT//2)//EIGHT*EIGHT) for t in matched_funding),
        "funding_8h_slots_missing":len(set(range(min(slots),max(slots)+1,EIGHT))-slots),
        "settlement_frequency_limit":"Observed interval differences and nominal slot gaps describe only matching rows; official historic schedule and completeness are unverified.",
        "target_file_count":len(files)
    }
    clocks = {
        "qualified_near_spot":near,"near_funding_settlement_rows":sum(row[NEARBY] for g in funds.values() for row in g),
        "same_version_public_proven":0,"same_version_binance_commit_proven":0,
        "any_record_in_foreign_receipt_registry":sum(row.get("foreign_registry_candidate") is not None
                                                     for table in by_kind.values() for g in table.values() for row in g),
        "unrecoverable_from_current_inputs":"No independently timed first-release or first-manifest receipt for these rows. Retained immutable Parquet membership has no commit timestamp. Current raw payload metadata binds source and request, not historical vendor version release.",
        "grades_and_reasons":{
            kind:{"grades":dict(Counter(r["status"] for g in table.values() for r in g)),
                  "reasons":dict(Counter(reason for g in table.values() for r in g for reason in r["issues"]))}
            for kind,table in by_kind.items()}
    }
    if (len(matched_spot),len(matched_taker),len(matched_funding)) != (3352,3352,7797):
        raise ValueError(f"frozen payload support differs: {summary['matched_distinct_keys']}")
    return summary, clocks, by_kind, (matched_spot, slots), direct


def audit_chain(inputs, scope, normalized_direct):
    binding = scope["chain_archive"]
    raw = inputs.fixed(binding["commit"],binding["path"],"已冻结社区档案，仅本地复算")
    if sha(raw) != binding["sha256"]:
        raise ValueError("chain archive differs from preregistered hash")
    table = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    direct_fields = [f for f in ("CapRealUSD","CapRealizedUSD") if f in table.fieldnames]
    data = defaultdict(list)
    for rec in table:
        data[rec["time"][:10]].append(rec)
    ledger = {}
    windows = []
    seen = set()
    for bounds in binding["windows"]:
        days = day_keys(*(date.fromisoformat(d) for d in bounds))
        if seen.intersection(days):
            raise ValueError("chain windows overlap")
        seen.update(days)
        scope_rows = []
        for day in days:
            group = data.get(day, [])
            row = group[0] if group else {}
            mvrv, cap, supply = [finite(row.get(f)) for f in ("CapMVRVCur","CapMrktCurUSD","SplyCur")]
            valid = len(group)==1 and all(x is not None and x>0 for x in (mvrv,cap,supply))
            implied = cap/mvrv if valid else None
            price = finite(row.get("PriceUSD"))
            ratio = abs(cap/(supply*price)-1) if valid and price and price>0 else None
            issues = ["no_public","no_receipt","no_commit","no_revision_history"]
            if not direct_fields and not normalized_direct:
                issues.append("no_direct_cap")
            if not group:
                issues.append("missing_record")
            elif len(group)>1:
                issues.append("duplicate")
            elif not valid:
                issues.append("definition")
            record = {"kind":"c","key":day,"status":"C" if valid else "D","issues":issues,
                      "row_count":len(group),"matched":valid,
                      "priced_supply_relative_gap":ratio,
                      "implied_mvrv_roundtrip_gap":abs(cap/implied-mvrv) if implied else None,
                      "archive_sha256":binding["sha256"],"source_revision":None,"first_public_same_version_utc":None,
                      "received_utc":None,"normalization_commit_utc":None}
            ledger[day] = [record]
            scope_rows.append(record)
        price_check = [r["priced_supply_relative_gap"] for r in scope_rows if r["priced_supply_relative_gap"] is not None]
        windows.append({"window":bounds,"expected_days":len(days),"archived_supplied":sum(r["matched"] for r in scope_rows),
                        "issued_archive_intersection":sum(r["matched"] for r in scope_rows),
                        "mvrv_implied_cap_roundtrip_max_abs":max((r["implied_mvrv_roundtrip_gap"]
                                        for r in scope_rows if r["implied_mvrv_roundtrip_gap"] is not None), default=None),
                        "market_cap_supply_price_check_rows":len(price_check),
                        "market_cap_supply_price_max_relative_gap":max(price_check,default=None),
                        "market_cap_supply_price_within_1e-6":sum(gap<=1e-6 for gap in price_check),
                        "A":0,"B":0,"row_audit_sha256":sha(document(scope_rows))})
    if len(seen)!=5789 or sum(x["archived_supplied"] for x in windows)!=5789:
        raise ValueError("frozen chain coverage did not reproduce")
    return {
        "windows_preregistered":windows,"candidate_budget":binding["candidate_budget"],
        "mvrv":"CapMVRVCur; market cap divided by realized cap under vendor definitions.",
        "market_cap_and_supply":"CapMrktCurUSD in USD and SplyCur in BTC; naive PriceUSD times supply is a descriptive same-table check, not a historically versioned price.",
        "direct_archive_fields":direct_fields,"direct_exact_series_in_frozen_normalized_snapshot":normalized_direct,
        "realized_cap_direct_status":"BLOCKED" if not direct_fields and not normalized_direct else "requires definition and version checks",
        "implicit_only":"CapMrktCurUSD / CapMVRVCur. Roundtrip is arithmetic, and the implied amount shares inputs and candidate budget with MVRV.",
        "version_limits":["No same-version first public, actual receipt or normalized commit evidence for archival rows.",
                          "Historical price version, source finality, chain reorg treatment, cost-basis revisions and publication archive unavailable in frozen bytes."],
        "license":"Coin Metrics community data CC BY-NC 4.0; verify noncommercial internal use and separate commercial, storage and redistribution rights before use. No licensed timeseries copied to this package.",
        "commercial_pit_future_gate":{
            "scope":"BTC, MVRV and direct Realized Cap, non-overlapping frozen periods 2010-07-18 through 2026-05-23; initial bounded sample and decisions in both windows",
            "accept":"Row first release, version predecessors and revision dates; pricing source/vintage; supply, output units, cost basis, reorg and finality method; signed hashes and a reproducible observation-to-decision clock.",
            "cost":"Vendor quote and spending ceiling unconfirmed; confirm internal, commercial, storage and redistribution terms before any contact or purchase.",
            "authorized_procurement_budget":0,"vendor_contacted":False}
    }, ledger


def audit_support(inputs, scope, archive):
    original_scope = json.loads(inputs.fixed(scope["support_scope_commit"],"research_hub/v4_m3_scope.json","M3 冻结样本规则"))
    protocol = json.loads(inputs.fixed(V3,f"{CURRENT}/artifacts/protocol.json","原C标签、训练、隔离与折界"))
    data = inputs.fixed(V3,f"{CURRENT}/factors/BTCUSDT.csv","冻结 Binance BTCUSDT 日因子档")
    counts = calculate(data,protocol,original_scope,(archive,(set(),set())))
    result = {}
    for h in (30,7,90):
        for key, alias in (("parent","binance_parent"),("joint_archive","archive"),("joint_strict_first_public","strict")):
            result[f"{h}/{alias}"] = counts[f"{h}/{key}"]
        # No public version was qualified in the record-level trace. An empty
        # public mask has the same support geometry as the empty strict mask.
        result[f"{h}/public_reconstruction"] = counts[f"{h}/joint_commit_proxy"]
    for key, fixed in (("binance_parent",(2342,77,1)),("archive",(2324,76,1))):
        row = result[f"30/{key}"]
        if (row["total"],row["separated"],row["complete_folds"]) != fixed:
            raise ValueError(f"original {key} support differs")
    deep = next(r for r in result["30/archive"]["threshold_sides"] if r["threshold"]==0.6 and r["side"]=="ge")
    if tuple(deep[k] for k in ("origins","separated","without_max_event","without_max_fold")) != (350,14,5,0):
        raise ValueError("frozen deep-tail baseline differs")
    reference = json.loads(inputs.fixed(scope["reference_only_commit"],
                         "research_hub/projects/crypto-cycle-surface/research/sample-support-v1/results.json",
                         "BTC-REF 只呈列已冻结敏感性"))
    ref = next(x for x in reference["horizons"] if x["scope"]=="c-reference-support-only" and x["horizon_days"]==30)
    return {"windows":result,"reference_coverage_only":ref,"deep_archive":deep,"formal_effect_eligible":False,
            "independent_forward":0,"old_365_closed":True,"frozen_admission":original_scope["effect_gate"]}


def base36(n):
    if n < 0:
        raise ValueError("record precedes frozen trace epoch")
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    s = digits[n%36]
    while n >= 36:
        n //= 36
        s = digits[n%36]+s
    return s


def trace_artifacts(market, chain, support, clocks):
    csv_text = io.StringIO(newline="")
    writer = csv.writer(csv_text,lineterminator="\n")
    writer.writerow(("kind","record","grade","detail"))
    groups = []
    for kind, table in [*market.items(),("c",chain)]:
        for key,g in sorted(table.items()):
            for v in g:
                offset = key-FUND_ORIGIN if kind=="f" else day_ms(key)//D
                codes = sum(REASONS[x] for x in set(v["issues"]))
                writer.writerow((kind,base36(offset),v["status"],format(codes,"x")))
                groups.append(v)
    for r in clocks["qualified_near_spot"]:
        writer.writerow(("near",r["key"],r["status"],json.dumps({k:r[k] for k in (
            "observation_completed_utc","cutoff_utc","received_utc","first_public_same_version_utc",
            "normalization_commit_utc","first_manifest_visible_utc","manifest_generation_at_audit_cutoff",
            "revision","previous_normalized_revision","provider_previous_version","raw_file_sha256")},
            ensure_ascii=False,separators=(",",":"))))
    for key,r in support["windows"].items():
        writer.writerow(("support",key,"",json.dumps([r["total"],r["separated"],r["complete_folds"]])))
    lines = b"".join((json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode() for r in groups)
    return csv_text.getvalue().encode(), lines, len(groups)


def run(repo, out, code, freeze):
    scope_bytes = subprocess.check_output(["git","show",f"{freeze}:{SCOPE}"])
    if Path(SCOPE).read_bytes().replace(bytes((13,10)),bytes((10,))) != scope_bytes:
        raise ValueError("preregistration changed after its publication")
    subprocess.run(["git","merge-base","--is-ancestor",freeze,code],check=True)
    scope = json.loads(scope_bytes)
    cutoff = int(datetime.fromisoformat(scope["cutoff_utc"]).timestamp()*1000)
    inputs = Inputs(repo)
    task = json.loads(inputs.fixed(scope["task_commit"],scope["task_path"],"Planning 正式任务"))
    validate("task",task)
    inputs.fixed(freeze,SCOPE,"执行前公开固定链上分层、版本及窗口")
    for link in task["source_refs"]:
        commit,path = link.split("/blob/",1)[1].split("/",1)
        inputs.fixed(commit,path,"Planning 固定来源")
    control_paths = [f"{ROOT}/control.json",f"{ROOT}/checkpoints/scheduler_stop.json"]
    for path in control_paths:
        inputs.read(path)
    ma, clocks, rows, archive, direct = audit_market(inputs,scope,cutoff)
    chain, chain_rows = audit_chain(inputs,scope,direct)
    support = audit_support(inputs,scope,archive)
    evidence, local_trace, n_trace = trace_artifacts(rows,chain_rows,support,clocks)
    for path in control_paths+[MANIFEST,REGISTRY]:
        inputs.read(path)
    limits = [
        "A 时点须同一版原始公示、真实接收、规范化提交及 manifest 可见均过钟。B 依赖合法的同版公开归档及首发证据，本次输入内无合格市场行。C 可作归档；D 为缺载荷、待后续接收或无法判定的目标。",
        "近钟六日仅有本机规范化行保留的实际接收线索。快照引用可核，无法用文件修改时间为首版、提交或首次 manifest 可见补钟。资金费 published_at 是结算代理。",
        "当前源的公开修订、许可与价格版本缺证；直接 Realized Cap 屏障保留。只发布派生审计状态、必要哈希及聚合证据，交易量、费率、成本估值和完整本机账本不上传。",
        "相同市场的数据替换不增加独立周期；保留 M1 至少两个完整宏观周期及 M3 的 32 标签、两个完整折、5% 和原 Holm/区块/稳健性门槛。365 日结案。",
    ]
    summary={"market-payload-audit":ma,"market-clock-rebuild":clocks,
             "chain-valuation-audit":chain,"support-recount":support}
    command=f"python -B -m research_hub.v41_s2ab H:/Quant <empty-output-dir> --code {code} --freeze {freeze}"
    manifest={"sources":list(inputs.pinned.values()),"data_window":"任务固定 generation 与截止",
              "assets":["Binance BTCUSDT spot","Binance BTCUSDT USD-M","BTC chain valuation"],
              "visibility":"A/B/C/D applies per version and decision origin; forward 0."}
    ma["input_sha256_index"] = {"source_count":len(inputs.local),"canonical_sha256":sha(document(inputs.local))}
    ma["row_trace"] = {"local_file":"row_trace.jsonl","rows":n_trace,"sha256":sha(local_trace),
                       "public_evidence_sha256":sha(evidence),"bitmask":REASONS,"funding_epoch_ms":FUND_ORIGIN}
    results={**{k:task[k] for k in ("protocol_version","project_id","task_id","task_version")},
             "run_id":scope["run_id"],"code_commit":code,"data_manifest":manifest,
             "experiment_results":[{"experiment_id":x["experiment_id"],"outcome":"完成冻结证据审计", "metrics":summary[x["experiment_id"]]}
                                   for x in task["experiments"]],
             "baseline_results":["Binance联合2324/76/1、父样本2342/77/1、BTC-REF覆盖3713/122/2；保留各自适用范围。"],
             "failed_experiments":["未恢复可合格的首次公开和提交链；直接Realized Cap缺口依旧；严格与公开共同均0；不运行正式效果实验。"],
             "robustness_results":["核对原始摘要、时间单位、实际资金费间隔、两个预注册区间、双侧阈值和最大事件/折剔除。"],
             "limitations":limits,"evidence_refs":[r["ref"] for r in manifest["sources"]],"reproduction_command":command}
    readme = f"""# BTC v4.1 S2-A/B 存量证据重建

固化了 {n_trace} 条逐记录判级。现货总量、主动买量各 3,352 日，资金费 7,797 条。六个近钟现货日期均缺可信同版发布与提交时间；公开重构与严格共同原点均为 0。Binance 现有归档联合为 2,324 原点、76 分离标签、1 完整折。链上两个预注册区间共 5,789 日，直接 Realized Cap 缺失。同源隐含量只作归档核对。阶段结论待 Planning 独立审阅。

[冻结任务](protocol.json) · [结构化结果及折/分层](results.json) · [逐记录判级](evidence.csv) · [数据清单](data_manifest.json) · [复算](reproduction.md) · [局限](limitations.md) · [账本](research_ledger.md)
"""
    reproduction = f"""# 复算

签出固定代码 {code}。采购预算 0。仅使用原研究主机已有 manifest、Parquet 和原始载荷，或授权持有其完全相同哈希的环境。Python 使用既有 DuckDB。复算不会调用数据端点。

    {command}

输出 bundle 下八文件。外层 row_trace.jsonl 含同版检查的时钟、版本、匹配标志及摘要。input_sha256.json 为本机路径与哈希，和 results.json 中市场载荷审计的汇总摘要核对。

GitHub 的 evidence.csv 用短记录避免复制历史行情。s 为现货日（同一行核验总量与主动量），f 为资金费，c 为链上日。record 为 base36，s、c 是 1970-01-01 的 UTC 日偏移，f 是自 {FUND_ORIGIN} UNIX 毫秒起的毫秒偏移。detail 是十六进制原因位掩码，对照 results.json 中市场载荷审计的 bitmask。一行一个版本，日期重复按抓取与版本次序，near 六行给出时钟及哈希字段，support 行依次是原点、分离标签、完整折。逐行设备级输入与总哈希可在持有本地冻结材料时复核。
"""
    next_plan = """# 研究账本

G1–G3：三批载荷已逐行追溯。六个现货近钟日保留归档。资金费区分实际结算、来源代理、真实接收与规范化可见。来源缺钟无法通过重新标注恢复。

G4–G6：BTC 两个连续预注册区间共用一个链上候选预算。保留归档和目标缺证，逐记录编码。直接成本指标、定义与许可后续分别验收。

G7：Binance 原观察结构不变，深跌侧 350 原点和 14 分离标签，去单一最大事件后 5，去最大折后 0。没有新增严格或可重构共同点。原门槛全部继承。

G8：若进一步研究，首先申请 BTC 单资产、既有现货六日和永续记录的可核版本和时点小样，或一个同源 MVRV/直接 Realized Cap 的有限 PIT 小样，二者按缺口分开。现有本地续核工程估算 0.5–2 人日，链上版次/许可核验 1–3 人日。商业报价和授权未取得。需有供应合同、支出上限、盖章版本和独立存档时钟。方案执行前由用户另行决定。样本更多无法把原 Binance 单完整折变成两个，也不会产生新独立跌势或宏观周期。
"""
    files={"README.md":readme.encode(),"results.json":document(results),"protocol.json":document(task),
           "evidence.csv":evidence,"data_manifest.json":document(manifest),"reproduction.md":reproduction.encode(),
           "limitations.md":("# 局限\n\n"+"\n".join(f"- {x}" for x in limits)+"\n").encode(),
           "research_ledger.md":next_plan.encode()}
    sealed,_ = bundle(task,files,seal=True)
    out.mkdir(parents=True,exist_ok=False)
    (out/"bundle").mkdir()
    for name, val in sealed.items():
        (out/"bundle"/name).write_bytes(val)
    (out/"row_trace.jsonl").write_bytes(local_trace)
    (out/"input_sha256.json").write_bytes(document(inputs.local))
    print(json.dumps({"coverage":ma["matched_distinct_keys"],"trace_rows":n_trace,
                      "near_days":len(clocks["qualified_near_spot"]),"outputs":str(out)}))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--code",required=True)
    p.add_argument("--freeze",required=True)
    a = p.parse_args()
    if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()!=a.code:
        raise ValueError("use pinned code")
    run(a.archive.resolve(),a.output,a.code,a.freeze)
