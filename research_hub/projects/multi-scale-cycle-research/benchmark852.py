"""Same-month benchmark differences and retrospective announcement association."""
from turn422 import rolling,metrics,valid,pd,np,out,corr
def fit(a,k):
    f=a.copy()
    f["delta"]=a.Cx-a.end
    f["y"]=a.y-a.end
    z=rolling(f,[],["hold","end","other"],["delta"],36,False)
    assert (z["last"]<z.origin).all() and np.allclose(z.S,z.U)
    z["direct"]=f.delta.loc[z.origin].values
    z["half"]=z.direct/2
    z["zero"]=0.
    r={};ok=True
    for p in [2,1]:
        b=metrics(z,p)
        for key in ["direct","half","zero"]:
            b[key]=abs(z.y-z[key]).pow(p).mean()
            ok &= max(b["Sx"],b["Cx"])<b[key]
        ok &= valid(b)
        if p==2:ok &= min(b["S_gain"],b["C_gain"])>=.01
        for base in ["S","C"]:
            old=abs(z.y-z[base])**p;dx=old-abs(z.y-z[base+"x"])**p
            v=dx.rolling(6).sum().values
            ends=[j for j in range(5,len(z)) if z.origin.iloc[j-5]+5==z.origin.iloc[j]]
            _,i,j=max((v[i]+v[j],i,j) for i in ends for j in ends if i+6<=j)
            mask=np.ones(len(z),dtype=bool)
            mask[i-5:i+1]=False;mask[j-5:j+1]=False
            for lab,s in [("blocks",mask),("new",z.origin>=pd.Period("2018-07"))]:
                b[base+lab]=dx[s].sum()/old[s].sum()
                ok &= b[base+lab]>0
        if p==2:r.update(b)
        else:r.update({"mae_"+name:val for name,val in b.items() if name not in ["years","first","final"]})
    enough=len(z)>=90 and r["years"]>=8
    return dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=bool(ok and enough),
         outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",**r),z.assign(key=k)
def revision(a,k):
    u=a.late-a.end
    before=abs(a.y-a.end);after=abs(a.y-a.late)
    d=a.assign(days=(a.late_date-a.end_date).dt.days,lead=(a.day-a.late_date).dt.days)
    return dict(k=k,n=len(u),days=d.days.median(),lead=d.lead.median(),changed=(abs(u)>1e-9).sum(),
               material=(abs(u)>.01).sum(),opposite=(a.end*a.late<0).sum(),better=(after<before-1e-9).sum(),
               mean_change=abs(u).mean(),peak=abs(u).idxmax(),largest=abs(u).max(),delta_mae=after.mean()-before.mean())
def response(a,k):
    z=pd.read_csv("r840/markets.csv")
    z.t=pd.PeriodIndex(z.t,freq="M")
    z=z[z.asset.isin(["BTC","ETH","SOXX","SOXX_SPY","TLT"])].dropna(subset=["on_date","past20"]).copy()
    rows=[]
    for name,x in z.groupby("asset"):
        g=x.set_index("t").join(a[["y","Cx","end","late"]],how="inner")
        assert len(g)==len(x)
        for col in ["Cx","end","late"]:
            h=g.assign(shock=g.y-g[col])[["shock","on_date","update","past20"]]
            m=h.drop(h.shock.abs().nlargest(2).index)
            w=h[(h.index.year<2020)|(h.index.year>2021)]
            rows.append(dict(k=k,asset=name,reference=col,n=len(h),raw=corr(h,0),partial=corr(h,1),
              trim=corr(m,1),ex=corr(w,1),positive=(h.shock>0).sum(),same=(h.shock*h.on_date>0).sum()))
    return rows
def run():
    z=pd.read_csv("r846/matched.csv",parse_dates=["day","late_date","end_date"])
    for k in ["origin","mature"]:z[k]=pd.PeriodIndex(z[k],freq="M")
    tests=[];book=[];rev=[];obs=[]
    for k,f in z.groupby("series"):
        a=f.set_index("origin")
        test,p=fit(a,k);tests.append(test);book.append(p)
        rev.append(revision(a,k));obs+=response(a,k)
    out(pd.DataFrame(tests),"r849/scores.csv")
    out(pd.concat(book,ignore_index=True),"r849/predictions.csv")
    out(pd.DataFrame(rev),"r850/updates.csv")
    out(pd.DataFrame(obs),"r851/market.csv")
    v=z.groupby("series").agg(n=("origin","size"),first=("origin","min"),last=("origin","max"),annual_tags=("origin",lambda x:x.dt.year.nunique()))
    v["archived_daily_vintages"]=False
    out(v.reset_index(),"r852/scope.csv")
if __name__=="__main__":run()
