#!/usr/bin/env python3
"""Read-only official Binance Vision S3 CommonPrefixes universe inventory.

Unlike CURRENT exchangeInfo, archive prefixes include delisted symbols.
An archive-ever symbol list still does NOT certify a symbol traded on each
historical day. No exchange routing, account access, paper orders or P2 rank.
"""
from __future__ import annotations
import argparse,datetime as dt,hashlib,json,pathlib,re,urllib.parse,urllib.request,xml.etree.ElementTree as ET
ENDPOINT="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
PREFIX="data/spot/daily/klines/"
NS="{http://s3.amazonaws.com/doc/2006-03-01/}"
MAX_PAGES=30
MAX_RESPONSE_BYTES=2500000

def fetch_xml(url,timeout=25):
    req=urllib.request.Request(url,headers={"User-Agent":"bitlanglang-official-archive-index/1.0"})
    with urllib.request.urlopen(req,timeout=timeout) as response:
        if response.status!=200:raise ValueError("S3_LIST_HTTP_"+str(response.status))
        body=response.read(MAX_RESPONSE_BYTES+1)
        if len(body)>MAX_RESPONSE_BYTES:raise ValueError("S3_LIST_PAGE_OVERSIZED")
        return body

def list_symbol_prefixes(fetch=fetch_xml):
    token=None;seen_tokens=set();symbols=set();pages=0
    while pages<MAX_PAGES:
        query={"list-type":"2","max-keys":1000,"delimiter":"/","prefix":PREFIX}
        if token:query["continuation-token"]=token
        url=ENDPOINT+"?"+urllib.parse.urlencode(query)
        xml=ET.fromstring(fetch(url))
        if xml.tag!=NS+"ListBucketResult":raise ValueError("UNKNOWN_S3_BUCKET_RESPONSE")
        actual=xml.findtext(NS+"Prefix")
        if actual!=PREFIX:raise ValueError("S3_PREFIX_RESPONSE_MISMATCH")
        for group in xml.findall(NS+"CommonPrefixes"):
            prefix=group.findtext(NS+"Prefix")
            if prefix is None or not prefix.startswith(PREFIX) or not prefix.endswith("/"):
                raise ValueError("UNEXPECTED_S3_SYMBOL_PREFIX")
            sym=prefix[len(PREFIX):-1]
            if not sym or "/" in sym or "\\" in sym:
                raise ValueError("UNSAFE_S3_SYMBOL_PREFIX")
            symbols.add(sym)
        pages+=1
        if xml.findtext(NS+"IsTruncated","false").lower()!="true":
            break
        token=xml.findtext(NS+"NextContinuationToken")
        if not token or token in seen_tokens:
            raise ValueError("S3_LIST_PAGINATION_MISSING_OR_REPEATED")
        seen_tokens.add(token)
    else:raise ValueError("S3_LIST_EXCEEDED_MAX_PAGES")
    all_names=sorted(symbols)
    archived_usdt=[s for s in all_names if s.endswith("USDT")]
    ascii_names=[s for s in archived_usdt if re.fullmatch(r"[A-Z0-9]{1,24}USDT",s)]
    unusual=[s[:64] for s in archived_usdt if s not in ascii_names]
    if len(ascii_names)<80 or "BTCUSDT" not in ascii_names:
        raise ValueError("S3_SPOT_USDT_CATALOG_TOO_SMALL")
    signature=hashlib.sha256(("\n".join(all_names)+"\n").encode("utf-8")).hexdigest()
    return {"version":"historical-spot-prefix-catalog-v1",
            "source":ENDPOINT,"source_prefix":PREFIX,
            "observed_at_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
            "status":"PASS_OFFICIAL_ARCHIVE_CATALOG_ONLY",
            "s3_listing_pages":pages,"all_archived_symbol_prefixes_count":len(all_names),
            "archived_usdt_ascii_count":len(ascii_names),
            "archived_usdt_ascii_symbols":ascii_names,
            "archived_usdt_total_count":len(archived_usdt),
            "archived_usdt_symbols":archived_usdt,
            "unusual_usdt_symbols":unusual,
            "ever_archived_symbol_roster_sha256":signature,
            "contains_delisted_archive_prefixes_potentially":True,
            "historical_day_membership_certified":False,
            "original_P2_full_market_rank_certified":False,
            "eligible_for_live_paper_entry":False}

