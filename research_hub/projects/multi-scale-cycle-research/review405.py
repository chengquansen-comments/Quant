"""R405 observational path cross-check, no forecasting. Run with data_center/.venv/Scripts/python.exe -B review405.py.
DuckDB, frozen daily files, local data-center parquet archives and three locked vintages.
"""
import csv
from datetime import date, datetime, timedelta
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo

import duckdb
import numpy as np

LOCK = "86c127e87f430db9a9656dffa9ddcc1918053cd9"
ROOT = Path("H:/Quant/data/local")
DATA = ROOT/"data_center"
MID = ROOT/"soxs_template/smh_perp_inputs/cohort_bn_refresh_20261114T091722_841998Z/recent_bounded/20261114T091724_088175Z"
RECENT = ROOT/"soxs_template/reports/v7_20261214_close_inputs/recent_bounded/20261215T010622_586103Z"
NY = ZoneInfo("America/New_York")
END06 = "2026-10-21"
FIELDS = ("actual","closing","proxy_close","proxy_low","replica","one_day")
LOSSES = ("real_loss","replica_loss","one_day_loss")


def frozen(name):
    raw = subprocess.check_output(["git","show",LOCK+":./"+name])
    assert raw.replace(b"\r\n",b"\n") == Path(name).read_bytes().replace(b"\r\n",b"\n")
    return raw


def checked(path, ref):
    raw = path.read_bytes()
    assert sha256(raw).hexdigest()==ref
    return raw


def original():
    spec = json.loads(frozen("snapshot.json"))
    files = json.loads(checked(DATA/"normalized/manifest.json",spec["manifest_sha256"]))["files"]["bars"]
    db = duckdb.connect(config={"threads":3})
    data = db.execute("""select symbol,session,open,high,low,close from read_parquet(?)
        where source='alpaca' and market='us_equity' and adjustment='split' and quality='PASS'
        and interval='1d' and symbol in ('SOXS','SOXX') order by symbol,session,available_at""",
        [[str(DATA/p) for p in files]]).fetchall()
    db.close()
    tables = {"SOXS":{},"SOXX":{}}
    for sym,d,o,h,l,c in data:
        d = str(d)
        assert 0<l<=min(o,c)<=max(o,c)<=h
        if d in tables[sym]:
            assert tables[sym][d] == (o,h,l,c)
        tables[sym][d] = (o,h,l,c)
    assert list(tables["SOXS"])==list(tables["SOXX"]) and len(tables["SOXS"])==2519
    assert max(tables["SOXS"])==END06
    for name,sym in (("soxs","SOXS"),("range","SOXX")):
        raw = checked(Path(".local",name+".csv"), frozen(name+".sha256").decode().strip())
        rows = [r for r in csv.DictReader(raw.decode().splitlines()) if r.get("symbol",sym)==sym]
        assert [r["day"] for r in rows]==list(tables[sym])
        for r in rows:
            _,h,l,c = tables[sym][r["day"]]
            assert float(r["close"])==c and float(r["high"])==h
            if sym=="SOXX":
                assert float(r["low"])==l
    return tables


