"""Revision sensitivity at fixed forecasts. All vintage joins use calendar keys."""
from month437 import archives,urls,Extension,monthly,pd,np,out
from fx727 import frame
from turn422 import corr
keys=["ppi","cpi","ip"]
def read():
    pages=archives()
    for name in urls():
        if "rev" not in name:pages[pd.Period(name[:7],"M")]=(Extension(),name,"published")
    ref=pd.read_csv("r437/months.csv").set_index("vintage").sha256
    result={}
    for v,info in sorted(pages.items()):
        if v>pd.Period("2026-10"):continue
        code="PPIFGS" if v<pd.Period("2016-03") else "WPSFD49207"
        f,r=monthly(v,info,[code,"CPIAUCSL","INDPRO"])
        assert ref.at[str(v)]==r["sha256"]
        z=f[[code,"CPIAUCSL","INDPRO"]].set_axis(keys,axis=1)
        result[v]=z.reindex(pd.period_range(v-40,v-1,freq="M"))
    return result
def continuity(pages):
    rows=[];missing=[]
    for v,d in pages.items():
        if v-1 not in pages:continue
        for k in keys:
            x=pd.concat([d[k],pages[v-1][k]],axis=1).dropna().tail(24)
            if len(x)!=24 or x.index[0]+23!=x.index[-1]:
                missing.append(dict(k=k,edition=v,available=len(x),begin=x.index.min(),end=x.index.max()))
                continue
            ab=100*np.log(x).diff().dropna()
            gap=(ab.iloc[:,0]-ab.iloc[:,1]).abs()
            rows.append(dict(v=v,month=v.month,k=k,last=x.index[-1],switch=v==pd.Period("2016-03"),
               median=gap.median(),largest=gap.max(),mean=gap.mean(),changed=(gap>1.e-7).sum(),
               flips=(ab.iloc[:,0]*ab.iloc[:,1]<0).sum()))
    z=pd.DataFrame(rows)
    out(pd.DataFrame(missing),"r817/gaps.csv")
    out(z[z.k=="ppi"],"r817/adjacent.csv")
    out(z[z.k!="ppi"],"r818/adjacent.csv")
    summary=[]
    for k,b in z.groupby("k"):
        change=b[b["switch"]].iloc[0]["median"]
        if k=="ppi":assert abs(change-pd.read_csv("r810/overlap.csv").gap.median())<1e-8
        for month,g in b[~b["switch"]].groupby("month"):
            summary.append(dict(key=k,month=month,n=len(g),nonzero=(g["median"]>1.e-7).sum(),
                      same_or_larger=(g["median"]>=change-1.e-8).sum(),median=g["median"].median(),max=g["median"].max(),
                      max_date=g.loc[g["median"].idxmax(),"v"],above=(g["median"]>.10).sum(),benchmark=change))
    out(pd.DataFrame(summary),"r818/calendar.csv")
def revisions(pages):
    table=[]
    cut=pd.Period("2016-03")
    def get(v,t,k):
        if v not in pages:return np.nan
        p=pages[v][k]
        return 100*np.log(p[t]/p[t-1])
    for t in pd.period_range("2002-01","2026-09",freq="M"):
        v=t+1
        for h in [3,12]:
            for k in keys:
                if k=="ppi" and v<cut<=v+h:continue
                old=get(v,t,k)
                new=get(v+h,t,k)
                if not np.isfinite(old+new):continue
                table.append(dict(economic=t,first=v,later=v+h,k=k,h=h,x=old,y=new,change=new-old,
                       flip=old*new<0,any_sign=np.sign(old)!=np.sign(new)))
    z=pd.DataFrame(table)
    out(z,"r819/pairs.csv")
    out(z.groupby(["k","h"]).agg(n=("x","size"),flips=("flip","sum"),sign_change=("any_sign","sum"),
          mae=("change",lambda a:a.abs().mean()),largest=("change",lambda a:a.abs().max())).reset_index(),"r819/counts.csv")
    return z
def score(z):
    f=pd.concat([pd.read_csv(f"r{i}/predictions.csv") for i in [811,812,813]],ignore_index=True)
    f.origin=pd.PeriodIndex(f.origin,freq="M")
    f["economic"]=[t+h for t,h in zip(f.origin,f.h)]
    rows=[]
    for (key,lag,label),g in f.groupby(["target","h","regime"]):
        for h in [3,12]:
            a=g.merge(z[(z.k==key)&(z.h==h)].rename(columns={"y":"later_y"}),on="economic",validate="one_to_one")
            assert np.allclose(a.y,a.x,atol=1.e-8,rtol=0)
            for k in ["S","C","Sx","Cx","U","zero","hold","survey"]:
                for power in [1,2]:
                    old=(a[k]-a.y).abs().pow(power).mean()
                    new=(a[k]-a.later_y).abs().pow(power).mean()
                    rows.append(dict(target=key,horizon=lag,regime=label,h=h,n=len(a),model=k,power=power,first=old,revised=new,delta=new-old))
    out(pd.DataFrame(rows),"r820/fixed.csv")
def turns(z):
    rows=[]
    for (k,h),v in z.groupby(["k","h"]):
        a=v.set_index("economic").reindex(pd.period_range(v.economic.min(),v.economic.max(),freq="M"))
        paired=a.x.notna()&a.x.shift().notna()
        if k=="ppi":paired.loc[pd.Period("2016-02")]=False
        for sign in [-1,1]:
            old=(sign*a.x>0)&(sign*a.x.shift()<0)&paired
            new=(sign*a.y>0)&(sign*a.y.shift()<0)&paired
            rows.append(dict(k=k,h=h,to=sign,adjacent=paired.sum(),old=old.sum(),updated=new.sum(),common=(old&new).sum(),
                    removed=(old&~new).sum(),added=(~old&new).sum(),pause=((a.x==0)|(a.x.shift()==0))[paired].sum()))
    out(pd.DataFrame(rows),"r821/turns.csv")
def associations(z):
    info=frame("r810/series.csv")
    rows=[]
    for (k,h),v in z.groupby(["k","h"]):
        g=v.set_index("economic")
        for key in ["PPC","PRC"]:
            for lag in [0,1]:
                d=g.join(info[[key]].shift(lag)).dropna()
                y=d[[key,"change","x"]].round(7)
                rows.append(dict(k=k,revision_lag=h,indicator=key,lead=lag,n=len(y),rank=corr(y,0),partial=corr(y,1)))
    out(pd.DataFrame(rows),"r822/corr.csv")
if __name__=="__main__":
    pages=read();continuity(pages)
    v=revisions(pages);score(v);turns(v);associations(v)
