from diffusion151 import feature,pd,np,Path,write
def summarize(z,x,ok,name):
    majors=["BTCUSDT","ETHUSDT"]
    a=x.where(ok)
    other=a.drop(columns=majors)
    common=other.notna()&other.shift(28).notna()
    new=other.where(common).sum(axis=1,min_count=1)
    old=other.shift(28).where(common).sum(axis=1,min_count=1)
    total=other.sum(axis=1,min_count=1)
    lead=a[majors].sum(axis=1,min_count=2)
    raw=z[name].shift(freq="-1D").dropna()
    keep=np.log(new/lead)-np.log(old/lead.shift(28))
    entry=np.log(total/new)
    exit_=np.log(old/total.shift(28))
    r=pd.DataFrame(dict(raw=raw,keep=keep,entry=entry,exit_=exit_,n=common.sum(axis=1))).loc[raw.index]
    assert r.notna().all().all()
    assert np.allclose(r.keep+r.entry+r.exit_,r.raw,atol=1e-11,rtol=0)
    assert (r.entry>=-1e-12).all() and (r.exit_<=1e-12).all()
    parts=[]
    concentration=[]
    for y,g in r.groupby(r.index.year):
        denom=g[["keep","entry","exit_"]].abs().sum().sum()
        parts.append(dict(field=name,year=y,n=len(g),min_common=int(g.n.min()),sign_flips=int((g.raw*g.keep<0).sum()),
            common_share=g.keep.abs().sum()/denom,entry_share=g.entry.abs().sum()/denom,exit_share=g.exit_.abs().sum()/denom,
            max_err=(g.keep+g.entry+g.exit_-g.raw).abs().max()))
        weights=other.loc[g.index].div(total.loc[g.index],axis=0)
        hhi=weights.pow(2).sum(axis=1)
        mx=weights.max(axis=1)
        t=mx.idxmax()
        concentration.append(dict(field=name,year=y,n=len(g),median_members=weights.count(axis=1).median(),
            median_effective=(1/hhi).median(),median_hhi=hhi.median(),median_share=mx.median(),extreme_share=mx[t],
            min_effective=(1/hhi).min(),largest_day=str(t.date()),top=weights.loc[t].idxmax()))
    return parts,concentration
if __name__=="__main__":
    for folder in ["r152","r153"]:
        Path(folder).mkdir(exist_ok=True)
    z,n,q,good=feature(include_source=True)
    p,c=[],[]
    for field,x in [("count",n),("value",q)]:
        a,b=summarize(z,x,good,field)
        p+=a
        c+=b
    write(pd.DataFrame(p),"r152/parts.csv")
    write(pd.DataFrame(c),"r153/concentration.csv")
    print(pd.DataFrame(p).groupby("field")[["n","sign_flips"]].sum())
    print(pd.DataFrame(c).query("year==2025").to_string(index=False))