def archives():
    recent = json.loads(frozen("r393/inputs.json"))
    middle = json.loads(frozen("r136/checks.json"))
    results = {}
    for root,expected in [(MID,{"split":middle["source"]}),(RECENT,recent)]:
        buf = (root/"manifest.json").read_bytes()
        if root==RECENT:
            assert sha256(buf).hexdigest()==recent["manifest"]
        for r in json.loads(buf)["responses"]:
            if r["name"] not in expected:
                continue
            assert r["status"]==200 and r["sha256"]==expected[r["name"]]
            body = json.loads(checked(root/r["path"],r["sha256"]))
            assert body["next_page_token"] is None
            if r["name"]=="actions":
                actions = body["corporate_actions"]
                assert all(x["symbol"]!="SOXS" for group in actions.values() for x in group)
                split, = [a for a in actions["forward_splits"] if a["symbol"]=="SOXX"]
                assert split["ex_date"]=="2026-11-05" and split["new_rate"]/split["old_rate"]==3
                results["action"] = dict(ex_date=split["ex_date"],factor=3)
                continue
            key = "middle" if root==MID else r["name"]
            results[key] = {}
            for sym in ("SOXS","SOXX"):
                table = {}
                for bar in body["bars"][sym]:
                    d = str(datetime.fromisoformat(bar["t"]).astimezone(NY).date())
                    o,h,l,c = (bar[k] for k in "ohlc")
                    assert d not in table and 0<l<=min(o,c)<=max(o,c)<=h
                    table[d] = (o,h,l,c)
                days = [date(2026,10,1)+timedelta(days=i) for i in range(75)]
                expected_days = [str(d) for d in days if d.weekday()<5 and str(d)!="2026-11-26"]
                if root==MID:
                    expected_days = [s for s in expected_days if s<=middle["last"]]
                assert list(table)==expected_days
                results[key][sym] = table
    return results


def differences(reference, version, multiplier=1):
    ix = sorted(reference.keys() & version.keys())
    a = np.array([reference[d] for d in ix])
    b = np.array([version[d] for d in ix])*multiplier
    gap = abs(a-b)
    return dict(n=len(ix),first=ix[0],last=ix[-1],fields="open high low close",
                unequal_4dp=np.sum(np.round(a,4)!=np.round(b,4),axis=0).tolist(),
                max_abs=gap.max(axis=0).tolist(),max_bps=(1e4*gap/a).max(axis=0).tolist())


def prepare():
    old, snap = original(),archives()
    mid,new,raw = (snap[k] for k in ("middle","split","raw"))
    checks = dict(action=snap["action"])
    for sym in ("SOXS","SOXX"):
        scale = 3 if sym=="SOXX" else 1
        scaled_raw = {d:tuple(v*(scale if d<"2026-11-05" else 1) for v in values)
                      for d,values in new[sym].items()}
        checks[sym] = dict(old_middle=differences(old[sym],mid[sym],scale),
                           old_new=differences(old[sym],new[sym],scale),
                           old_raw=differences(old[sym],raw[sym]),
                           middle_new=differences(mid[sym],new[sym]),
                           reconstructed_raw=differences(raw[sym],scaled_raw))
    assert all(max(v["max_abs"])==0 for v in checks["SOXS"].values())
    assert max(checks["SOXX"]["reconstructed_raw"]["max_bps"])<1
    return old,mid,new,checks


def splice(old,mid,new,prefer_mid=False):
    s,y = old["SOXS"].copy(), old["SOXX"].copy()
    for vintage in ([mid,new] if prefer_mid else [new]):
        for d in vintage["SOXS"]:
            if d not in s:
                s[d] = vintage["SOXS"][d]
                y[d] = tuple(3*p for p in vintage["SOXX"][d])
    assert len(s)==2556 and list(s)==list(y)==sorted(s)
    return s,y


