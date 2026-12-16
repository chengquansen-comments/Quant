"""EURO-HICP-RELEASE 1.2. Historically dated reclassification of already under way inflation changes."""
from hicp1630 import pd,np,out,put
ids=["period","flash_day","full_day"]
values=["flash","full","prior","phase","real","quick","pure","pure_side","warning","days"]
def run():
    a=pd.read_csv("r1633/turns.csv").query("axis=='release_TOTAL'").copy()
    a["warning"]=a.prior*a.slow.shift()<0
    z=pd.read_csv("r1632/paired.csv").query("axis=='release_TOTAL'")
    x=a[a.evaluated].merge(z[["period","FLS_day","FIN_day","FLS","FIN","days"]],on="period",validate="one_to_one")
    x=x.drop(columns=["flash"]).rename(columns=dict(FLS_day="flash_day",FIN_day="full_day",FLS="flash",FIN="full",fin="phase",pure_phase="pure_side"))
    for k in ["real","quick","pure","warning","days"]:x[k]=x[k].astype(int)
    out(x[ids+values],"r1636/main.csv")
    rows=[]
    for label,g in [("all",x),("old",x[x.period<"2026-01"])]:
        for k in ["quick","pure","warning"]:
            flag=g[k]==1;event=g.real==1
            hit=event&flag
            if k=="pure":hit &= g.pure_side==g.phase
            low=(pd.PeriodIndex(g.period,freq="M")-1).start_time
            early=(pd.to_datetime(g.flash_day)<low)&hit
            rows.append(dict(sample=label,method=k,n=len(g),events=event.sum(),calls=flag.sum(),same=hit.sum(),wrong=(flag&~event).sum(),
              up=(hit&(g.phase>0)).sum(),down=(hit&(g.phase<0)).sum(),early=early.sum() if k!="warning" else None,
              median=g.loc[hit,"days"].median() if k!="warning" else None,first=g.loc[hit,"days"].min() if k!="warning" else None,
              last=g.loc[hit,"days"].max() if k!="warning" else None))
    d=pd.DataFrame(rows)
    out(d,"r1636/accuracy.csv")
    print(d.to_string(index=False))
def match():
    def data(k):return pd.read_csv("r1636/"+k+".csv").set_index(ids).sort_index()
    a=data("main");b=data("independent")
    assert a.index.equals(b.index) and a.index.is_unique
    assert a.columns.tolist()==b.columns.tolist()==values
    gaps=(a[values]-b[values]).abs().max()
    assert gaps.max()<1e-9,gaps
    put("r1636/pairs.json",dict(n=len(a),maxdiff=gaps.to_dict(),status="BLOCKED",kind="publication_timing"))
if __name__=="__main__":run();match()
