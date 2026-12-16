"""EURO-HICP-RELEASE 1.0/1.1. Preserve both database and contemporary release evidence."""
from hicp1630 import pd,Path,np,out,core,names
def load():
    a=pd.read_csv("r1630/first.csv")
    b=pd.read_csv("r1631/published.csv",parse_dates=["day"])
    d=b.pivot(index="period",columns="release",values="day").rename(columns=lambda k:k+"_day")
    x=b.pivot(index="period",columns="release",values="value").reset_index()
    x["axis"]="release_TOTAL"
    z=pd.concat([a,x],ignore_index=True)
    z=z[(z.period>="2017-07")&(z.period<="2026-11")].copy()
    z=z.merge(d.reset_index(),on="period",validate="many_to_one")
    assert (z.FLS_day.dropna()<z.FIN_day.shift(-0).loc[z.FLS_day.notna()].fillna(pd.Timestamp("2026-12-31"))).all()
    return z
def build(g):
    g=g.sort_values("period").copy()
    assert len(g)==113 and pd.PeriodIndex(g.period,freq="M").is_monotonic_increasing
    assert g.FIN.iloc[:-1].notna().all() and g.FLS.iloc[1:].notna().all()
    g["prev"]=g.FIN.shift()
    g["lag3"]=g.FIN.shift(3)
    assert (g.FIN_day.shift().iloc[1:]<g.FLS_day.iloc[1:]).all()
    g["days"]=(g.FIN_day-g.FLS_day).dt.days
    g["gap"]=(g.FIN-g.FLS).round(3)
    g["abs_gap"]=g.gap.abs()
    g["fast"]=np.sign((g.FLS-g.prev).round(3))
    g["slow"]=np.sign((g.FIN-g.prev).round(3))
    g["diff"]=g.fast!=g.slow
    g["opposite"]=g.fast*g.slow<0
    return g[g.period>="2017-08"]
def trace(g):
    phase=last=0;rows=[]
    for q in g.sort_values("period").itertuples():
        sign=lambda v:int(np.sign(round(v,3)))
        slow=sign(q.FIN-q.lag3)
        fast=sign(q.FLS-q.lag3)
        fin=slow if slow and slow==last else phase
        flash=fast if fast and fast==last else phase
        rows.append(dict(period=q.period,real=fin*phase<0,quick=flash*phase<0,fin=fin,flash=flash,prior=phase,slow=slow,fast=fast))
        phase=fin;last=slow
    return rows
def evaluate(g):
    q=g.sort_values("period").reset_index(drop=True)
    assert len(q)>=100
    a=pd.DataFrame(trace(q.iloc[3:]))
    b=pd.DataFrame(trace(q.assign(FIN=q.FLS,lag3=q.FLS.shift(3)).iloc[3:]))
    a["pure"]=b.real;a["pure_phase"]=b.fin
    a["evaluated"]=a.prior!=0
    a["next"]=a.real.shift(-1).eq(True)
    a["next_phase"]=a.fin.shift(-1)
    return a
def run():
    for n in range(1632,1636):Path("r"+str(n)).mkdir(exist_ok=True)
    d=load()
    u=pd.concat([build(g) for _,g in d.groupby("axis")],ignore_index=True)
    p=u[u.FIN.notna()]
    out(p,"r1632/paired.csv")
    out(p.groupby("axis").agg(n=("period","size"),mean_abs=("abs_gap","mean"),changed=("gap",lambda x:x.ne(0).sum()),
           different=("diff","sum"),opposite=("opposite","sum"),days=("days","median")).reset_index(),"r1632/revisions.csv")
    states=[];counts=[];effects=[]
    for axis,g in p.groupby("axis"):
        v=evaluate(g)
        v["axis"]=axis
        states.append(v)
        for k in ["quick","pure"]:
            for sample,mask in [("all",v.evaluated),("old",v.evaluated&(v.period<"2026-01"))]:
                a=v[mask].copy()
                pred=a[k];direction=a.flash if k=="quick" else a.pure_phase
                hit=pred&a.real&direction.eq(a.fin)
                extra=pred&~hit
                can_follow=a.period<a.period.max()
                later=extra&a["next"]&direction.eq(a.next_phase)&can_follow
                counts.append(dict(axis=axis,method=k,sample=sample,n=len(a),real=a.real.sum(),alerts=pred.sum(),same=hit.sum(),
                        missed=(a.real&~hit).sum(),extra=extra.sum(),later=later.sum(),unknown=(extra&~can_follow).sum(),
                        unresolved=(extra&can_follow&~later).sum()))
                for s in [-1,1]:
                    y=a.period.str[:4]
                    valid=pred&direction.eq(s)
                    years=y[valid].value_counts()
                    effects.append(dict(axis=axis,method=k,sample=sample,side=s,n=valid.sum(),same=(hit&valid).sum(),
                        years=len(years),peak=years.max() if len(years) else 0))
    out(pd.concat(states,ignore_index=True),"r1633/turns.csv")
    out(pd.DataFrame(counts),"r1634/persistence.csv")
    out(pd.DataFrame(effects),"r1635/directions.csv")
    print(pd.DataFrame(counts).query("axis in ['TOTAL','release_TOTAL','TOT_X_NRG_FOOD'] & sample=='all'").to_string(index=False))
if __name__=="__main__":run()
