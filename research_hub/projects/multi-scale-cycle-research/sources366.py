from revision363 import data,features,np,pd,Path,write
if __name__=="__main__":
    Path("r366").mkdir(exist_ok=True)
    a=data()
    f=features()
    idx=f.index-pd.Timedelta(days=7)
    def pair(k):
        x=a[k]
        v=x.net.rolling(7).sum().loc[idx].values
        inv=1/x.SplyExNtv.shift(7).loc[idx].values
        assert min(inv)>0 and np.allclose(v*inv,f[k+"_net7"],atol=1e-14,rtol=0)
        return v,inv
    old,prev=pair("old")
    new,last=pair("new")
    f["flow"]=(new-old)*(prev+last)*.5
    f["stock"]=(last-prev)*(new+old)*.5
    f["difference"]=f.new_net7-f.old_net7
    assert np.max(np.abs(f.difference-f.flow-f.stock))<1e-14
    f["flip"]=(old*new<0)
    assert np.array_equal(f.flip,f.new_net7*f.old_net7<0)
    candidates=(a["new"].net-a["old"].net).abs().loc[idx.min()-pd.Timedelta(days=6):idx.max()]
    bad=candidates.nlargest(2).index
    mask=np.zeros(len(idx),dtype=bool)
    for d in bad:mask|=(idx>=d)&(idx<=d+pd.Timedelta(days=6))
    rows=[]
    for name,g in [("all",f),("without_two",f[~mask]),*f.groupby(f.index.year)]:
        rec=dict(period=name,n=len(g),flips=g.flip.sum(),frequency=g.flip.mean())
        for key in ["flow","stock","difference"]:
            v=g[key].abs()
            rec[key+"_mean_bp"]=1e4*v.mean()
            rec[key+"_median_bp"]=1e4*v.median()
        rows.append(rec)
    b=pd.DataFrame(rows)
    write(b,"r366/components.csv")
    write(pd.DataFrame(dict(source_day=bad.date,affected=[int(((idx>=d)&(idx<=d+pd.Timedelta(days=6))).sum()) for d in bad])),"r366/dropped.csv")
    print(b.head(2).round(4).to_string(index=False),bad)
