"""EURO-HICP-RELEASE 1.4. Incremental value conditional on a prior warning only."""
from early1641 import pd,Path,np,out,put
from turn422 import ridge
from math import comb
ids=["period","flash_day","full_day"]
fields=["flash","full","prior","phase","real","quick","pure","pure_side","warning","days","minus","plus"]
def run():
    a=pd.read_csv("r1639/all.csv").rename(columns={"FLS_day":"flash_day","FIN_day":"full_day","fin":"phase","pure_phase":"pure_side"})
    a["flash"]=a.FLS;a["full"]=a.FIN
    for k,move in [("minus",-.1),("plus",.1)]:
        a[k]=a.warning&((a.distance+move).round(1)*a.prior<0)
    for k in fields[4:]:a[k]=a[k].astype(int)
    out(a[ids+fields],"r1642/main.csv")
    a["amplitude"]=a.final_distance.shift().abs()
    a["sign"]=np.sign(a.final_distance.shift())
    a["age"]=a.groupby(a.prior.ne(a.prior.shift()).cumsum()).cumcount()+1
    u=a[a.warning.eq(1)].copy()
    assert u.amplitude.notna().all()
    u["always"]=1
    for k in ["empirical","stratum","C"]:u[k]=np.nan
    x=u[["amplitude","reference","age","sign"]].to_numpy(float)
    y=u.real.to_numpy()
    for j,(idx,r) in enumerate(u.iterrows()):
        prev=u[u.full_day<r.flash_day]
        assert len(prev)==j
        same=prev[prev.prior==r.prior]
        u.loc[idx,"empirical"]=(prev.real.sum()+1)/(len(prev)+2)
        u.loc[idx,"stratum"]=(same.real.sum()+1)/(len(same)+2)
        if j>=12:u.loc[idx,"C"]=np.clip(ridge(x[:j],y[:j],x[j]),0.,1.)
    out(u[ids+["real","quick","minus","plus","prior","amplitude","reference","age","sign","always","empirical","stratum","C"]],"r1642/alerts.csv")
    reports=[]
    for name,g in [("all",u),("pre2026",u[u.period<"2026-01"]),("trained",u[u.C.notna()])]:
        for k in ["always","empirical","stratum","C","minus","plus"]:
            if g[k].isna().any():continue
            b=(g[k]-g.real)**2
            q=(g.quick-g.real)**2
            diff=b-q
            yr=g.period.str[:4]
            reports.append(dict(sample=name,ref=k,n=len(g),positive=g.real.sum(),negative=len(g)-g.real.sum(),
                base=b.mean(),quick=q.mean(),trim=diff.drop(diff.nlargest(2).index).mean(),
                worst_year=min(diff[yr!=t].mean() for t in yr.unique()),hits=((g.real==1)&(g[k]==1)).sum() if k in ["always","minus","plus"] else None))
    d=pd.DataFrame(reports)
    out(d,"r1642/controls.csv")
    delta=(u.always-u.real).abs()-(u.quick-u.real).abs()
    n=int(delta.ne(0).sum());wins=int(delta.gt(0).sum())
    p=sum(comb(n,i) for i in range(wins,n+1))/2**n
    lead=(u.quick-u.real).pow(2).mean()
    result=dict(n=len(u),months=len(a),events=int(a.real.sum()),negatives=int(len(u)-u.real.sum()),different=n,wins=wins,
             nominal=p,adjusted=min(1.,20*p),skill=float(1-lead/(u.always-u.real).pow(2).mean()),status="BLOCKED")
    assert result["negatives"]<8 and result["adjusted"]>.05
    put("r1642/results.json",result)
    print(d.round(4).to_string(index=False));print(result)
def match():
    def get(n):return pd.read_csv("r1642/"+n+".csv").set_index(ids).sort_index()
    a=get("main");b=get("independent")
    assert a.index.is_unique and a.index.equals(b.index) and a.columns.tolist()==b.columns.tolist()==fields
    assert a.notna().all().all() and b.notna().all().all()
    gap=(a-b).abs().max()
    assert gap.max()<1.e-9,gap
    put("r1642/pairs.json",dict(n=len(a),maxdiff=gap.to_dict()))
if __name__=="__main__":run();match()
