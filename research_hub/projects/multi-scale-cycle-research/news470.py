"""US-POLICY-NEWS v1.0. Fixed-weight news, full-sample transforms for diagnostics only."""
from sfget464 import file
from monthly441 import panel as macro,axes
from long436 import features,assets,report
from expect429 import survey,compare
from turn422 import np,pd,Path,json,hashlib,out,rolling,corr
from update import put
def event():
    csv=Path(".local/sf464.csv")
    register=Path("r464/inputs.json")
    register.parent.mkdir(exist_ok=True)
    digests={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [file,csv]}
    if register.exists():assert json.loads(register.read_bytes())==digests
    else:put(register,digests)
    book=pd.ExcelFile(file)
    d=pd.read_excel(book,sheet_name="FOMC (update 2023)").dropna(subset=["Date"])
    o=pd.read_excel(book,sheet_name="FOMC (original)").dropna(subset=["Date"])
    assert d.Date.is_monotonic_increasing and len(d)==361 and not d.duplicated(["Date","Time"]).any()
    a=pd.read_csv(csv,index_col=0,parse_dates=[0]);assert a.index.is_unique
    comparison=[]
    def audit(label,x,y,tol):
        b=pd.concat([x.rename("a"),y.rename("b")],axis=1,join="inner")
        t=b.dropna()
        diff=abs(t.a-t.b)
        comparison.append(dict(test=label,overlap=len(b),n=len(t),missing=len(b)-len(t),tolerance=tol,
             larger=(diff>tol).sum(),max_bp=diff.max(),opposite=(t.a*t.b<0).sum()))
    for k,name in [("MPS","Surprise"),("MPS_ORTH","Orthogonalized Surprise")]:
        assert not d.loc[d.Date.isin(a.index),"Date"].duplicated().any()
        audit(name,d[d.Date.isin(a.index)].set_index("Date")[k]*100,a[name],.0050001)
        audit(k+"_vintage",d.set_index(["Date","Time"])[k]*100,o.set_index(["Date","Time"])[k]*100,1e-8)
    out(pd.DataFrame(comparison),"r464/versions.csv")
    g=d[d.Unscheduled==0].copy()
    keys=["ED1","ED2","ED3","ED4"]
    assert len(g)==293 and g[keys].notna().all().all()
    # Avoid classifying float roundoff as news. Rates have far coarser precision.
    raw=100*g[keys].mean(axis=1)
    g["shock"]=raw.round(10)
    beta=np.polyfit(g.shock,g.MPS*100,1)
    put("r465/scaling.json",dict(slope=float(beta[0]),intercept_bp=float(beta[1]),
          near_zero=int(((raw!=0)&(g.shock==0)).sum()),sign_conflicts_small=int(((g.shock*g.MPS<0)&(g.shock.abs()<1)).sum())))
    g["equity"]=g["SP500 emini"].fillna(g.SP500)
    g["same"]=g.shock*g.equity>0
    g["opposite"]=g.shock*g.equity<0
    g["date"]=g.Date.dt.to_period("M")
    summaries=[]
    for name,t in [("all",g),("1988_1993",g[g.Date.dt.year<1994]),("1994_2022",g[g.Date.dt.year.between(1994,2022)]),
                      ("2023",g[g.Date.dt.year==2023])]:
        for k in ["MPS","MPS_ORTH"]:
            b=t.dropna(subset=[k])
            summaries.append(dict(sample=name,key=k,n=len(t),non_missing=len(b),positive=(t.shock>0).sum(),
                   negative=(t.shock<0).sum(),corr=b.shock.corr(b[k]),opposite=(b.shock*b[k]<0).sum(),
                   stock_same=t.same.sum(),stock_opposite=t.opposite.sum(),no_equity=t.equity.isna().sum()))
    out(pd.DataFrame(summaries),"r465/event.csv")
    return g
def news(g):
    m=g.groupby("date").agg(shock=("shock","sum"),events=("Date","size"),same=("same","sum"),opposite=("opposite","sum"))
    m=m.reindex(pd.period_range("1988-01","2023-12",freq="M"),fill_value=0)
    q=m.groupby(m.index.asfreq("Q")).sum()
    assert (q.events>=1).all()
    return m,q
