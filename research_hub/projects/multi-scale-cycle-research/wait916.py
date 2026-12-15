"""Timing cost: fixed observation revisions versus actual persistence in the next observation."""
from persistence911 import pd,np,out,axes
from turn422 import rolling,metrics,valid
from fx727 import frame
from long436 import assets
def read():
    z=pd.read_csv("r909/releases.csv")
    for col in ["month","origin","mature"]:z[col]=pd.PeriodIndex(z[col],freq="M")
    return z
def assessment(x,k):
    a=x[x.turn1.abs()==1].set_index("origin").copy()
    a["y"]=a.turn13.eq(a.turn1).astype(float).where(a.turn13.notna())
    cols=[f"v1_{i}" for i in range(3)]
    d=a[cols].diff(axis=1).iloc[:,1:].mul(a.turn1,axis=0)
    a["monotone"]=(d>0).all(axis=1).astype(float)
    a[cols]=a[cols].abs()
    a["margin"]=a[cols].min(axis=1)
    z=rolling(a,["margin"],["margin","turn1"]+cols+["risk"],["old_change","monotone"],30,True)
    if z.empty:return None
    assert (z["last"]<z.origin).all() and (z.mature==z.origin+12).all()
    z["side"]=a.turn1.loc[z.origin].values
    r=metrics(z)
    r["all_keep"]=((z.y-1)**2).mean()
    r["yes"]=z.y.sum();r["no"]=len(z)-r["yes"]
    r["up"]=(z.side>0).sum();r["down"]=(z.side<0).sum()
    enough=len(z)>=80 and r["years"]>=15 and min(r["yes"],r["no"])>=20 and min(r["up"],r["down"])>=15
    ok=valid(r) and min(r["S_gain"],r["C_gain"])>=.01 and max(r["Sx"],r["Cx"])<r["all_keep"]
    for k0 in ["S","C"]:
        later=z[z.origin.dt.year>=2000]
        r[k0+"post"]=1-((later.y-later[k0+"x"])**2).sum()/((later.y-later[k0])**2).sum()
        ok &= r[k0+"post"]>0
    row=dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=bool(ok and enough),outcome="BLOCKED"
         if not enough else "EXPLORATORY" if ok else "REJECTED",**r)
    return row,z.assign(k=k)
def changes(z):
    rows=[]
    for k,g in z[z.turn1.abs()==1].dropna(subset=["turn2","next","turn13"]).groupby("axis"):
        for tag,a in [("all",g),("recent",g[g.origin.dt.year>=2015])]:
            retained=a.turn1==a.turn2
            follows=(a["next"]*a.turn1)>0
            final=a.turn1==a.turn13
            for left in (True,False):
                for right in (True,False):
                    hit=(left==retained)&(right==follows)
                    rows.append(dict(k=k,era=tag,first_persists=left,next_persists=right,n=hit.sum(),confirmed=(hit&final).sum()))
    out(pd.DataFrame(rows),"r913/next.csv")
def pricing(z):
    r=assets()
    rows=[]
    for k,g in z.dropna(subset=["turn1"]).groupby("axis"):
        for label,source in [("all",g),("post00",g[g.origin.dt.year>=2000])]:
            a=source.set_index("origin")
            a=a[a.index+5<=pd.Period("2026-11")]
            for name in ["market","Chips","Banks","Oil","Gold"]:
                y=100*r[name].rolling(3).sum()
                w=a.assign(y=y.shift(-3),known=y.shift()).dropna(subset=["y","known"])
                for sign,v in w.groupby("turn1"):
                    dates=[]
                    for t in v.index:
                        if not dates or dates[-1]+3<=t:dates.append(t)
                    rows.append(dict(k=k,asset=name,period=label,sign=sign,n=len(v),separate=len(dates),prior=v.known.mean(),
                         mean=v.y.mean(),median=v.y.median(),up=v.y.gt(0).sum(),
                         ex=v[(v.index.year>2021)|((v.index+3).year<2020)].y.mean()))
    out(pd.DataFrame(rows),"r914/returns.csv")
def states(z):
    f=frame("r860/panel.csv")
    rows=[]
    for k,g in z[z.turn1.abs()==1].dropna(subset=["turn13"]).groupby("axis"):
        a=g.set_index("origin").join(f[["m","c","money","total"]])
        for key in ["m","c","money","total"]:
            for sign,h in a.dropna(subset=[key]).groupby(np.sign(a[key])):
                rows.append(dict(k=k,key=key,side=sign,n=len(h),years=h.index.year.nunique(),
                          retained=(h.turn1==h.turn13).sum(),first=h.index.min(),last=h.index.max()))
    out(pd.DataFrame(rows),"r915/conditions.csv")
def run():
    z=read()
    tests=[assessment(x,k) for k,x in z.groupby("axis")]
    tests=[x for x in tests if x is not None]
    f=pd.DataFrame([r for r,w in tests])
    print(f[["id","n","yes","no","S_gain","C_gain","outcome"]].round(4).to_string(index=False))
    out(f,"r912/scores.csv");out(pd.concat([w for r,w in tests],ignore_index=True),"r912/predictions.csv")
    changes(z);pricing(z);states(z)
    g=z[(z.origin==pd.Period("2026-11"))|z.turn1.ne(0)&z.turn1.notna()].sort_values("origin")
    latest=[]
    for k,a in g.groupby("axis"):
        b=a[a.turn1.abs()==1]
        if b.empty:continue
        v=b.iloc[-1]
        latest.append(dict(k=k,origin=v.origin,observed=v.month,initial=v.turn1,one=v.turn2,three=v.turn4,final=v.turn13,due=v.mature))
    out(pd.DataFrame(latest),"r916/candidates.csv")
if __name__=="__main__":run()
