from dealer260 import inputs,Path,write,prices,pd,np
from direct import direct,panel
from volume236 import separate
def compare():
    z,a=inputs()
    _,term=inputs("current_term")
    _,ordinary=inputs(ordinary=True)
    b=pd.concat([a.award.rename("original"),term.award.rename("current"),ordinary.award.rename("ordinary")],axis=1)
    return z,a,b
def aligned(a,k):
    y,_=direct()
    name="inverse" if k=="SOXS" else k
    f,_=panel(name,prices[name])
    if k=="SOXS":f["y"]=y
    return f.drop(columns="x").join(a,how="inner").dropna()
if __name__=="__main__":
    Path("r261").mkdir(exist_ok=True)
    z,a,b=compare()
    assert (z.prior_last<z.day).all()
    write(z[["day","cusip","auction","source","term","prior_last"]],"r261/clock.csv")
    diffs=[]
    for k in ["current","ordinary"]:
        g=b[["original",k]].dropna()
        diffs.append(dict(case=k,n=len(g),missing=len(b)-len(g),
            changed=(g.original-g[k]).abs().gt(1e-12).sum(),flips=(g.original*g[k]).lt(0).sum(),
            largest=(g.original-g[k]).abs().max()))
    write(pd.DataFrame(diffs),"r261/mapping.csv")
    rows=[]
    for k in ["BTCUSDT","ETHUSDT","SOXS"]:
        f=aligned(a,k)
        for kind,g in [("all",f),("separated",separate(f))]:
            for (yr,sign),d in g.groupby([g.index.year,np.sign(g.award)]):
                rows.append(dict(asset=k,sample=kind,year=yr,sign=sign,n=len(d),events=int(d.y.sum()),auctions=d.auctions.sum(),
                    reports=d.n.sum(),largest=d.award.abs().max()))
    b=pd.DataFrame(rows)
    write(b,"r261/support.csv")
    print(b.groupby(["asset","sample","sign"])[["n","events"]].sum(),diffs)
