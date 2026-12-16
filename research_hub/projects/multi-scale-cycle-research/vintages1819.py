"""National Activity Index: keep each historical release's values and labels separate."""
from get1817 import pd,Path,root,hashlib,out
from update import put,read
from reprice1293 import store
from openpyxl import load_workbook
import numpy as np
names={"cfnai_realtime":"total","P&I":"production","EU&H":"work","C&H":"demand","SO&I":"orders","Diffusion":"diffusion"}
prefixes=dict(total="CF",ma3="CF3",production="PI",work="EUH",demand="CH",orders="SOI",diffusion="DIFF")
def months(column):
    return pd.PeriodIndex(pd.to_datetime([str(s) for s in column],format="mixed"),freq="M")
def panel(number):
    f=load_workbook(root/f"panel{number}.xlsx",read_only=True,data_only=True)
    rows=list(f["release_dates"].values)
    d=pd.DataFrame(rows[17:],columns=rows[16]).dropna(subset=["release_date","cfnai_month"]).copy()
    d["file"]=number;d["position"]=np.arange(len(d))
    d["period"]=months(d.cfnai_month).astype(str)
    assert d.period.is_unique
    values=[];sheets=[]
    for k,field in names.items():
        if k not in f.sheetnames:continue
        data=list(f[k].values)
        q=months([r[0] for r in data[1:]])
        assert q.is_unique and q.is_monotonic_increasing
        a=pd.DataFrame(data[1:],index=q)
        for i,raw in enumerate(data[0][1:]):
            if raw is None:continue
            series=pd.to_numeric(a[i+1],errors="coerce").dropna()
            key=("ma3" if i%2 else "total") if field=="total" else field
            period=series.index.max()
            pos=i//2 if field=="total" else i
            column=str(raw).strip()
            expected=prefixes[key]+str(period.month)+str(period.year) if len(series) else ""
            meta=dict(file=number,axis=key,col=i+2,position=pos,heading=column,expected=expected,period=str(period) if len(series) else "",
                      matches=column==expected,n=len(series))
            sheets.append(meta)
            for h in range(7):
                v=series.get(period-h,np.nan)
                if pd.notna(v):values.append(dict(file=number,axis=key,period=str(period),position=pos,lag=h,value=float(v)))
    f.close()
    return d,pd.DataFrame(sheets),pd.DataFrame(values)
def run():
    for n in (1818,1819):Path("r"+str(n)).mkdir(exist_ok=True)
    manifest=Path("r1818/sources.csv")
    m=pd.read_csv(manifest if manifest.exists() else root/"manifest.csv")
    assert m.status.eq("ok").all()
    for r in m.itertuples():assert hashlib.sha256((root/r.file).read_bytes()).hexdigest()==r.sha256
    if not manifest.exists():out(m,manifest)
    panels=[panel(n) for n in (1,2,3)]
    d,h,x=[pd.concat(y,ignore_index=True) for y in zip(*panels)]
    d["construction_conflict"]=d.as_of_date>d.release_date
    out(d,"r1818/dates.csv")
    out(h,"r1819/columns.csv")
    store(x,"r1819/lags.csv.gz")
    print(d.groupby("file").period.agg(["min","max","size"]))
    print(h.groupby(["file","axis"]).agg(n=("period","size"),unique=("period","nunique"),ok=("matches","sum")))
    print(h[~h.matches].head(10).to_string(index=False))
    print(d[d.construction_conflict][["period","release_date","as_of_date"]].to_string(index=False))
if __name__=="__main__":run()
