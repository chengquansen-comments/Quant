from signals21 import cboe,lock,np,pd,write,Path,prices
from opening29 import touch,bars
from math import erfc
def sample():
    f=cboe()
    lock(f,"r21/input.json")
    z=pd.read_csv(".local/r102.csv",index_col=0,parse_dates=[0,"end"])
    a=bars()
    t=touch(a,.05)
    pos=a.index.get_indexer(z.index)-1
    z["anchor"]=a.index[pos]
    assert z.end.eq(a.index[pos+5]).all()
    assert (z.y.to_numpy()==t["first"].iloc[pos].gt(0).values).all()
    z["phase"]=pos%5
    r=np.log(a.close).diff()
    rv=r.rolling(21).std()*np.sqrt(252)
    z["realized"]=rv.iloc[pos].values
    z["future"]=rv.shift(-21).iloc[pos].values
    z["sector"]=.03*f.VXSMH.iloc[pos].values
    z["tech"]=.03*f.VXN.iloc[pos].values
    z=z.dropna(subset=["realized","sector","tech"])
    assert z[["realized","sector","tech"]].gt(0).all(axis=None)
    return z
def slices(z):
    yield "all",z
    yield from ((str(i),g) for i,g in z.groupby(z.index.year))
    yield from ((str(i),g) for i,g in z.groupby(z.index.to_period("Q")))
    yield from (("phase"+str(i),g) for i,g in z.groupby("phase"))
def audit(z):
    rows=[]
    for key,g in slices(z):
        t=g.dropna(subset=["future"])
        if t.empty:continue
        for m in ["sector","tech","realized"]:
            diff=np.log(t[m]/t.future)
            rows.append(dict(period=key,measure=m,n=len(g),events=g.y.sum(),first=str(g.anchor.min().date()),
                last=str(g.anchor.max().date()),mature=len(t),above=(diff>0).sum(),median_ratio=(t[m]/t.future).median(),
                mean_absolute_log=diff.abs().mean(),mean_square_log=(diff*diff).mean()))
    return pd.DataFrame(rows)
def probs(g):
    x=g.copy()
    dist=np.log((1.15-.05*7/365)/1.00036)
    clocks=[("close",["Down","B"]),("morning",["DG","BG"])]
    reports=[]
    blends=[]
    for clock,models in clocks:
        d=np.maximum(0,dist-(x.g if clock=="morning" else x.g*0))
        inputs=["realized","tech","sector"]
        for name in inputs:x[name+"_p"]=(d/x[name]/np.sqrt(10/252)).map(erfc)
        for period,z in slices(x):
            for name in models+[m+"_p" for m in inputs]:
                a=(z.y-z[name])**2
                reports.append(dict(clock=clock,period=period,model=name,n=len(a),events=z.y.sum(),rate=z.y.mean(),
                    estimated=z[name].mean(),bias=z.y.mean()-z[name].mean(),Brier=a.mean(),
                    case_gap=z.loc[z.y==1,name].mean()-z.loc[z.y==0,name].mean()))
            for m in models:
                base=(z.y-z[m])**2
                for j in inputs:
                    p=(z[m]+z[j+"_p"])*.5
                    e=(p-z.y)**2
                    row=dict(period=period,clock=clock,base=m,add=j,n=len(e),bias=z.y.mean()-p.mean(),
                        Brier=e.mean(),gain=1-e.mean()/base.mean(),abs_bias_change=abs(z.y.mean()-p.mean())-abs(z.y.mean()-z[m].mean()))
                    if period=="all":
                        v=np.convolve(base-e,np.ones(28),"valid")
                        i=np.argmax(np.maximum.accumulate(v[:-28])+v[28:])+28
                        h=np.argmax(v[:i-27])
                        keep=np.ones(len(e),bool)
                        keep[np.r_[i:i+28,h:h+28]]=False
                        row["drop"]=1-e[keep].sum()/base[keep].sum()
                    blends.append(row)
    return pd.DataFrame(reports),pd.DataFrame(blends)
if __name__=="__main__":
    for n in [386,387,388]:Path(f"r{n}").mkdir(exist_ok=True)
    z=sample()
    a=audit(z)
    b,c=probs(z)
    write(a,"r386/scale.csv")
    write(b,"r387/scores_by_clock.csv")
    write(c,"r388/combos.csv")
    print(a.head(3).round(5).to_string(index=False))
    print(b[b.period.eq("all")].round(5).to_string(index=False))
    print(c[c.period.eq("all")&c["add"].eq("sector")].round(5).to_string(index=False))