def diagnostics(f,m):
    x=f.join(m)
    records=[]
    for k in axes:
        controls=list(dict.fromkeys([k,"slope","ip","p"]))
        for h in [3,5,8,14]:
            b=x.assign(y=x[k].shift(-h)).dropna(subset=controls+["shock","y"])
            for label,g in [("whole",b),("event",b[b.events>0]),("same",b[(b.same>0)&(b.opposite==0)]),
                         ("opposite",b[(b.opposite>0)&(b.same==0)]),("without_2020",b[((b.index+h).year<2020)|(b.index.year>2021)])]:
                X=g[["shock"]+controls]
                beta=np.linalg.lstsq((X-X.mean()).values,g.y-g.y.mean(),rcond=None)[0]
                records.append(dict(axis=k,h=h,sample=label,n=len(g),effect_10bp=10*beta[0],
                                partial=corr(g[["shock","y",k]],True)))
    out(pd.DataFrame(records),"r466/response.csv")
def screening(z,k,monthly=False):
    r,ok=compare(z)
    if monthly:
        n_event=int((z.events>0).sum())
        support=len(z)>=120 and n_event>=60 and r["years"]>=10
        for name,g in [("event",z[z.events>0]),("recent",z[z.origin>=pd.Period("2015-02")])]:
            for key in ["S","C"]:
                for power in [1,2]:
                    gain=1-(g[key+"x"]-g.y).abs().pow(power).sum()/(g[key]-g.y).abs().pow(power).sum()
                    r[name+key+str(power)]=gain
                    ok=ok and gain>0
        r["n_event"]=n_event
    else:
        support=len(z)>=80 and r["years"]>=15
    passed=bool(support and ok)
    return dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=passed,
            outcome="EXPLORATORY" if passed else "REJECTED" if support else "BLOCKED",**r)
def months(f,m):
    x=f.join(m)
    rows=[];panels=[]
    for k in axes:
        a=x.assign(y=x[k].shift(-5),mature=x.index+5)
        s=[k,"slope"]
        c=s+[t for t in axes if t!=k]+["u","hours","claims"]
        z=rolling(a,s,c,["shock"],84,False)
        z["events"]=a.events.loc[z.origin].values
        assert (z.mature<=pd.Period("2026-11")).all()
        rows.append(screening(z,k,True))
        panels.append(z.assign(id=k))
    out(pd.DataFrame(rows),'r467/scores.csv')
    out(pd.concat(panels,ignore_index=True),'r467/predictions.csv')
    print(pd.DataFrame(rows)[['id','n','n_event','C_gain','S_gain','outcome']])
def quarters(q):
    f=survey().join(q)
    price=assets()
    for i,items in [(468,list("gp")),(469,list(price))]:
        rows=[];panels=[]
        for k in items:
            if i==468:
                a=f.assign(y=f[k+"first"].shift(-1),mature=f.index+2)
                s=[k+"known"]
            else:
                a=features(k,price,f)
                s=["recent"]
            c=s+["g","p","gnext","pnext"]+([] if i==468 else ["annual","risk"])
            z=rolling(a[a.mature<=pd.Period("2026Q3")],s,c,["shock"],40,False)
            r=screening(z,k)
            if i==468:
                direct=a[k+"next"].loc[z.origin].values
                r["direct"]=float(((z.y-direct)**2).mean())
                r["abs_direct"]=float(abs(z.y-direct).mean())
                if r["direct"]<=max(r["Sx"],r["Cx"]) or r["abs_direct"]<=max(r["abs_Sx"],r["abs_Cx"]):
                    r.update(pass_screen=False,outcome="BLOCKED" if r["outcome"]=="BLOCKED" else "REJECTED")
            rows.append(r)
            panels.append(z.assign(id=k))
        report(i,rows,panels)
def compare_policy(q):
    from turn422 import frames
    from match463 import panel
    prices=panel()
    z=q.join(frames()[0][["policy"]]).join(prices[["m"]])
    rows=[]
    for key in ["policy","m"]:
        b=z.dropna(subset=[key])
        for label,g in [("whole",b),("omit_crises",b[~b.index.year.isin([2008,2009,2020,2021])]),
                     ("trim",b.drop(b.shock.abs().nlargest(2).index))]:
            v=g.shock*g[key]
            rows.append(dict(key=key,sample=label,n=len(v),positive=(v>0).sum(),negative=(v<0).sum(),zero=(v==0).sum(),
                corr=g.shock.corr(g[key]),rank=g.shock.rank().corr(g[key].rank()),top2=g.shock.abs().nlargest(2).sum()/g.shock.abs().sum()))
    out(pd.DataFrame(rows),"r470/clock.csv")
if __name__=="__main__":
    g=event();m,q=news(g)
    f=macro()
    diagnostics(f,m)
    months(f,m)
    quarters(q)
    compare_policy(q)
