"""EA-FLASH-INNOVATION 1.1. Independent reconstruction from dated CPI forecasts and market bars."""
import csv
import gzip
import hashlib
import json
import math
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from itertools import product
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import exchange_calendars as xc
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
UTC = timezone.utc
LUX = ZoneInfo("Europe/Luxembourg")
LIMIT = datetime(2026,12,16,tzinfo=ZoneInfo("Asia/Shanghai")).astimezone(UTC)
HASHES = {
    "r1724/history.csv.gz":"9cd5a93789584de39aff664f58489b6945c3255e3307c493c8ef371dba452c27",
    "r1790/forecasts.csv.gz":"be5a30e40589d795467db70bc574f2785103ccc20741a12f94cff60da7ca11d5",
    "r1637/earlier.csv":"1d9098956213127a5fb09e1d12113a120f79631341c3a316caff57e81b888433",
    "r1631/published.csv":"67ad4733c4aa40cdf93977bd900949a9cb87d33e465aa0701d31e27297d568af",
    "r423/assets.csv":"b49bdeefdaa0bda90faa18348eda25ac05fc886abad26e1216fbb3bd90d2651d",
}


def rows(name):
    raw=(ROOT/name).read_bytes()
    if not name.endswith(".gz"):
        raw=raw.replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest()!=HASHES[name]:
        raise ValueError(name)
    data=gzip.decompress(raw) if name.endswith(".gz") else raw
    return csv.DictReader(data.decode("utf-8-sig").splitlines())


def month(ym):
    y,m=map(int,ym.split("-"))
    return 12*y+m-1


def announcements():
    forecasts={"late":{}, "early":{}}
    for r in rows("r1724/history.csv.gz"):
        if r["cut"]=="25" and r["wait"]=="0":
            assert r["target"] not in forecasts["late"]
            forecasts["late"][r["target"]] = date.fromisoformat(r["origin"]),float(r["latest"])+float(r["Sx"])
    for r in rows("r1790/forecasts.csv.gz"):
        if r["h"]=="0" and r["energy"]=="0" and r["delay"]=="0":
            assert r["month"] not in forecasts["early"]
            forecasts["early"][r["month"]] = date.fromisoformat(r["origin"]),float(r["main"])+float(r["Sx"])
    prices={"FLS":{}, "FIN":{}}
    for early,name in ((True,"r1637/earlier.csv"),(False,"r1631/published.csv")):
        for r in rows(name):
            if (r["period"]<="2017-07")!=early:
                continue
            prices[r["release"]][month(r["period"])]=date.fromisoformat(r["day"]),float(r["value"])
    common = forecasts["late"].keys() & forecasts["early"].keys()
    results = defaultdict(list)
    for target in sorted(common-{"2026-01","2026-02","2026-03"}):
        m=month(target)
        day,actual=prices["FLS"][m]
        prior_day,baseline=prices["FIN"][m-1]
        assert prior_day < day
        ready=datetime.combine(day+timedelta(days=1),time.min,LUX).astimezone(UTC)
        for name,history in forecasts.items():
            estimate,pred=history[target]
            assert estimate < day
            expected,error,raw=pred-baseline,actual-pred,actual-baseline
            assert abs(expected+error-raw)<1e-12
            results[name].append(dict(month=target,day=day,ready=ready,B=baseline,days=(day-estimate).days,
                                      expected=expected,error=error,raw=raw))
    return results


def price_panel():
    home=Path(sys.executable).resolve().parents[2]
    metadata=json.loads((ROOT/"snapshot.json").read_bytes())
    plain=(home/"normalized/manifest.json").read_bytes()
    assert hashlib.sha256(plain).hexdigest()==metadata["manifest_sha256"]
    files=[str(home/f) for f in json.loads(plain)["files"]["bars"]]
    with duckdb.connect(":memory:") as db:
        raw=db.execute("""
            SELECT symbol, session, open, high, low, close, volume, quality, close_time
            FROM read_parquet(?) WHERE source='alpaca' AND market='us_equity' AND adjustment='split'
              AND interval='1d' AND symbol IN ('SOXX','SPY')
        """,[files]).fetchall()
    history=defaultdict(set)
    for symbol,session,*fields in raw:
        history[symbol,date.fromisoformat(session)].add(tuple(fields))
    calendar=xc.get_calendar("XNYS").schedule.loc["2016-10-01":"2026-10-21"]
    closes=[dt.to_pydatetime().astimezone(UTC) for dt in calendar["close"]]
    dates=[dt.date() for dt in closes]
    registry={r["symbol"]:r["digest"] for r in rows("r423/assets.csv")}
    levels={}
    for symbol in ("SOXX","SPY"):
        prices=np.full(len(dates), np.nan)
        conflicts=[]
        for j,d in enumerate(dates):
            records=history[symbol,d]
            if len(records)>1:
                conflicts.append(d)
            if len(records)!=1:
                continue
            op,hi,lo,finish,volume,quality,ts=next(iter(records))
            assert datetime.fromtimestamp(ts/1000,UTC)==closes[j]
            if quality=="PASS" and np.isfinite([op,hi,lo,finish,volume]).all() and 0<lo<=min(op,finish)<=max(op,finish)<=hi and volume>=0:
                prices[j]=finish
        series=pd.Series(prices,index=pd.DatetimeIndex(dates),name="close")
        assert hashlib.sha256(series.to_csv(lineterminator="\n").encode()).hexdigest()==registry[symbol]
        levels[symbol]=100*np.log(prices)
        print(symbol,"valid quotes",np.isfinite(prices).sum(),"conflicts",list(map(str,conflicts)))
    return dates,closes,{"SOXX":levels["SOXX"],"SOXX_SPY":levels["SOXX"]-levels["SPY"]}


