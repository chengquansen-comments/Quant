import gzip,json,base64,hashlib
from pathlib import Path
from release158 import inputs,run,measure,write,pd,prices
from update import read,put
root=Path("H:/Quant/data/local/data_center/raw")
syms=["ADI","AMD","AVGO","MU","NVDA","ON","TXN"]
def raw():
    rows=[]
    manifest={}
    lock=Path("r238/sources.json")
    old=read(lock) if lock.exists() else None
    for sym in syms:
        folder=root/("honghao2027_sec_"+sym.lower())
        for f in sorted(folder.rglob("*.gz")):
            if old and f.name not in old:continue
            x=json.loads(gzip.decompress(f.read_bytes()))["payload"]
            manifest[f.name]={}
            for k,u in sorted(x.items()):
                if k=="companyfacts":continue
                b=base64.b64decode(u["bytes_base64"])
                assert hashlib.sha256(b).hexdigest()==u["sha256"]
                s=json.loads(b)
                if "filings" in s:s=s["filings"]["recent"]
                t=pd.DataFrame({key:s[key] for key in ["accessionNumber","form","items","filingDate","acceptanceDateTime"]})
                manifest[f.name][k]=dict(symbol=sym,sha=u["sha256"],first=t.filingDate.min(),last=t.filingDate.max(),n=len(t))
                rows.append(t.assign(symbol=sym))
    if old: assert manifest==old
    else:put(lock,manifest)
    t=pd.concat(rows,ignore_index=True)
    t=t[t.filingDate.between("2016-12-20","2026-10-21")].drop_duplicates()
    assert set(t.symbol)==set(syms) and t.accessionNumber.is_unique
    t=t[t.form.eq("8-K") & t["items"].str.split(",").map(lambda x:"2.02" in x)].copy()
    t=t[(t.symbol!="AVGO")|t.filingDate.ge("2018-06-01")]
    assert t.acceptanceDateTime.str.endswith("Z").all()
    t["ny"]=pd.to_datetime(t.acceptanceDateTime,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    return t.sort_values("ny").reset_index(drop=True)
def timed(t):
    ix=prices["SOXS"].index
    cutoff=ix+pd.Timedelta(hours=8,minutes=20)
    p=cutoff.searchsorted(t.ny,side="left")
    t=t[(p>0)&(p<len(ix))].copy()
    p=cutoff.searchsorted(t.ny,side="left")
    t["day"]=ix[p]
    t["open_window"]=ix[p-1]+pd.Timedelta(hours=16)
    t["included"]=t.ny.ge(t.open_window)
    assert (t.ny<=cutoff[p]).all()
    return t[t.day.ge("2017")].copy()
def data():
    t=timed(raw())
    f=inputs().loc["2017":].copy()
    f["event"]=f.index.isin(t.loc[t.included,"day"]).astype(float)
    f["g2"]=f.g**2
    return t,f
if __name__=="__main__":
    Path("r238").mkdir(exist_ok=True)
    t,f=data()
    write(t,"r238/filings.csv")
    g=f[f.end_risk<"2023"].dropna(subset=["risk","down","g","t","v","ew","dd"])
    a=g.groupby([g.index.year.rename("year"),"event"]).risk.agg(["size","sum"])
    write(a.reset_index(),"r238/support.csv")
    print(t.groupby("symbol").included.agg(["size","sum"]),t[t.included].day.nunique(),a)
