"""Check a frozen factor family against the local FactorHub and inspect event support."""
import argparse
import csv
import hashlib
import json
import math
import statistics as st
import subprocess
from collections import Counter
from datetime import date, timedelta
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
P = json.loads((HERE / "protocol.json").read_text(encoding="utf-8"))
ASSETS = P["assets"]
SPECS = [spec for group in P["families"] for spec in group["specs"]]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def load():
    folder = ROOT / P["source"]
    verified = {}
    for run, expected in [(folder.name, None), *P["prior_reports"].items()]:
        directory = folder.parent / run
        receipt = json.loads((directory / "results.json").read_bytes())
        check(receipt["baseline"] == P["baseline"], run)
        files = {name: digest(directory / name) for name in ("ledger.json", "protocol.json", "report.md")}
        check(files["protocol.json"] == receipt["protocol_sha256"], run + " protocol")
        for name in ("report.md", "ledger.json"):
            check(files[name] == receipt["artifacts_sha256"][name], run + " " + name)
        if expected:
            check(files["report.md"] == expected, "Unfrozen prior study")
        else:
            check(receipt["verification"] == "PASS" and files["protocol.json"] == P["protocol_sha256"]
                  and files["ledger.json"] == P["ledger_sha256"], "Baseline identity")
        verified[run] = files
    ledger = json.loads((folder / "ledger.json").read_bytes())
    first, last = date.fromisoformat(P["warmup_start"]), date.fromisoformat(P["review"][1])
    days = [(first+timedelta(days=i)).isoformat() for i in range((last-first).days+1)]
    check(ledger["days"] == days[days.index(P["design"][0]):], "Unexpected calendar")
    prices = {s:[ledger["baskets"][s][day] for day in days] for s in ASSETS}
    check(all(math.isfinite(v) and v>0 for a in prices.values() for v in a), "Invalid price")
    return days, prices, verified


def reference(prices):
    # Independent fixed-formula reference for the 12 locked specifications only.
    close = [prices[s] for s in ASSETS]
    log = [[math.log(b/a) for a,b in zip(x,x[1:])] for x in close]
    simple = [[b/a-1 for a,b in zip(x,x[1:])] for x in close]
    basket = [st.fmean(xs) for xs in zip(*simple)]
    series = {}
    length = len(basket)+1

    def add(key, asset, warmup, function):
        series[key+"/"+asset] = [None]*warmup + [function(i) for i in range(warmup,length)]

    add("market.advance","BASKET",3,lambda i:sum(x[i]>x[i-3] for x in close)/3)
    add("market.correlation_cluster","BASKET",21,lambda i:st.fmean(
        st.correlation(x[i-21:i],y[i-21:i]) for x,y in combinations(log,2)))
    for j, asset in enumerate(ASSETS):
        x, r, linear = close[j], log[j], simple[j]
        if j:
            add("relation.strength",asset,15,lambda i:
                math.log(x[i]/x[i-15])-math.log(close[0][i]/close[0][i-15]))
        add("momentum.risk_adjusted",asset,21,lambda i:
            math.log(x[i]/x[i-21])/(st.stdev(r[i-21:i])*math.sqrt(21)))
        add("trend.breakout_distance",asset,55,lambda i:math.log(x[i]/max(x[i-55:i])))
        add("trend.efficiency",asset,21,lambda i:abs(sum(r[i-21:i]))/sum(map(abs,r[i-21:i])))
        add("risk.vol_term",asset,63,lambda i:st.stdev(r[i-21:i])/st.stdev(r[i-63:i])-1)
        add("risk.vol_change",asset,26,lambda i:st.stdev(r[i-21:i])/st.stdev(r[i-26:i-5])-1)
        add("trend.ma_distance",asset,24,lambda i:x[i]/st.fmean(x[i-24:i+1])-1)
        add("drawdown.shock",asset,64,lambda i:
            (st.fmean(r[i-64:i-1])-r[i-1])/st.stdev(r[i-64:i-1]))
        add("risk.realized_vol",asset,21,lambda i:st.stdev(r[i-21:i])*math.sqrt(365.25))
        add("portfolio.risk_contribution",asset,63,lambda i:
            st.covariance(linear[i-63:i],basket[i-63:i])/3/st.variance(basket[i-63:i]))
    return series


def go_panel(days, prices):
    data = dict(days=days, assets=ASSETS, prices=prices,
                factors=[dict(id=name,version=P["version"],params=p) for name,p,_ in SPECS])
    run = subprocess.run(["go","run",str(HERE/"probe.go")],cwd=ROOT,input=json.dumps(data),
                         text=True,encoding="utf-8",stdout=subprocess.PIPE,check=True)
    return json.loads(run.stdout)


