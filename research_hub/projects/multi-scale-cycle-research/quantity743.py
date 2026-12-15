"""US-QUANTITY-TURNS 1.0: no backfilled phase, separate origin and observation."""
from vintages732 import pd,np,out,inputs,label,quarterly_m2,load,qend
from itertools import groupby,product
names=["I","P","M","C"]
sectors=["HH","Corp"]
bands=[0,.10,.25]
def panel():
    z=pd.read_csv("r731/within.csv")
    z.q=pd.PeriodIndex(z.q,freq="Q")
    return z
def common(raw,key,lag):
    a=raw[(raw.key==key)&(raw.delay==lag)].set_index("q")
    first=raw[raw.key==key].q.min()
    x=a[["G_move","P_move","M2_move","credit_move"]].set_axis(names,axis=1)
    x=x.reindex(pd.period_range(first,qend,freq="Q"))
    return x.where(x.notna().all(axis=1),axis=0)
def support(raw):
    rows=[]
    for key,lag,width in product(sectors,[2,1],bands):
        x=common(raw,key,lag)
        for k in names:
            s=x[k]
            for sign in [1,-1]:
                hit=s*sign>width
                runs=hit&~hit.shift(fill_value=False)
                rows.append(dict(sector=key,lag=lag,band=width,axis=k,sign=sign,n=s.count(),support=hit.sum(),
                   runs=runs.sum(),years=s[hit].index.year.nunique(),
                   max_gap=max((len(list(a)) for b,a in groupby(s.isna()) if b),default=0)))
    out(pd.DataFrame(rows),"r742/support.csv")
def decompose(raw):
    g,p=load()
    m=quarterly_m2()
    credit={label[k]:z for k,z in inputs().items()}
    rows=[];diag=[]
    for key in sectors:
        x=common(raw,key,2)
        for k,b in zip(names,[g,p,m,credit[key]]):
            new=[];old=[]
            for q in x[k].dropna().index:
                e=q-2
                s=b[q]
                now=100*np.log(s[e]/s[e-1])
                exit_rate=100*np.log(s[e-4]/s[e-5])
                assert abs(now-exit_rate-x.at[q,k])<1e-8
                new.append(now);old.append(exit_rate)
                prior=100*np.log(s[e-1]/s[e-2])
                rows.append(dict(sector=key,q=q,end=e,k=k,enter=now,leave=exit_rate,previous=prior,
                    annual_move=now-exit_rate,quarter_move=now-prior,oppose=(now-exit_rate)*(now-prior)<0))
            diag.append(dict(sector=key,axis=k,n=len(new),new_std=np.std(new),leave_std=np.std(old),
                        cov=np.cov(new,old,ddof=0)[0,1],move_std=np.std(np.subtract(new,old)),
                        conflict=sum(r["oppose"] for r in rows if r["sector"]==key and r["k"]==k)))
    out(pd.DataFrame(rows),"r742/flows.csv")
    out(pd.DataFrame(diag),"r742/variance.csv")
def events(x,lag,band):
    status=[]
    for k in x.columns:
        d=age=last=0
        for q,v in x[k].items():
            before=d
            if not np.isfinite(v):
                d=age=last=0
            else:
                side=int(v>band)-int(v<-band)
                if side!=0 and side==last:d=side
                age=age+1 if d and d==before else int(d!=0)
                last=side
            switched=d*before<0
            status.append(dict(q=q,k=k,end=q-lag,valid=np.isfinite(v),reading=v,sign=last,prior=before,
                phase=d,age=age,turn=switched,first=q-lag-1 if switched else None))
    return pd.DataFrame(status)
def all_clocks():
    data=panel()
    panels={}
    for sector,lag,band in product(sectors,[2,1],bands):
        a=common(data,sector,lag)
        panels[sector,lag,band]=events(a,lag,band).assign(sector=sector,lag=lag,band=band)
    return panels
def run():
    data=panel()
    support(data)
    decompose(data)
    p=all_clocks()
    z=pd.concat(p.values(),ignore_index=True)
    out(z[z.turn],"r743/turns.csv")
    out(z[z.turn].groupby(["sector","lag","band","k","phase"]).agg(n=("q","size"),
        first=("q","min"),last=("q","max")).reset_index(),"r743/counts.csv")
    out(z[z.q==qend],"r748/latest.csv")
    out(z[(z.band==0)&(z.lag==2)],"r743/status.csv")
if __name__=="__main__":run()
