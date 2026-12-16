"""EA-HOUSING-FIXATION 1.0. Initial rate fixation, not remaining loan tenor."""
from head1750 import pd,np,Path,root,hashlib,clean,re,out
def pages():
    items=pd.read_csv("r1750/inputs.csv")
    phrases={"up to one year":"short","over one and up to five":"middle","over five and up to ten":"medium","over ten years":"long"}
    values=[]
    for r in items.itertuples():
        f=root/r.file
        assert hashlib.sha256(f.read_bytes()).hexdigest()==r.sha256
        raw=f.read_text(encoding="utf8")
        v=clean(raw[raw.index("<main"):raw.index("</main>")]).lower()
        start=v.index("house purchase with a floating")
        u=v[start:]
        segment=u.split("consumption")[0]
        labels=sorted((segment.index(k),s) for k,s in phrases.items() if k in segment)
        quotes=[float(n) for n in re.findall(r"(-?\d+\.\d+)%",segment)]
        if r.period=="2021-02":
            assert "consumption stayed almost constant" in u and "respectively" in u.split("consumption")[1][:110]
            quotes.append(float(re.findall(r"(\d+\.\d+)%",u.split("consumption")[1])[0]))
        assert len(quotes)==len(labels) and labels[0][1]=="short",(r.period,labels,quotes)
        d={k:val for (_,k),val in zip(labels,quotes)}
        assert ("long" not in d)==(r.period in ["2020-04","2020-05"])
        values.append(dict(period=r.period,day=r.day,short=d["short"],long=d.get("long",np.nan),
                      order="/".join(k for _,k in labels)))
    return pd.DataFrame(values)
def panel():
    d=pages()
    out(d,"r1764/web.csv")
    a=pd.read_csv("r1763/reports.csv").rename(columns={"catalog":"day"})
    z=pd.concat([a[d.columns[:4]],d[d.columns[:4]]],ignore_index=True)
    assert z.period.tolist()==pd.period_range("2003-11","2026-10",freq="M").astype(str).tolist()
    z.day=pd.to_datetime(z.day)
    assert z.day.is_monotonic_increasing and z.day.is_unique
    z["slope"]=(100*(z.long-z.short)).round(4)
    for k in ["short","long"]:z[k+"_move"]=(z[k].diff()*100).round(4)
    out(z,"r1764/combined.csv")
    return z
def compare(z):
    p=pd.read_csv("r1500/policy.csv",parse_dates=["decision"])
    jumps=p[p.turn].copy();jumps["next"]=jumps.decision.shift(-1)
    outcomes=[];before=[]
    for ix,r in jumps[jumps.decision>=z.day.min()].iterrows():
        t=r.decision
        anchor=t.to_period("M")
        initial=z[z.period==str(anchor)].iloc[0]
        old=z[z.day<=t].iloc[-1]
        for k in ["short","long"]:
            sign=r.direction
            available=z[z.day<=t]
            before.append(dict(decision=t,side=sign,asset=k,known=old.period,known_day=old.day,observed=old[k],
                prior_one=old[k+"_move"],prior_three=100*(old[k]-available.iloc[-4][k]),first_report=initial.day))
            for h in [1,3,6,12]:
                end=str(anchor+h)
                y=z[(z.period>str(anchor))&(z.period<=end)]
                status="complete"
                if len(y)<h:status="pending"
                elif pd.notna(r.next) and r.next<=y.day.iloc[-1]:status="next_episode"
                elif pd.isna(initial[k]) or pd.isna(old[k]) or y[k].isna().any():status="gap"
                info=dict(decision=t,side=sign,asset=k,h=h,month=end,status=status,next_decision=r.next)
                if status=="complete":
                    u=y.iloc[-1]
                    pos=(y[k+"_move"]*sign>0)
                    second=pos&pos.shift(fill_value=False)
                    info.update(reported=u.day,from_public=(u[k]-old[k])*100,from_month=(u[k]-initial[k])*100,
                        aligned=(u[k]-initial[k])*sign*100,first=y.day[pos].min(),two=y.day[second].min(),
                        first_days=(y.day[pos].min()-t).days,two_days=(y.day[second].min()-t).days)
                outcomes.append(info)
    d=pd.DataFrame(outcomes)
    out(d,"r1765/dates.csv");out(pd.DataFrame(before),"r1766/prior.csv")
    keys=["decision","side","h"]
    a=d[d.asset=="short"].merge(d[d.asset=="long"],on=keys,validate="one_to_one",suffixes=("_short","_long"))
    for field in ["aligned_short","aligned_long","from_public_short","from_public_long"]:
        assert (a[field].dropna()-a[field].dropna().round()).abs().max()<1.e-8
    a["more"]=(a.aligned_short-a.aligned_long).round()
    a["more_public"]=((a.from_public_short-a.from_public_long)*a.side).round()
    out(a,"r1767/pairs.csv")
    stats=[]
    for (direction,h),g in a[a.more.notna()].groupby(["side","h"]):
        stats.append(dict(direction=direction,h=h,n=len(g),short=g.aligned_short.median(),long=g.aligned_long.median(),
            diff=g.more.median(),greater=(g.more>0).sum(),before=(g.more_public>0).sum()))
    out(pd.DataFrame(stats),"r1767/summary.csv")
    print(a.pivot(index="decision",columns="h",values="more").to_string())
if __name__=="__main__":
    for n in range(1764,1768):Path("r"+str(n)).mkdir(exist_ok=True)
    compare(panel())
