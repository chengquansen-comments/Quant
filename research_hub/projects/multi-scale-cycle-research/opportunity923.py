"""Every real-time signal at its actual report month, no future stability test on asset groups."""
from wait916 import pd,np,read,assets,out
def run():
    f=read()
    q=f[f.axis=="ipt"].set_index("origin")
    r=assets()
    final=pd.Period("2026-11")
    pairs=[];timeline=[]
    for h in [1,2,4]:
        alerts=q["turn"+str(h)].copy()
        alerts.index+=h-1
        eligible=alerts[alerts.index+5<=final].dropna()
        for k in ["market","Chips","Banks","Oil","Gold"]:
            v=100*r[k].rolling(3).sum()
            a=pd.DataFrame(dict(action=eligible,past=v.shift().reindex(eligible.index),
                           future=v.shift(-3).reindex(eligible.index))).dropna()
            # g represents the then-known edition, not later correctness or eventual concordance.
            for t,row in a.iterrows():
                timeline.append(dict(t=t,source=t-h,wait=h-1,k=k,sign=row.action,prior=row.past,actual=row.future))
                if not row.action:continue
                for label,first in [("all",a),("trend",a[np.sign(a.past)==np.sign(row.past)])]:
                    pool=first[(first.index+5<t)&(first.action==0)]
                    dates=[]
                    for old in pool.index:
                        if not dates or dates[-1]+3<=old:dates.append(old)
                    if dates:assert dates[-1]+5<t
                    base=pool.loc[dates,"future"].mean() if len(dates)>=12 else np.nan
                    pairs.append(dict(t=t,source=t-h,wait=h-1,k=k,sign=row.action,control=label,prior=row.past,
                         actual=row.future,n=len(dates),last=dates[-1] if dates else None,mean=base,delta=row.future-base))
    y=pd.DataFrame(timeline)
    out(y,"r921/prices.csv")
    s=y.groupby(["k","wait","sign"]).agg(n=("t","size"),positive=("actual",lambda x:x.gt(0).sum()),mean=("actual","mean"),
           median=("actual","median"),prior=("prior","mean")).reset_index()
    out(s,"r921/groups.csv")
    z=pd.DataFrame(pairs)
    out(z,"r922/pairs.csv")
    rows=[]
    for labels,g in z.groupby(["wait","k","sign","control"]):
        a=g.dropna(subset=["delta"])
        years=a.t.dt.year
        yearly=a.groupby(years).delta.mean()
        rows.append(dict(zip(["wait","k","sign","control"],labels),raw=len(g),n=len(a),years=len(yearly),
            up=yearly.gt(0).sum(),average_year=yearly.mean(),mean=a.delta.mean(),median=a.delta.median(),better=a.delta.gt(0).sum(),
            trim=a.delta.drop(a.delta.nlargest(2).index).mean(),
            ex=a[(a.t.dt.year>2021)|((a.t+3).dt.year<2020)].delta.mean()))
    out(pd.DataFrame(rows),"r922/summary.csv")
    result=[]
    for sign,d in y[(y.k=="market")&(y.sign!=0)].groupby("sign"):
        a=d.pivot(index="source",columns="wait",values="actual")
        for i in [0,1,3]:
            for j in [0,1,3]:
                if j<=i:continue
                joint=a[[i,j]].dropna()
                late=joint[j]-joint[i]
                result.append(dict(sign=sign,earlier=i,later=j,n=len(joint),years=joint.index.year.nunique(),
                    overlap=max(0,3-(j-i)),mean=late.mean(),median=late.median(),improved=(late>0).sum()))
    out(pd.DataFrame(result),"r923/calendar.csv")
if __name__=="__main__":run()