def compare_rosters(ever_archived,current):
    old=set(ever_archived);new=set(current)
    if len(old)!=len(ever_archived) or len(new)!=len(current):
        raise ValueError("DUPLICATE_HISTORICAL_OR_CURRENT_SYMBOL")
    return {"status":"COMPARISON_COMPLETE",
            "historically_archived_usdt_count":len(old),
            "current_trading_usdt_count":len(new),
            "archived_and_current_count":len(old&new),
            "archive_only_count":len(old-new),
            "current_only_count":len(new-old),
            "archive_only_examples":sorted(old-new)[:30],
            "current_only_examples":sorted(new-old)[:30],
            "not_a_delisting_classification":True}

def markdown(report):
    lines=["# Bit浪浪｜官方历史现货归档币种目录","",
           "- 目录来源："+report["source"],
           "- S3 列举分页："+str(report["s3_listing_pages"]),
           "- 曾经归档交易对："+str(report["all_archived_symbol_prefixes_count"]),
           "- 曾经归档 USDT 交易对（含非ASCII）："+str(report["archived_usdt_total_count"]),
           "- 归档目录 SHA-256："+report["ever_archived_symbol_roster_sha256"],"",
           "**历史档案币种全集不等于某日真实在交易的币种全集。尚不能声称正式P2每日涨幅榜完整。**","",
           "非标准 USDT 交易对："+str(report["unusual_usdt_symbols"][:12]),""]
    comparison=report.get("current_vs_archive",{})
    if comparison.get("status")=="COMPARISON_COMPLETE":
        lines.extend(["## 当前与历史名单对照","",
                      "- 当前可交易 USDT："+str(comparison["current_trading_usdt_count"]),
                      "- 历史与当前交集："+str(comparison["archived_and_current_count"]),
                      "- 仅历史档案有："+str(comparison["archive_only_count"]),
                      "- 仅当前名单有："+str(comparison["current_only_count"]),
                      "","这些集合差异不能直接视作退市名单。"])
    return "\n".join(lines)+"\n"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out-dir",default="bitlanglang/historical_catalog")
    args=p.parse_args()
    out=pathlib.Path(args.out_dir);out.mkdir(parents=True,exist_ok=True)
    try:
        report=list_symbol_prefixes()
        # Cross-check against current market-only official Spot metadata,
        # without allowing failure in the current API to invalidate the archive.
        import binance_spot_universe_probe as current
        try:
            live=current.current_spot_universe(current.json_fetch(current.EXCHANGE_INFO_URL))
            report["current_vs_archive"]=compare_rosters(report["archived_usdt_symbols"],live)
        except Exception as exc:
            report["current_vs_archive"]={"status":"CURRENT_MARKET_METADATA_UNAVAILABLE",
                                           "error":type(exc).__name__+": "+str(exc)[:160]}
    except Exception as exc:
        report={"version":"historical-spot-prefix-catalog-v1",
                "status":"CATALOG_UNAVAILABLE","source":ENDPOINT,
                "error":type(exc).__name__+": "+str(exc)[:220],
                "historical_day_membership_certified":False,
                "original_P2_full_market_rank_certified":False,
                "eligible_for_live_paper_entry":False}
    (out/"catalog_audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    (out/"catalog_audit.md").write_text(markdown(report) if report["status"]=="PASS_OFFICIAL_ARCHIVE_CATALOG_ONLY"
          else "# Bit浪浪｜历史归档目录未通过\n\n"+report.get("error","") +"\n",encoding="utf-8")
    print("BITLANGLANG_ARCHIVED_SPOT_CATALOG",report["status"],
          report.get("archived_usdt_ascii_count",0),report.get("error",""))
    raise SystemExit(0 if report["status"]=="PASS_OFFICIAL_ARCHIVE_CATALOG_ONLY" else 3)

if __name__=="__main__":main()
