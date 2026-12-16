"""Verify timestamped receipts and pre-existing frozen forecasts, never fetch or overwrite."""
from chi1804 import read,put,root,Path,pd,times,items,urls,endpoints,hashlib
from turn422 import out
from decimal import Decimal
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
def run():
    p=Path("r1804");p.mkdir(exist_ok=True)
    d={k:dict(ny=t.isoformat(),utc=t.tz_convert("UTC").isoformat(),shanghai=t.tz_convert("Asia/Shanghai").isoformat()) for k,t in times.items()}
    assert read("r1324/preview.json")["expected_release_utc"]==d["credit"]["utc"]
    assert read("r1103/preview.json")["publication"]==times["production"].strftime("%Y-%m-%d")
    files={"chicago.html":urls["chicago"],"nfci-base":"https://data.chicagofed.org/cfed-drm-chicago/NFCI"}
    files.update({k+".pre":v for k,v in endpoints().items()})
    receipts=[]
    for f,url in files.items():
        stamp=(root/(f.split(".")[0]+".utc")).read_text()
        assert pd.Timestamp(stamp)<times["credit"]
        receipts.append(dict(file=f,url=url,utc=stamp,sha256=sha(root/f)))
    tab=pd.read_csv(root/"series.pre",dtype=str).set_index("Friday_of_Week")
    assert tab.index[-1]=="12/04/2026" and tab.index.is_unique
    checks=[]
    labels=dict(total="NFCI",adjusted="ANFCI",credit="Credit",risk="Risk",leverage="Leverage")
    for r in pd.read_csv("r1324/comparators.csv",dtype=str).itertuples():
        idx=labels[r.axis]
        def level(k):return Decimal(tab.loc[pd.Timestamp(k).strftime("%m/%d/%Y"),idx])
        assert level(r.end)==Decimal(r.latest) and level(r.previous)==Decimal(r.start)
        assert level(r.earlier_week)==Decimal(r.reference)
        assert level(r.end)-level(r.earlier_week)==Decimal(r.flat_delta)
        checks.append(dict(axis=r.axis,weeks=r.weeks,current=r.latest,old=r.start,roll_base=r.reference,flat_delta=r.flat_delta))
    out(pd.DataFrame(checks),p/"crosscheck.csv")
    archive=dict(clocks=d,urls=urls,files=receipts,forecast_status="UNSCORED",frozen={})
    for f in ["r1324/comparators.csv","r1324/preview.json","r1103/preview.json","r1397/preview.json","r1725/frozen.csv","r1725/lock.json"]:
        archive["frozen"][f]=hashlib.sha256(Path(f).read_text(encoding="utf-8-sig").encode()).hexdigest()
    if (p/"dates.json").exists():assert read(p/"dates.json")==archive
    else:put(p/"dates.json",archive)
    print(d)
if __name__=="__main__":run()
