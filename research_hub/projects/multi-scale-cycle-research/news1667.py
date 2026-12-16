"""EA-NEWS-MATRIX 1.0. One public update at a time, with all prior state held fixed."""
from euro1654 import pd,np,out,Path,hashlib
from get1217 import path
from reprice1293 import store
from functools import lru_cache
day=pd.Timedelta(days=1)
features=dict(I=["im","iq"],P=["py","pq","pending","provisional"],M=["rate","net"],C=["bank","demand"])
def releases(*,corrected,save=True):
    i=pd.read_csv("r1652/production.csv",parse_dates=["day"]).set_index("period")
    c=pd.read_csv("r1517/calendar.csv",parse_dates=["decision"])
    c=c.merge(pd.read_csv("r1499/information.csv")[["period","supplyB3","demandB3"]],on="period",validate="one_to_one")
    c=c.drop(columns="day").set_index("economic").rename(columns={"decision":"day","supplyB3":"bank","demandB3":"demand"})
    c["news"]=c.bank.diff()
    c.loc[c.day.shift().isna(),"news"]=np.nan
    a=pd.read_csv("r1637/earlier.csv")
    b=pd.read_csv("r1631/published.csv")
    if corrected:
        p=pd.concat([a,b],ignore_index=True)
        common=p[p.duplicated(["period","release"],keep=False)]
        assert len(common)==2 and common.period.eq("2017-07").all() and common.release.eq("FIN").all()
        assert common.day.nunique()==common.value.nunique()==1
        p=p.drop_duplicates(["period","release"]).sort_values("day")
        counts=p[p.period<="2026-10"].groupby("period").release.nunique()
        assert len(counts)==238 and counts.eq(2).all()
        assert p[(p.period=="2017-07")&(p.release=="FLS")].day.tolist()==["2017-07-31"]
    else:
        # Exact reproduction of the original snapshot only. See correction1672.md.
        p=pd.concat([a[a.period<"2017-07"],b]).sort_values("day")
    dates=p.pivot(index="period",columns="release",values="day").apply(pd.to_datetime)
    p=p.pivot(index="period",columns="release",values="value").join(dates.add_suffix("_day"))
    p["news"]=(p.FLS-p.FIN.shift()).round(3)
    p["change"]=p.FIN.diff(3).round(3)
    m=pd.read_csv("r1500/policy.csv",parse_dates=["decision"]).set_index("decision")
    decision=pd.DatetimeIndex(pd.read_excel(path,"Press Release Window").date.map(
        lambda v:pd.to_datetime(v,format="%d/%m/%Y") if isinstance(v,str) else pd.Timestamp(v)))
    assert decision.is_unique and decision.is_monotonic_increasing
    assert m.loc[pd.Timestamp("2007-01-01"):decision[-1]].index.isin(decision).all()
    agenda=m.net.reindex(decision,fill_value=0)
    flows=[]
    for key,table in [("I",i.set_index("day").rate),("P",p.set_index("FLS_day").news),("M",agenda),("C",c.set_index("day").news)]:
        u=table[table.index.notna()].dropna()
        for t,v in u.items():
            if pd.Timestamp("2007-07-01")<=t<=decision[-1] and not pd.Timestamp("2014-01-01")<=t<=pd.Timestamp("2014-04-30"):
                flows.append(dict(source=key,origin=t,news=v))
    d=pd.DataFrame(flows).sort_values(["source","origin"])
    assert not d.duplicated(["source","origin"]).any()
    if save:out(d,"r1672/announcements.csv" if corrected else "r1665/announcements.csv")
    return i,p,m,c,d,decision[-1]
def build_panel(i,p,m,c,d,cap):
    bank=c.dropna(subset=["day"])
    @lru_cache(None)
    def past(t):
        growth=i[i.day<=t].iloc[-1]
        final=p[p.FIN_day<=t].iloc[-1]
        flash=p[p.FLS_day<=t].iloc[-1]
        pending=flash.FLS_day>final.FIN_day
        last=m[m.index<=t]
        loan=bank[bank.day<=t].iloc[-1]
        return dict(im=growth.rate,iq=growth.value,py=final.FIN,pq=final.change,pending=int(pending),
                    provisional=round(flash.FLS-final.FIN,3) if pending else 0.,rate=last.rate.iloc[-1],
                    net=last.net[last.index>t-93*day].sum(),bank=loan.bank,demand=loan.demand,
                    I=growth.day,P=max(final.FIN_day,flash.FLS_day),M=last.index[-1],C=loan.day)
    data=[];samples=[]
    for r in d.itertuples():
        s=r.source;t=r.origin
        now=past(t)
        for delay in (0,1):
            row=dict(source=s,origin=t,news=r.news,delay=delay)
            for k,cols in features.items():
                prior=past(t-int(k==s or delay)*day)
                row.update({f:prior[f] for f in cols+[k]})
                assert row[k]<=t and (k!=s or row[k]<t)
            data.append(row)
            for key,horizons in [("I",[1,3,6,12]),("P",[1,3,6,12]),("M",[30,90,180,365]),("C",[1,2,4])]:
                if key==s:continue
                for h in horizons:
                    info=dict(**row,target=key,h=h)
                    if key=="M":
                        when=t+h*day
                        if when>cap:continue
                        start=t+day
                        truth=m.net[(m.index>t)&(m.index<=when)].sum()
                        carry=row["net"]
                    elif key=="C":
                        q=t.to_period("Q")+h
                        if str(q) not in c.index:continue
                        u=c.loc[str(q)]
                        if pd.isna(u.day):continue
                        start=q.start_time;when=u.day;truth=u.bank;carry=row["bank"]
                    else:
                        ref=t.to_period("M");q=ref+h
                        if key=="P":
                            if str(q) not in p.index:continue
                            u=p.loc[str(q)]
                            when=u.FIN_day
                            if pd.isna(when) or str(q) in ["2026-01","2026-02"]:continue
                            start=q.start_time
                            truth=u.FIN-now["py"];carry=row["pq"]
                        else:
                            v=i.loc[str(ref+1):str(q)]
                            if len(v)!=h:continue
                            start=(ref+1).start_time
                            truth=100*np.log1p(v.rate/100).sum()
                            when=v.day.max();carry=row["iq"]*h/3
                    assert t<start<=when
                    samples.append(dict(**info,start=start,mature=when,truth=truth,carry=carry))
    x=pd.DataFrame(samples)
    assert x.groupby(["source","target","h","origin"]).truth.nunique().eq(1).all()
    return x,pd.DataFrame(data)
def panel(*,corrected):
    args=releases(corrected=corrected)
    d=args[4]
    x,data=build_panel(*args)
    out(x[x.delay==0].groupby(["source","target","h"]).agg(n=("origin","size"),labels=("mature","nunique"),
        first=("origin","min"),last=("origin","max"),last_mature=("mature","max")).reset_index(),"r1672/support.csv" if corrected else "r1666/support.csv")
    out(pd.DataFrame(data),"r1672/information.csv" if corrected else "r1667/information.csv")
    store(x,"r1672/labels.csv.gz" if corrected else "r1667/labels.csv.gz")
    print(len(x),d.groupby("source").news.agg(["size",lambda v:v.gt(0).sum(),lambda v:v.lt(0).sum()]))
if __name__=="__main__":
    for n in range(1665,1668):Path("r"+str(n)).mkdir(exist_ok=True)
    panel(corrected=False)
