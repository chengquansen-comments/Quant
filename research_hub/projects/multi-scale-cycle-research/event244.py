from pairs242 import panel242,prices,pd,np,Path,write
from direct import direct,panel
from screen import fit
from calendar28 import ridge
from volume236 import separate
def updates():
    p,by=panel242()
    a=p[p.known.notna()].sort_values("known").copy()
    a["end"]=pd.to_datetime(a.end)
    before=a.groupby("symbol").shift()
    keep=(a.end-before.end).dt.days.between(75,105)&before.known.lt(a.known)
    a["innovation"]=a.gross-before.gross
    a["inventory"]=a.stock-before.stock
    new=a[keep].dropna(subset=["innovation","inventory"])
    joint=new.groupby("known")[["innovation","inventory"]].median()
    joint["names"]=new.groupby("known").symbol.apply(lambda s:"+".join(sorted(s)))
    for k,g in by.items():
        joint[k]=g.median(axis=1).where(g.count(axis=1)>=4)
    return joint.dropna()
def frames():
    new=updates()
    y,_=direct()
    prices["industry"]=prices["SOXX"]/prices["QQQ"]
    for k in ("inverse","industry"):
        c=prices[k]
        f,_=panel(k,c)
        f["y"]=y if k=="inverse" else np.log(c).diff(21).shift(-21)
        f["end"]=c.index.to_series().shift(-5 if k=="inverse" else -21)
        yield k,f.drop(columns=["x"]).join(new,how="inner").dropna()
if __name__=="__main__":
    Path("r244").mkdir(exist_ok=True)
    rows=[]
    for k,f in frames():
        se=separate(f)
        for era,g in [("all",f),*f.groupby(f.index.year)]:
            for sign,z in g.groupby(np.sign(g.innovation)):
                j=z[z.index.isin(se.index)]
                rows.append(dict(target=k,period=era,side=sign,n=len(z),positive=z.y.gt(0).sum(),
                    separated=len(j),sep_positive=j.y.gt(0).sum(),multi=z.names.str.contains("[+]").sum()))
    t=pd.DataFrame(rows)
    write(t,"r244/support.csv")
    print(t[t.period=="all"].to_string(index=False))
