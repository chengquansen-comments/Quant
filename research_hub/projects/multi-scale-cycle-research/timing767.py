"""US-SPF-TURN-TIMING 1.0 binary tests and unrestricted outcome checks."""
from timing764 import rolling,metrics,valid,cut,assets,pd,np,out,qend
def skill(a,k):
    s=["sign","age","mean_ahead","mean_earlier"]
    c=s+["flat_ahead","flat_earlier","p0","p1","p2","p3","now"]
    z=rolling(a,s,c,["spf_ahead","spf_earlier"],40,True)
    assert (z["last"]<z.origin).all()
    b=a.loc[z.origin]
    z["direct"]=b.spf_ahead.to_numpy()
    z["target"]=b.economic.to_numpy()
    r=metrics(z)
    r["direct"]=(z.y-z.direct).pow(2).mean()
    ok=valid(r) and max(r["Sx"],r["Cx"])<r["direct"] and min(r["C_gain"],r["S_gain"])>=.01
    for col in ["S","C"]:
        loss=(z.y-z[col])**2
        diff=loss-(z.y-z[col+"x"])**2
        arr=diff.rolling(6).sum().values
        _,i,j=max((arr[i]+arr[j],i,j) for i in range(5,len(z)-6) for j in range(i+6,len(z)))
        keep=np.ones(len(z),dtype=bool)
        keep[i-5:i+1]=False;keep[j-5:j+1]=False
        def omit(y):return (z.origin.dt.year>y+1)|(z.mature.dt.year<y)
        for lab,g in [("pre",z.origin<cut),("post",z.origin>=cut),("ex08",omit(2008)),("both",omit(2008)&omit(2020)),
                        ("blocks",keep),*[("phase"+str(t),z.origin.array.asi8%3==t) for t in range(3)]]:
            r[col+lab]=diff[g].sum()/loss[g].sum()
            ok &= r[col+lab]>0
    n=z[z.y==1].target.nunique()
    enough=len(z)>=100 and r["years"]>=20 and min(z.y.sum(),len(z)-z.y.sum())>=30 and n>=20
    return dict(id=k,asset=k,n=len(z),positive=z.y.sum(),unique=n,skill=r["C_gain"],pass_screen=bool(ok and enough),
            outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",**r),z.assign(id=k)
def firsts(a,k):
    rows=[]
    a=a[a.actual.notna()]
    for tag,g in [("true",a[(a.spf_case=="ahead")&(a.actual=="ahead")]),
                  ("late",a[(a.spf_case=="ahead")&(a.actual=="earlier")]),
                  ("false",a[(a.spf_case=="ahead")&(a.actual=="none")]),
                  ("missed",a[(a.spf_case!="ahead")&(a.actual=="ahead")]),
                  ("all",a)]:
        x=g.dropna(subset=["first_case"])
        base=x.spf_case==x.first_case
        follow=x.first_case==x.actual
        rows.append(dict(k=k,group=tag,origins=len(g),complete=len(x),news_change=(~base).sum(),revision_change=(~follow).sum(),
                only_news=((~base)&follow).sum(),only_revision=(base&~follow).sum(),both=((~base)&~follow).sum(),
                restored=((~base)&(x.spf_case==x.actual)).sum()))
    return rows
def markets(x):
    r=100*assets()[["market","Chips","Banks","Oil","Gold"]].rolling(3).sum()
    r=r[r.index.month%3==0].copy()
    r.index=r.index.asfreq("Q")
    rows=[]
    for v in x.itertuples():
        if v.q+2>qend:continue
        old=r.loc[:v.q-2].dropna()
        assert len(old)>=20
        for k in r:
            actual=r.at[v.q+1,k]
            baseline=old[k].mean()
            rows.append(dict(axis=v.k,q=v.q,expected=v.spf_case,direction=-v.sign,asset=k,actual=actual,delta=actual-baseline))
    a=pd.DataFrame(rows)
    out(a,"r767/markets.csv")
    out(a.groupby(["axis","expected","direction","asset"]).agg(n=("q","size"),mean=("delta","mean"),
             median=("delta","median"),above=("delta",lambda v:(v>0).sum())).reset_index(),"r767/summary.csv")
def run():
    x=pd.read_csv("r762/windows.csv")
    for k in ["q","mature"]:x[k]=pd.PeriodIndex(x[k],freq="Q")
    scores=[];book=[];updates=[]
    for k,a in x.groupby("k"):
        row,z=skill(a.set_index("q"),k)
        scores.append(row);book.append(z);updates+=firsts(a,k)
    out(pd.DataFrame(scores),"r765/scores.csv")
    out(pd.concat(book,ignore_index=True),"r765/predictions.csv")
    out(pd.DataFrame(updates),"r766/changes.csv")
    markets(x)
if __name__=="__main__":run()
