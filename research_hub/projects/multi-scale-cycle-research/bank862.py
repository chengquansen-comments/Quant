"""US-CREDIT-MIX 1.0. Published quantities and earliest economic start."""
from month437 import archives,urls,Extension,monthly,Path,pd,np,out
from fx727 import frame,clock
from turn422 import corr
from sequence518 import confirm
axes=["ip","infl","m","c"]
def data():
    pages=archives()
    for n in urls():
        if "rev" not in n:pages[pd.Period(n[:7],"M")]=(Extension(),n,"published")
    checks=pd.read_csv("r437/months.csv").set_index("vintage").sha256
    levels={}
    for v,meta in pages.items():
        x,r=monthly(v,meta,["BUSLOANS","REALLN","M2SL"])
        assert checks.loc[str(v)]==r["sha256"]
        if v+1<=clock.max():levels[v+1]=x
    rows=[]
    def stats(v,e):
        if v not in levels:return [np.nan]*4
        x=levels[v].reindex(pd.period_range(e-3,e,freq="M"))
        if not x[["BUSLOANS","REALLN"]].gt(0).all().all():return [np.nan]*4
        q=100*np.log(x.iloc[-1]/x.iloc[0])
        pair=x.BUSLOANS+x.REALLN
        return q.BUSLOANS,q.REALLN,100*np.log(pair.iloc[-1]/pair.iloc[0]),q.M2SL
    for t in clock:
        e=t-2
        business,real,total,money=stats(t,e)
        z=dict(t=t,through=e,business=business,real=real,total=total,money=money,mix=business-real)
        for h in [-1,1,12]:
            b,r,_,_=stats(t+h,e)
            z["recast"+str(h)]=b-r
        rows.append(z)
    f=pd.DataFrame(rows).set_index("t")
    # A month earlier cannot include the withheld month under the fixed clock.
    assert f["recast-1"].isna().all()
    f=f.join(frame(".local/fx722.csv")[axes+["slope"]])
    out(f.reset_index(),"r860/panel.csv")
    checks=[]
    for h in [1,12]:
        later=f["recast"+str(h)]
        for label,v in [("all",f),("published",f.loc["2015-02":])]:
            x=v["mix"];d=(later-x).dropna()
            checks.append(dict(h=h,label=label,n=len(d),flips=(x*later<0).sum(),
                  max_gap=d.abs().max(),peak=d.abs().idxmax(),median=d.abs().median()))
    out(pd.DataFrame(checks),"r860/changes.csv")
    out(f.reset_index().assign(size=f["mix"].abs().to_numpy()).nlargest(10,"size"),"r860/tails.csv")
    return f
def associations(f):
    rows=[]
    for y in axes:
        for h in [0,5]:
            for x in ["mix","business","real","money"]:
                target=f[y].shift(-h)
                z=pd.DataFrame(dict(x=f[x],y=target,total=f.total))
                if h:z["prior"]=f[y]
                for name,d in [("all",z),("published",z.loc["2015-02":]),
                        ("ex",z[((z.index+h).year<2020)|(z.index.year>2021)])]:
                    g=d.dropna()
                    rows.append(dict(source=x,axis=y,h=h,period=name,n=len(g),raw=corr(g,0),partial=corr(g,1)))
    out(pd.DataFrame(rows),"r861/sequence.csv")
def transitions(f):
    rows=[];summary=[]
    for width in [0,.10,.25]:
        w=f[["mix","ip"]]
        s,v=confirm(w,{"mix":width,"ip":width})
        for sign,suffix in [(1,"+"),(-1,"-")]:
            hits=[]
            times=v["mix"+suffix]
            for i in times:
                t=w.index[i]
                if s["ip"][i]!=-sign:continue
                after=w.iloc[i+1:i+10]
                valid=len(after)==9 and after.notna().all().all()
                pos=next((j for j in v["ip"+suffix] if i<j<=i+9),None) if valid else None
                report=w.index[pos] if pos else None
                changed=report-3 if pos else None
                state=("missing" if not valid else "none" if pos is None else "early" if changed>t else "same" if changed==t else "late")
                row=dict(band=width,sign=sign,t=t,confirmed=report,economic=changed,state=state,
                 lead=pos-i-3 if pos else None,full_window=bool(pos and pos-i>5))
                hits.append(row);rows.append(row)
            summary.append(dict(band=width,sign=sign,turns=len(times),eligible=len(hits),
              **{k:sum(r["state"]==k for r in hits) for k in ["missing","early","same","late","none"]},
              distinct=len(set(r["economic"] for r in hits if r["state"]=="early")),
              full=sum(r["full_window"] for r in hits)))
    out(pd.DataFrame(rows),"r862/cases.csv")
    out(pd.DataFrame(summary),"r862/counts.csv")
if __name__=="__main__":
    f=data()
    associations(f)
    transitions(f)
