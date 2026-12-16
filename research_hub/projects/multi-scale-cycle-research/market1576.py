"""Audit both vintage layouts for prices assumed in professional forecasts."""
from rates1563 import csv,io,re,files,pd,Path,out,read,put,np,zipfile,root,hashlib
def audit():
    for k in files[:2]:assert hashlib.sha256((root/k).read_bytes()).hexdigest()==read("r1522/sources.json")[k]["sha256"]
    a,b=[zipfile.ZipFile(root/k) for k in files[:2]]
    t=pd.read_csv(b.open("6_Assumptions.csv"))
    labels={"ASSU_USDEUR":"USD","ASSU_OILUSD":"OIL"}
    z=t[t.fct_topic.isin(labels)&t.target_period_type.str.startswith("Q_QUARTER")].copy()
    z["symbol"]=z.fct_topic.map(labels)
    z["h"]=z.target_period_type.str[10].astype(int)
    z.rename(columns={"forecaster_id":"id","ref_round":"period","target_period":"target"},inplace=True)
    assert (pd.PeriodIndex(z.period,freq="Q")+z.h.to_numpy()==pd.PeriodIndex(z.target,freq="Q")).all()
    rows=[]
    for k in sorted(z.period.unique()):
        f=csv.reader(io.StringIO(a.read(k+".csv").decode("latin1").split("ASSUMPTIONS")[-1]))
        next(f)
        names=[n.strip() for n in next(f)]
        for row in f:
            if not row or not re.fullmatch(r"\d{4}Q[1-4]",row[0]):continue
            for sym in labels.values():
                val=row[names.index(sym)].strip()
                if val:rows.append([k,row[0],sym,int(row[1]),float(val)])
    keys=["period","target","symbol"]
    x=z[z.id.str.isnumeric()].copy()
    x["id"]=x.id.astype(int)
    u=x.merge(pd.DataFrame(rows,columns=keys+["id","raw"]),on=keys+["id"],how="outer",validate="one_to_one")
    extra=u[u.h.isna()]
    assert (pd.PeriodIndex(extra.period,freq="Q")+4==pd.PeriodIndex(extra.target,freq="Q")).all()
    print(extra.groupby("symbol").size())
    u=u[u.h.notna()].copy()
    blank=u.value.isna()&u.raw.isna()
    assert u.loc[blank,keys].values.tolist()==[["2023Q2","2024Q1","OIL"]]
    u=u[~blank].copy()
    u["gap"]=(u.raw-u.value).abs()
    assert u.gap.notna().all() and u.gap.max()<=.00000501,(u.gap.isna().sum(),u.gap.max())
    m=u.groupby(keys).agg(n=("id","size"),median=("value","median"),mean=("raw","mean"),gap=("gap","max")).reset_index()
    d=z[z.id.eq("AGG")][keys+["h","value"]].merge(m,on=keys,validate="one_to_one")
    assert len(d)==800 and d.value.min()>0
    d["difference"]=(d["mean"]-d.value).abs()
    print(d.groupby("symbol").agg({"difference":"max","gap":"max","n":"sum"}))
    assert d.difference.max()<=.00000501
    out(d,"r1576/market.csv")
if __name__=="__main__":
    Path("r1576").mkdir(exist_ok=True)
    audit()
