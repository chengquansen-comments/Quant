from extension137 import daily,pd,np,Path,write

def path(p,y,k):
    assert ((p>0)&(p<1)).all()
    lr=y[:,None]*np.log(k)-np.log1p((k-1)*p[:,None])
    # A mixture of fixed alternatives, not a fresh mixture at every observation.
    return np.exp(lr.cumsum(axis=0)).mean(axis=1)

def calculate():
    d,_=daily()
    a=pd.read_csv(".local/r102.csv",index_col=0,parse_dates=[0])
    b=pd.read_csv(".local/r137.csv",index_col=0,parse_dates=[0]).loc["2026-10-16":]
    z=pd.concat([a,b])
    assert z.index.equals(d.loc["2023":"2026-11-05"].index)
    z["end"]=d.index.to_series().shift(-4)
    assert z.end.notna().all()
    actual=[]
    pseudo=[]
    years=[]
    for j in range(6):
        g=z.iloc[j::5] if j<5 else z
        if j<5:
            assert (g.end.to_numpy()[:-1]<g.index.to_numpy()[1:]).all()
        for yr,u in g.groupby(g.index.year):
            years.append(dict(sample=str(j) if j<5 else "daily",year=yr,n=len(u),events=int(u.y.sum())))
        old=g.index<=a.index.max()
        for model in ["B","BG","Down","DG"]:
            for side in ["up","down"]:
                k=np.array([1.25,1.5,2.])
                s=path(g[model].values,g.y.values,k if side=="up" else 1/k)
                before=s[old][-1]
                r=dict(phase=str(j) if j<5 else "INVALID_OVERLAP",model=model,direction=side,n=len(g),
                    original=before,final=s[-1],ext_ratio=s[-1]/before,peak=s.max(),
                    peak_label=str(g.end.iloc[np.argmax(s)].date()))
                if j<5:
                    actual.append(r)
                else:
                    pseudo.append(r)
    b=pd.DataFrame(actual)
    f=pd.DataFrame(pseudo)
    reference=b.groupby(["model","direction"]).final.median()
    f["median_separated"]=[reference.loc[(t.model,t.direction)] for t in f.itertuples()]
    f["invalid_ratio"]=f.final/f.median_separated
    print(b[b.model.eq("DG")&b.direction.eq("up")].to_string(index=False))
    print("max",b.peak.max(),"up final range",b[b.direction.eq("up")].final.agg(["min","max"]).to_dict())
    print(f[["model","direction","final","median_separated","invalid_ratio"]].to_string(index=False))
    write(b,"r141/phases.csv")
    write(f,"r142/invalid_overlap.csv")
    write(pd.DataFrame(years),"r142/support.csv")
if __name__=="__main__":
    for name in ("r141","r142"):
        Path(name).mkdir(exist_ok=True)
    calculate()
