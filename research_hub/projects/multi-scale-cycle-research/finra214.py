from pathlib import Path
from urllib.request import Request,urlopen
import json,time,hashlib
import pandas as pd
from signals21 import write
BASE="https://api.finra.org/data/group/otcMarket/name/regShoDaily"
KEY="securitiesInformationProcessorSymbolIdentifier"
def get(k):
    assert k in ("SOXS","SOXL","SOXX","SPY")
    p=Path(".local/finra214-"+k+".json")
    if not p.exists():
        obj={"compareFilters":[{"fieldName":KEY,"fieldValue":k,"compareType":"equal"}],"limit":5000}
        req=Request(BASE,data=json.dumps(obj).encode(),headers={"Content-Type":"application/json","Accept":"application/json"})
        for i in range(3):
            try:
                data=urlopen(req,timeout=22).read()
                raw=json.loads(data)
                assert 0<len(raw)<5000 and all(r[KEY]==k for r in raw)
                p.write_bytes(data)
                break
            except Exception as ex:
                if i==2 or getattr(ex,"code",None) in (403,429):
                    raise
                time.sleep(2)
    raw=pd.DataFrame(json.loads(p.read_bytes()))
    assert raw[KEY].eq(k).all()
    raw["day"]=pd.to_datetime(raw.tradeReportDate)
    a=raw[raw.day.between("2025-12-11","2026-10-21")].copy()
    assert not a.duplicated(["day","reportingFacilityCode"]).any()
    a=a.sort_values(["day","reportingFacilityCode"])
    fields=["day","reportingFacilityCode","marketCode","shortParQuantity","shortExemptParQuantity","totalParQuantity"]
    digest=hashlib.sha256(a[fields].to_csv(index=False,lineterminator="\n").encode()).hexdigest()
    bad=~(a.shortExemptParQuantity.ge(0)&a.shortParQuantity.ge(a.shortExemptParQuantity)&a.totalParQuantity.ge(a.shortParQuantity))
    groups=a.groupby("day")
    z=groups[fields[-3:]].sum()
    z["facilities"]=groups.reportingFacilityCode.agg(lambda s:"-".join(sorted(s)))
    z["valid"]=~bad.groupby(a.day).any()&z.totalParQuantity.gt(0)
    z["ratio"]=z.shortParQuantity/z.totalParQuantity
    rec=dict(asset=k,sha256=digest,rows=len(a),days=len(z),first=z.index[0].date(),last=z.index[-1].date(),
        invalid=bad.sum(),facility_sets=z.facilities.nunique())
    return z,rec
def data():
    series=[]
    meta=[]
    for k in ["SOXS","SOXL","SOXX","SPY"]:
        a,r=get(k)
        print(k,r["days"],r["invalid"],a.facilities.value_counts().to_dict(),flush=True)
        meta.append(r)
        series.append(a[["ratio","valid","facilities"]].add_prefix(k+"_"))
    p=Path("r214/coverage.csv")
    b=pd.DataFrame(meta)
    if p.exists():
        assert b.sha256.tolist()==pd.read_csv(p).sha256.tolist()
    write(b,p)
    return pd.concat(series,axis=1,join="inner")
if __name__=="__main__":
    Path("r214").mkdir(exist_ok=True)
    data()
