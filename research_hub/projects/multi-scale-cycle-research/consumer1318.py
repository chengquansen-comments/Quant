"""CONSUMER-CREDIT-CLOCK 1.0. Never splice levels between releases."""
from distinct1299 import pd,np,out,Path,axes,terms,monthly,Extension,rates,archives,urls
fields=dict(home="NONREVSL",firm="BUSLOANS",I="INDPRO",P="CPIAUCSL",G="IPCONGD",income="RPI",sales="RETAILx",money="M2SL")
def run():
    src=archives()
    for n in urls():
        if "rev" not in n:src[pd.Period(n[:7],freq="M")]=(Extension(),n,"published")
    digests=pd.read_csv("r437/months.csv",index_col="vintage").sha256
    cache={};dates=[];revised=[];tags={}
    for v,r in sorted(src.items()):
        if v>pd.Period("2026-10"):continue
        a,m=monthly(v,r,list(fields.values())+rates)
        assert digests.loc[str(v)]==m["sha256"]
        a=a.reindex(columns=list(fields.values())+rates)
        tags[v]=r[-1]
        b={}
        for k,col in fields.items():
            values=a[col].where(a[col]>0)
            end=values.last_valid_index()
            dates.append(dict(version=v,history=r[-1],field=k,last=end,months=v.ordinal-end.ordinal if end else np.nan,unit_steps=int((np.log(values).diff().abs()>np.log(10)).sum())))
            b[k]=(np.log(values)*100).to_dict()
        b.update(M=a.FEDFUNDS.to_dict(),C=(a.BAA-a.AAA).to_dict(),slope=(a.GS10-a.TB3MS).to_dict())
        cache[v]=b
    def diff(v,k,end,h):
        if v not in cache:return np.nan
        assert end<v
        s=cache[v][k]
        x=np.array([s.get(end-i,np.nan) for i in range(h+1)])
        if not np.isfinite(x).all():return np.nan
        if k in fields and np.abs(np.diff(x)).max()>100*np.log(10):return np.nan
        return round(x[0]-x[-1],10)
    rows=[];outcomes=[]
    for v,b in cache.items():
        t=v+1
        for k in ["home","firm"]:
            e=v-3
            old=diff(v-1,k,e,3);new=diff(v,k,e,3)
            if not np.isfinite(old+new):continue
            ratio=np.exp((b[k][e]-cache[v-1][k][e])/100)
            revised.append(dict(field=k,version=v,month=e,ratio=ratio,scale=abs(np.log(ratio))>np.log(10),
                   previous=old,revised=new,change=new-old,opposite=new*old<0))
        for lag in [3,4]:
            e=t-lag
            row=dict(origin=t,version=v,history=tags[v],lag=lag,last=e,slope=b["slope"].get(e,np.nan),spread=b["C"].get(e,np.nan))
            for k in list(fields)+["M","C"]:
                row[k]=diff(v,k,e,3);row[k+"_prior"]=diff(v,k,e-3,3)
            for k in ["home","firm"]:row[k+"_acc"]=row[k]-row[k+"_prior"]
            rows.append(row)
            for h in terms:
                for k in ["I","G","P"]:
                    outcomes.append(dict(origin=t,lag=lag,target=k,h=h,start=t+1,end=t+h,mature=t+h+2,
                         y=diff(t+h+1,k,t+h,h),hold=diff(v,k,e,h)))
    a=pd.DataFrame(dates)
    out(a,"r1317/coverage.csv")
    out(a.groupby(["field","history","months"],dropna=False).size().rename("n").reset_index(),"r1317/ages.csv")
    z=pd.DataFrame(revised)
    out(z,"r1317/revisions.csv")
    print(z[z.scale].head().to_string(index=False))
    d=pd.DataFrame(rows)
    out(d,"r1318/inputs.csv")
    out(pd.DataFrame(outcomes),"r1319/labels.csv")
    support=[]
    for lag,g in d.dropna(subset=["home_acc","firm_acc"]).groupby("lag"):
        for k in ["home","firm","home_acc","firm_acc"]:
            for side in [-1,1]:
                flag=np.sign(g[k]).eq(side)
                support.append(dict(lag=lag,field=k,side=side,n=flag.sum(),runs=(flag&(~flag.shift(fill_value=False)|g.origin.ne(g.origin.shift()+1))).sum(),
                    years=g.origin[flag].dt.year.nunique(),same=(flag&(g.home_acc*g.firm_acc>0)).sum()))
    out(pd.DataFrame(support),"r1318/support.csv")
    print(d.groupby("lag").size(),z.groupby("field").opposite.agg(["size","sum"]))
if __name__=="__main__":run()
