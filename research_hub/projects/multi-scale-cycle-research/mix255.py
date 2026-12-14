from corp252 import load,pd,np,Path,write,bars
from survive125 import panel,observations
from morning101 import inputs
def strata():
    paths=bars()
    base={102:inputs(),126:panel(paths,observations(),1)}
    for n,keys,g in load():
        f=base[n][["g","down"]].dropna()
        assert g.index.isin(f.index).all()
        for yr,a in g.groupby(g.index.year):
            hist=f[f.index<pd.Timestamp(yr,1,1)]
            cutoff=hist.down.median()
            x=f.loc[a.index]
            assert np.isfinite(x.values).all()
            b=a.assign(high=x.down.gt(cutoff),up=x.g.gt(0))
            for (high,up),z in b.groupby(["high","up"]):
                t=-10
                sep=[]
                for r in z.itertuples():
                    if r.origin_id>=t:
                        sep.append(r.y)
                        t=r.origin_id+5
                yield dict(ref=n,year=yr,high=high,up=up,history=len(hist),cutoff=cutoff,n=len(z),
                    events=int(z.y.sum()),separated=len(sep),sep_hits=int(sum(sep)),weight=len(z)/len(a)),z
def calculate():
    support=[]
    cells=[]
    for row,z in strata():
        support.append(row)
        for m in (["DG","BG"] if row["ref"]==102 else ["SG","CG","PZ"]):
            d=z.y-z[m]
            cells.append({**row,"model":m,"bias":d.mean(),"brier":(d*d).mean(),"net":z.y.var(ddof=0)-(d*d).mean()})
    b=pd.DataFrame(cells)
    output=[]
    for m,g in b.groupby("model"):
        last=g[g.year==2026].set_index(["high","up"])
        for year,z in g[g.year<2026].groupby("year"):
            prior=z.set_index(["high","up"])
            if len(prior)!=4 or len(last)!=4:continue
            a=prior.bias@prior.weight
            d=last.bias@last.weight
            new=prior.bias@last.weight
            old=last.bias@prior.weight
            mix=((new-a)+(d-old))/2
            within=((d-new)+(old-a))/2
            assert abs(d-a-mix-within)<1e-12
            output.append(dict(model=m,prior=year,base=a,last=d,change=d-a,prior_with_last_weights=new,
                last_with_prior_weights=old,composition=mix,within=within))
    return pd.DataFrame(support),b,pd.DataFrame(output)
if __name__=="__main__":
    Path("r255").mkdir(exist_ok=True)
    a,b,c=calculate()
    write(a,"r255/support.csv")
    write(b,"r255/groups.csv")
    write(c,"r255/weights.csv")
    print(b[(b.year==2026)&(b.model=="DG")].to_string(index=False))
    print(c[c.model.isin(["DG","PZ"])].to_string(index=False))