def compare(full, other, size, tolerance):
    check(full.keys()==other.keys(),"Series identifiers")
    worst = 0
    for key, col in other.items():
        check(len(col)==size, key+" length")
        for i,(a,b) in enumerate(zip(full[key],col)):
            if a is None or b is None:
                check(a is b, f"{key} at {i}: null mismatch")
                continue
            check(math.isfinite(a) and math.isfinite(b) and abs(a-b)<=tolerance,
                  f"{key} at {i}: {a} vs {b}")
            worst=max(worst,abs(a-b))
    return worst


def ranks(values):
    groups = {}
    for i,x in enumerate(sorted(values)):
        groups.setdefault(x,[]).append(i)
    return [st.fmean(groups[x]) for x in values]


def support(days, values, threshold):
    events = {"below":Counter(),"above":Counter()}
    counts = Counter()
    last = {"below":-P["gap_days"],"above":-P["gap_days"]}
    prev = None
    for i,(day,value) in enumerate(zip(days,values,strict=True)):
        side = "below" if value<threshold else "above" if value>threshold else "equal"
        counts[side]+=1
        if i and side in events and prev!=side and i-last[side]>=P["gap_days"]:
            events[side][day[:4]]+=1
            last[side]=i
        prev=side
    return dict(days=dict(counts),events={k:sum(v.values()) for k,v in events.items()},years=events)


def summarize(days, series):
    design = slice(days.index(P["design"][0]),days.index(P["design"][1])+1)
    review = slice(days.index(P["review"][0]),days.index(P["review"][1])+1)
    periods = {"design":design,"review":review}
    rows={}
    for key,values in sorted(series.items()):
        name,asset=key.split("/")
        params, levels=next((p,t) for factor,p,t in SPECS if factor==name)
        check(all(x is not None for x in values[design.start:]),key+" gap")
        cuts=st.quantiles(values[design],n=10,method="inclusive")
        probes=[cuts[int(level[1:])//10-1] if isinstance(level,str) else level for level in levels]
        rows[key]=dict(asset=asset,params=params,levels=probes,
                       first_valid=next(d for d,x in zip(days,values) if x is not None))
        for label,period in periods.items():
            rows[key][label]=dict(n=len(days[period]),median=st.median(values[period]),
                                  probes=[support(days[period],values[period],v) for v in probes])
    pairs=[]
    for group in P["families"]:
        keys=[name+"/"+("BASKET" if name.startswith("market.") else P["representative"])
              for name,_,_ in group["specs"]]
        pair=dict(group=group["name"],keys=keys)
        for label,period in periods.items():
            x,y=[series[k][period] for k in keys]
            pair[label]=st.correlation(ranks(x),ranks(y))
        pairs.append(pair)
    return rows,pairs


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--reference-only",action="store_true")
    parser.add_argument("--output",type=Path,default=ROOT/"data/local/cross-library-factors/v1")
    args=parser.parse_args()
    days,prices,verified=load()
    audit=dict(id=P["id"],protocol_sha256=digest(HERE/"protocol.json"),inputs=verified)
    ref=reference(prices)
    if args.reference_only:
        series=ref
        audit["engine"]="Python reference"
    else:
        series=go_panel(days,prices)
        audit["engine"]="FactorHub"
        audit["engine_sources"]={p.name:digest(p) for p in sorted((ROOT/"internal/quant/factorhub").glob("*.go"))
                                 if not p.name.endswith("_test.go")}
        audit["reference_max_error"]=compare(series,ref,len(days),1e-10)
        audit["prefix_max_error"]={}
        for day in P["prefix_cut"]:
            n=days.index(day)+1
            prefix=go_panel(days[:n],{s:x[:n] for s,x in prices.items()})
            audit["prefix_max_error"][day]=compare(series,prefix,n,0)
    rc=[series["portfolio.risk_contribution/"+s] for s in ASSETS]
    audit["contribution_sum_error"]=max(abs(sum(v)-1) for v in zip(*rc) if None not in v)
    check(audit["contribution_sum_error"]<1e-10,"Variance attribution")
    audit["series"],audit["pairs"]=summarize(days,series)
    audit["sessions"]=len(days)
    args.output.mkdir(parents=True,exist_ok=True)
    with (args.output/"daily.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.writer(f)
        writer.writerow(["day_utc20",*sorted(series)])
        writer.writerows(zip(days,*(series[k] for k in sorted(series)),strict=True))
    (args.output/"audit.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(len(series),len(days),audit.get("reference_max_error"),audit.get("prefix_max_error"))
    for pair in audit["pairs"]:
        print(pair["group"], round(pair["design"],3),round(pair["review"],3),
              [audit["series"][k]["review"]["probes"][1]["events"] for k in pair["keys"]])


if __name__=="__main__":
    main()
