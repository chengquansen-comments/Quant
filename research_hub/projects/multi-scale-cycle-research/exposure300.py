from placebo298 import days,sip,shifts,Path,pd,np,write
from opening29 import bars
def windows():
    actual,group,dates=days()
    a=bars()
    intraday=sip(dates)
    fee=(a.close.shift()*a.index.to_series().diff().dt.days*.05/365).fillna(0).cumsum().values
    out=[]
    for day,h in zip(dates,intraday[:,:,1]):
        j=a.index.get_loc(day)
        for age in range(5):
            i=j-1-age
            previous=(a.high.iloc[i+1:j].values*1.00036+fee[i+1:j]-fee[i])/a.close.iloc[i]-1
            high=max([0.]+list(previous))
            if high>=.15:continue
            loss=(h*1.00036+fee[j]-fee[i])/a.close.iloc[i]-1
            high1=max(high,loss[:17].max())
            high2=max(high1,loss[17:24].max())
            high3=max(high2,loss[24:].max())
            y="before" if high1>=.15 else "meeting" if high2>=.15 else "after" if high3>=.15 else "none"
            out.append(dict(day=day,origin=a.index[i],age=age,first=y,before=high1-high,
                meeting=high2-high1,after=high3-high2,total=high3-high,active=high1<.15))
    w=pd.DataFrame(out)
    assert (w.before+w.meeting+w.after-w.total).abs().max()<1e-13
    return w
def states(w):
    actual,g,dates=days()
    controls=dates.difference(actual)
    rows=[]
    for k,ix in [("actual",actual),("matched",g),("controls",controls)]:
        b=w[w.day.isin(ix)]
        for j,a in [("all",b),*b.groupby("age")]:
            r=dict(group=k,age=j,n=len(a),dates=a.day.nunique())
            for stage in ["before","meeting","after","none"]:
                v=a[a["first"]==stage]
                r[stage]=len(v)
                r[stage+"_days"]=v.day.nunique()
            rows.append(r)
    return pd.DataFrame(rows)
def compare(w):
    g=days()[1]
    out=[]
    for age,a in w.groupby("age"):
        for k,t in [("full",a),("active",a[a.active])]:
            b=t.set_index("day")
            l,r=shifts(g)
            days3=g[g.isin(b.index)&l.isin(b.index)&r.isin(b.index)]
            l,r=shifts(days3)
            for key in ["before","meeting","after","total"]:
                v=b.loc[days3,key]
                c=(b.loc[l,key].values+b.loc[r,key].values)*.5
                d=v-c
                out.append(dict(age=age,scope=k,stage=key,n=len(d),larger=d.gt(0).sum(),positive=v.gt(0).sum(),
                    avg_bps=1e4*v.mean(),baseline_bps=1e4*c.mean(),diff_bps=1e4*d.mean(),
                    omit_two_bps=1e4*d.drop(d.nlargest(2).index).mean(),best=d.idxmax().date(),
                    top_share=d.nlargest(2).sum()/d.clip(lower=0).sum() if d.gt(0).any() else None))
    return pd.DataFrame(out)
if __name__=="__main__":
    for k in (299,300):Path(f"r{k}").mkdir(exist_ok=True)
    w=windows()
    w.to_csv(".local/r300.csv",index=False)
    a=states(w)
    b=compare(w)
    write(a,"r299/first.csv")
    write(b,"r300/peak.csv")
    print(a[(a.group=="actual")|a.age.eq("all")].to_string(index=False))
    print(b[b.stage=="meeting"].round(3).to_string(index=False))
