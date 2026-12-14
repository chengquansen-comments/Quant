from spot270 import scored,extract,Path,pd,np,write
from validate250 import block
def compare(k,m,sample,z):
    a=(z[m+"weekend"]-z.y).pow(2)
    b=(z[m+"full"]-z.y).pow(2)
    delta=a-b
    out=[]
    for yr,t in [("all",z),*z.groupby(z.index.year)]:
        d=t.index
        row=dict(target=k,model=m,sample=sample,period=yr,n=len(d),gain=1-b[d].sum()/a[d].sum())
        if sample=="original" and yr=="all":
            for length in (28,84):
                raw=block(delta.values,length)["raw"]
                row[f"raw_{length}"]=raw
                row[f"adjusted_{length}"]=min(1.,8*raw)
        out.append(row)
    detail=[]
    for dow,g in z.groupby(z.end.dt.dayofweek):
        d=g.index
        detail.append(dict(target=k,model=m,sample=sample,weekday=dow+1,n=len(d),net=delta[d].sum(),
            share=delta[d].sum()/delta.abs().sum(),within=1-b[d].sum()/a[d].sum(),omitted=1-b.drop(d).sum()/a.drop(d).sum()))
    assert abs(sum(x["net"] for x in detail)-delta.sum())<1e-12
    return out,detail
if __name__=="__main__":
    Path("r273").mkdir(exist_ok=True)
    f=extract()
    rows=[]
    details=[]
    for k in ["z","q"]:
        a=scored(k,"old")
        b=scored(k,"recent")
        delay=pd.read_csv(f".local/r267-{k}-lag.csv",parse_dates=[0,"end"],index_col=0)
        ix=delay.index.intersection(a.index)
        cases={"original":a,"common":a.loc[ix],"lag":delay.loc[ix],"spot":a.assign(y=f.loc[a.end,k].values),
            "recent":b,"recent_spot":b.assign(y=f.loc[b.end,k].values)}
        for name,g in cases.items():
            assert g.y.notna().all()
            for m in ["S","C"]:
                r,d=compare(k,m,name,g)
                rows+=r
                details+=d
    z=pd.DataFrame(rows)
    write(z,"r273/paired.csv")
    write(pd.DataFrame(details),"r273/dow.csv")
    print(z[(z.period=="all")&z.model.eq("C")].to_string(index=False))