def windows(events,dates,closes,p,delay):
    for obs in events:
        day,ready=obs["day"],obs["ready"]
        j=bisect_left(dates,day)-1
        i=bisect_right(closes,ready)
        origin=i+delay
        end=origin+63
        if j<63 or end>=len(dates):
            continue
        if not np.isfinite(p[j-63:i+1]).all() or not np.isfinite(p[origin:end+1]).all():
            continue
        assert dates[j]<day<=dates[j+1] and closes[i-1]<=ready<closes[i]
        mature=closes[end]+timedelta(hours=72)
        if mature>=LIMIT:
            continue
        def control(length):
            interval=p[j-length:j+1]
            risk=.5*math.log(float(np.mean(np.diff(interval)**2)))
            return [interval[-1]-interval[0],risk]
        x=[*control(21),obs["expected"],*control(5),*control(63),p[i]-p[j],obs["B"],
           obs["days"],obs["error"],obs["raw"]]
        yield dict(**obs,origin=dates[origin],end=dates[end],truth=p[end]-p[origin],
                   mature=mature,cutoff=closes[i],x=x)


def score(cases,asset,version,delay):
    y=np.array([r["truth"] for r in cases])
    x=np.array([r["x"] for r in cases])
    maturity=np.array([r["mature"] for r in cases])
    assert x.shape[1]==12 and np.isfinite(x).all() and np.isfinite(y).all()
    designs=dict(S=[0,1,2],C=list(range(10)),Sx=[0,1,2,10],Cx=list(range(11)),
                 price=[0,1],raw_change=[0,1,11],equivalent=[*range(10),11])
    for i,r in enumerate(cases):
        use=maturity<r["cutoff"]
        n=int(use.sum())
        if n<24:
            continue
        assert max(maturity[use])<r["cutoff"]<maturity[i]
        out=dict(asset=asset,version=version,delay=delay)
        out.update((k,r[k]) for k in ("month","day","origin","end"))
        out.update(n_train=n,expected=r["expected"],error=r["error"],raw=r["raw"],
                   truth=r["truth"],U=float(y[use].mean()),hold=0.)
        for key,idx in designs.items():
            train=x[use][:,idx]
            mu,sd=train.mean(axis=0),train.std(axis=0)
            sd[sd<1e-12]=1.
            matrix=np.vstack([(train-mu)/sd,2*np.eye(len(idx))])
            labels=np.r_[y[use]-out["U"],np.zeros(len(idx))]
            beta=np.linalg.lstsq(matrix,labels,rcond=None)[0]
            out[key]=float(out["U"]+(x[i,idx]-mu)/sd@beta)
        yield out


def report(data):
    disjoint=[]
    for r in data:
        if not disjoint or r["origin"]>=disjoint[-1]["end"]:
            disjoint.append(r)
    print(data[0]["asset"],data[0]["version"],data[0]["delay"],len(data),data[0]["month"],data[-1]["month"],
          "years",len({r["day"].year for r in data}),"disjoint",len(disjoint))
    losses={k:np.abs([r["truth"]-r[k] for r in data]) for k in
            ("S","C","Sx","Cx","U","hold","price","raw_change","equivalent")}
    for model,refs in (("Sx",("S","hold","U")),("Cx",("C","hold","U","price","raw_change","equivalent")),
                       ("raw_change",("price","hold","U"))):
        a=losses[model]
        print(model,[(key,round(float(1-(a@a)/(losses[key]@losses[key])),6),
                      round(float(1-a.mean()/losses[key].mean()),6)) for key in refs])


if __name__=="__main__":
    events=announcements()
    dates,closes,prices=price_panel()
    output=[]
    for asset,version,delay in product(("SOXX","SOXX_SPY"),("late","early"),(0,1)):
        cases=list(windows(events[version],dates,closes,prices[asset],delay))
        rows=list(score(cases,asset,version,delay))
        report(rows)
        output.extend(rows)
    folder=ROOT/"r1802"
    folder.mkdir(exist_ok=True)
    with (folder/"independent.csv").open("w",encoding="utf8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(output[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    print("Total",len(output))