def paths(actual, close_proxy, segment):
    stamps = list(actual)
    dates = list(map(date.fromisoformat,stamps))
    rows = []
    for i,d in enumerate(stamps[:-5]):
        # From the first anchor whose fifth session extends past R06, use the
        # separately designated split series for the full six-day SOXX window.
        proxy = segment if stamps[i+5]>END06 else close_proxy
        row = dict(day=d,**dict.fromkeys(FIELDS,0))
        true0 = synthetic = actual[d][3]
        carry, replica_carry = 0.,0.
        peak = [-math.inf]*3
        for j in range(1,6):
            dt,prev = stamps[i+j],stamps[i+j-1]
            prior = actual[prev][3]
            rate = .05*(dates[i+j]-dates[i+j-1]).days/365
            carry += prior*rate
            replica_carry += synthetic*rate
            _,hi,_,settle = actual[dt]
            previous_index = proxy[prev][3]
            low_factor = 1-3*(proxy[dt][2]/previous_index-1)
            close_factor = 1-3*(proxy[dt][3]/previous_index-1)
            assert low_factor>=close_factor>0
            highs = [hi*1.00036+carry,
                     synthetic*low_factor*1.00036+replica_carry,
                     prior*low_factor*1.00036+carry]
            peak = [max(a,b/true0-1) for a,b in zip(peak,highs)]
            hit = (highs[0]>=1.15*true0, settle*1.00036+carry>=1.15*true0,
                   close_proxy[dt][3]/close_proxy[d][3]<=.95, proxy[dt][2]/proxy[d][3]<=.95,
                   highs[1]>=1.15*true0, highs[2]>=1.15*true0)
            for k,flag in zip(FIELDS,hit):
                if flag and not row[k]:
                    row[k] = j
            synthetic *= close_factor
        row.update(zip(LOSSES,peak))
        rows.append(row)
    return rows


def summary(rows):
    summary = dict(n=len(rows),events=sum(r["actual"]>0 for r in rows))
    for key in FIELDS[1:]:
        summary[key] = dict(hits=sum(r[key]>0 for r in rows),
            missed=sum(r[key]==0<r["actual"] for r in rows),
            false=sum(r["actual"]==0<r[key] for r in rows),
            earlier=sum(0<r[key]<r["actual"] for r in rows),
            later=sum(0<r["actual"]<r[key] for r in rows))
    for key in LOSSES[1:]:
        delta = np.array([r[key]-r["real_loss"] for r in rows])
        summary[key] = dict(positive=int((delta>0).sum()),negative=int((delta<0).sum()),bias=delta.mean(),
            mean_abs=np.abs(delta).mean(),max_abs=abs(delta).max(),worst=rows[abs(delta).argmax()]["day"])
    return summary


def compare(main, alternate):
    return dict(first_day_differences={k:sum(r[k]!=s[k] for r,s in zip(main,alternate,strict=True)) for k in FIELDS},
                max_loss_change={k:max(abs(r[k]-s[k]) for r,s in zip(main,alternate,strict=True)) for k in LOSSES})


def audit():
    for name in ("freeze405.md","design399.md","design402.md","design393.md","design136.md","design06.md"):
        frozen(name)
    old,mid,new,checks = prepare()
    actual,continued = splice(old,mid,new)
    rows = paths(actual,continued,new["SOXX"])
    assert len(rows)==2551
    prior,extra = rows[:2514],rows[2514:]
    reference = json.loads(frozen("r06/labels.json"))[1]
    p = summary(prior)
    assert p["events"]==reference["events"] and p["proxy_close"]["hits"]==reference["soxx_events"]
    assert p["proxy_close"]["missed"]==reference["missed"] and p["proxy_close"]["false"]==reference["false"]
    assert p["closing"]["missed"]==reference["missed_close"]
    middle_a,middle_b = splice(old,mid,new,True)
    versions = dict(continued=compare(rows,paths(actual,continued,continued)),
                    intermediate=compare(rows,paths(middle_a,middle_b,middle_b)))
    with Path(".local/review405.csv").open("w",encoding="utf8",newline="") as fp:
        w = csv.DictWriter(fp,fieldnames=["day",*FIELDS,*LOSSES],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    out = dict(freeze=LOCK,n=len(rows),status="OBSERVATIONAL",archive_checks=checks,versions=versions,
               method="Independent Agent. Daily OHLC from raw vintages. Explicit ACT/365 carry, "
                      "fixed anchor, daily resets and unrestricted signed peak losses.",
               historical=p,extension=summary(extra),combined=summary(rows),
               phases={str(j):summary(rows[j::5]) for j in range(5)})
    Path("r405").mkdir(exist_ok=True)
    Path("r405/independent.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(json.dumps({key:out[key] for key in ("archive_checks","versions","combined","extension")}))


if __name__=="__main__":
    audit()
