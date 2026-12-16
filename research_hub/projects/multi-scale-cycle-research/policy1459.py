"""POLICY-REAL-CURVE 1.0. Same edition H.15 quotes, same business day, no intraday attribution."""
from curve1455 import schedule,parse,rates,root,pd,Path,out,hashlib
from turn422 import np
from split942 import nominal
from get939 import saved
def archive():
    registry=pd.read_csv("r1455/registry.csv")
    values={k:{} for k in rates}
    for q in registry.to_dict("records"):
        b=(root/q["file"]).read_bytes()
        assert hashlib.sha256(b).hexdigest()==q["sha256"]
        x=parse(b,q)
        for col in x:
            k,day=col.split("_")
            t=pd.to_datetime(day,format="%Y%m%d")
            assert t not in values[k]
            values[k][t]=x[col].dropna()
    events=schedule()
    versions=pd.DatetimeIndex(sorted(set(events.before)|set(events.after)))
    assert all(pd.DatetimeIndex(sorted(v)).equals(versions) for v in values.values())
    d={};rows=[]
    for t in versions:
        x=pd.concat({k:values[k][t] for k in rates},axis=1,sort=True)
        a=x.dropna().copy()
        a["P5"]=a.DGS5-a.DFII5;a["P10"]=a.DGS10-a.DFII10
        a["curve"]=a.DGS10-a.DGS5;a["Rcurve"]=a.DFII10-a.DFII5
        a["Pcurve"]=a.P10-a.P5
        assert np.max(np.abs(a["curve"]-a.Rcurve-a.Pcurve))<1e-10
        d[t]=a
        rows.append(dict(edition=t,end=a.index[-1],age=(t-a.index[-1]).days,complete=len(a),incomplete=len(x)-len(a),
             **{k+"_last":values[k][t].index[-1] for k in rates}))
    out(pd.DataFrame(rows),"r1455/quotes.csv")
    return d,values
def analyze(d):
    events=schedule()
    actions=pd.read_csv("r690/actions.csv",parse_dates=["date"]).set_index("date").sort_index()
    records=[];resets=[]
    for q in events.itertuples():
        t=q.meeting;early=d[q.before];after=d[q.after]
        latest=early.index[-1]
        assert latest<t
        pre=actions[actions.index<t]
        current=actions[actions.index<=t].iloc[-1].midpoint
        change=100*(current-pre.iloc[-1].midpoint)
        assert abs(change-100*actions.delta.get(t,0.))<1e-8
        old=pre[pre.index<=t-pd.Timedelta(days=93)]
        anchor=pre.iloc[-1].midpoint
        info=dict(meeting=t,before=q.before,after=q.after,early_weekday=latest,age=(t-latest).days,latest=after.index[-1],
                  level=anchor,delta=change,current=current,prior93=100*(anchor-old.iloc[-1].midpoint),
                  interim=int(pre[pre.index>t-pd.Timedelta(days=93)].unscheduled.sum()))
        for k in early:
            info[k+"_old"]=early[k].iloc[-1]
            info[k+"_prior"]=round(100*(early[k].iloc[-1]-early[k].iloc[-22]),8) if len(early)>=22 else np.nan
        shared=early.join(after,how="inner",rsuffix="_post")
        for k in rates:
            x=(shared[k+"_post"]-shared[k]).abs()*100
            resets.append(dict(meeting=t,k=k,n=len(x),revised=(x>1e-8).sum(),max_change=x.max(),latest=x.get(latest,np.nan)))
        if t not in after.index:
            records.append(dict(**info,status="missing_meeting"));continue
        prev=after.index[after.index<t][-1]
        info.update(prev=prev,prev_age=(t-prev).days,lag=(after.index[-1]-t).days)
        for k in after:
            info[k]=round(100*(after.at[t,k]-after.at[prev,k]),8)
            info[k+"_follow"]=round(100*(after[k].iloc[-1]-after.at[t,k]),8)
            if latest in shared.index:
                info[k+"_gap"]=round(100*(after.at[prev,k]-after.at[latest,k]),8)
                info[k+"_revision"]=round(100*(after.at[latest,k]-early.at[latest,k]),8)
                assert abs(info[k]+info[k+"_gap"]+info[k+"_revision"]-100*(after.at[t,k]-early.at[latest,k]))<1e-7
        for end in ["5","10"]:assert abs(info["DGS"+end]-info["DFII"+end]-info["P"+end])<1e-8
        status="wide_gap" if info["prev_age"]>5 else "no_history" if len(early)<22 else "late" if info["age"]>10 else "ok"
        records.append(dict(**info,status=status))
    a=pd.DataFrame(records)
    out(a,"r1456/meetings.csv")
    out(pd.DataFrame(resets),"r1456/revisions.csv")
    rows=[]
    for k,g in a[a.status=="ok"].groupby(np.sign(a.delta)):
        for key in ["DGS5","DFII5","P5","DGS10","DFII10","P10","curve","Rcurve","Pcurve"]:
            v=g[key]
            rows.append(dict(action=k,field=key,n=len(g),years=g.meeting.dt.year.nunique(),median=v.median(),mean=v.mean(),
                  positive=v.gt(0).sum(),negative=v.lt(0).sum(),unchanged=v.eq(0).sum(),opposed=(k*v<0).sum(),
                  reversed=(v*g[key+"_follow"]<0).sum()))
    out(pd.DataFrame(rows),"r1457/moves.csv")
    print(a.groupby("status").size())
    return a
def verify(raw):
    y=nominal()
    outrows=[]
    for t,a in raw["DGS10"].items():
        b=y[(y.edition<=t)&(y.obs>=t-pd.Timedelta(days=75))&(y.obs<=t)].drop_duplicates("obs",keep="last").set_index("obs").value
        v=pd.concat([a.rename("web"),b.rename("prior")],axis=1,join="inner").dropna()
        gap=(v.web-v.prior).abs()
        outrows.append(dict(series="DGS10",edition=t,prior_cut=t,n=len(v),exact=True,changed=gap.gt(1e-10).sum(),maximum=gap.max()))
    old=pd.read_csv("r939/editions.csv",parse_dates=["cut"])
    for t,a in raw["DFII10"].items():
        z=old[old.cut<=t]
        if not len(z):continue
        ref=z.iloc[-1];p=saved(pd.Period(ref.t))
        assert hashlib.sha256(p.read_bytes()).hexdigest()==ref.sha256
        b=pd.read_csv(p,index_col=0,parse_dates=True).iloc[:,0]
        gap=(a-b).dropna().abs()
        outrows.append(dict(series="DFII10",edition=t,prior_cut=ref.cut,n=len(gap),exact=t==ref.cut,
                          changed=gap.gt(1e-10).sum(),maximum=gap.max()))
    out(pd.DataFrame(outrows),"r1458/crosscheck.csv")
def support(a):
    rows=[]
    v=a[a.status=="ok"]
    for k in ["DGS5","DFII5","P5","DGS10","DFII10","P10","curve","Rcurve","Pcurve"]:
        for s in [-1,0,1]:
            f=v[np.sign(v[k])==s]
            rows.append(dict(field=k,side=s,n=len(f),years=f.meeting.dt.year.nunique(),start=f.meeting.min(),last=f.meeting.max(),
                   changes=f.delta.ne(0).sum(),no_move=f.delta.eq(0).sum()))
    out(pd.DataFrame(rows),"r1459/support.csv")
def run():
    d,raw=archive();a=analyze(d);verify(raw);support(a)
if __name__=="__main__":run()
