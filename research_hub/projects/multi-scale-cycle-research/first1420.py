"""FIRST-ALERT-BASES 1.0. Paired forecasts at one dated decision per quarter and horizon."""
from gturn1411 import gdp,pd,np,out
from expect429 import survey
def build():
    actual=gdp()
    v=pd.read_csv("r1409/decisions.csv",parse_dates=["day","available"])
    spf=survey()
    paths=[];warnings=[]
    for (q,k),d in v.groupby(["quarter","target"]):
        t=pd.Period(q)
        previous=actual.loc[t-1]
        end=t.end_time.normalize()
        s0=d.day.min()
        if k!="negative":s0=max(s0,previous.edition)
        stages=dict(first=s0,month2=(t.asfreq("M","start")+1).end_time.normalize(),end=end,
                  plus10=end+pd.Timedelta(days=10),plus20=end+pd.Timedelta(days=20))
        def evaluate(value):
            if pd.isna(value):return np.nan
            if k=="negative":return int(value<0)
            if k=="slower":return int(value<previous.annualized)
            return int((value-previous.annualized)*previous.speed<0)
        for key,day in stages.items():
            for delay in [0,1]:
                origin=day+pd.Timedelta(days=delay) if key=="first" else day
                cutoff=origin-pd.Timedelta(days=delay)
                info=dict(quarter=q,target=k,stage=key,delay=delay,origin=origin,cutoff=cutoff)
                a=d[d.day<=cutoff]
                if origin>pd.Timestamp("2026-12-15"):reason="not_yet"
                elif a.empty:reason="no_estimate"
                elif k!="negative" and previous.edition>cutoff:reason="no_reference"
                elif t not in actual.index:reason="pending"
                elif actual.at[t,"edition"]<=origin:reason="released"
                else:reason="ok"
                if reason!="ok":
                    warnings.append(dict(**info,reason=reason));continue
                y=evaluate(actual.at[t,"annualized"])
                hist=actual[actual.edition<cutoff].annualized
                assert len(hist)>=8
                row=dict(**info,y=y,release=actual.at[t,"edition"],reference_date=previous.edition,
                   reference=previous.annualized if previous.edition<=cutoff else None,last=a.day.iloc[-1],
                   n=len(a),has_two=len(a)>=2,has_week=(a.day.max()-a.day.min()).days>=7)
                row.update(mean=evaluate(hist.mean()),median=evaluate(hist.median()),prior_spf=evaluate(spf.at[t-1,"gnext"]),
                             current_spf=evaluate(spf.at[t,"gnow"]) if cutoff>=end and t in spf.index else np.nan)
                if k=="turn":row["always"]=1
                flags=a.alert.astype(bool)
                recent=a[a.day>a.loc[~flags,"day"].max()] if (~flags).any() else a
                row.update(ever=int(flags.any()),live=int(flags.iloc[-1]),pair=int(len(recent)>=2),
                         week=int(len(recent)>=2 and (recent.day.max()-recent.day.min()).days>=7))
                assert row["week"]<=row["pair"]<=row["live"]<=row["ever"]
                assert evaluate(a.estimate.iloc[-1])==row["live"]
                paths.append(row)
    d=pd.DataFrame(paths)
    out(d,"r1415/origins.csv")
    out(pd.DataFrame(warnings),"r1415/gaps.csv")
    return d
def run():
    d=build()
    stats=[];withdraw=[];matched=[];availability=[]
    keys=["target","stage","delay"]
    for k,g in d.groupby(keys):
        info=dict(zip(keys,k))
        y=g.y.eq(1)
        withdrawn=g.ever.gt(g.live)
        withdraw.append(dict(**info,n=len(g),withdrawn=withdrawn.sum(),were_real=(withdrawn&y).sum(),false_removed=(withdrawn&~y).sum(),
             lost_at_pair=(g.live.gt(g.pair)&y).sum(),false_removed_at_pair=(g.live.gt(g.pair)&~y).sum()))
        availability.append(dict(**info,n=len(g),two=g.has_two.sum(),week=g.has_week.sum(),
             same_reference=g.reference_date.eq(g.cutoff).sum(),first_known=g.origin.min(),last_known=g.origin.max()))
        for model in ["ever","live","pair","week","mean","median","prior_spf","current_spf","always"]:
            z=g[g[model].notna()]
            if z.empty:continue
            p=z[model].eq(1);v=z.y.eq(1)
            stats.append(dict(**info,model=model,n=len(z),events=v.sum(),hit=(p&v).sum(),
               false=(p&~v).sum(),miss=(~p&v).sum(),correct=p.eq(v).sum(),accuracy=p.eq(v).mean(),
               balanced=.5*(p[v].mean()+(~p[~v]).mean()) if v.any() and (~v).any() else None))
            if model=="live":continue
            good=z.live.eq(z.y)
            matched.append(dict(**info,ref=model,n=len(z),only_live=(good&p.ne(v)).sum(),
               only_ref=(~good&p.eq(v)).sum(),both=(good&p.eq(v)).sum(),neither=(~good&p.ne(v)).sum()))
    z=pd.DataFrame(stats)
    out(z[z.delay.eq(0)],"r1416/directions.csv")
    out(pd.DataFrame(matched),"r1417/paired.csv")
    out(pd.DataFrame(withdraw),"r1418/withdrawals.csv")
    out(z[z.delay.eq(1)],"r1419/delay.csv")
    out(pd.DataFrame(availability),"r1420/coverage.csv")
    current=z[z.delay.eq(0)&z.target.eq("turn")]
    assert current[current.stage.eq("end")&current.model.eq("live")].n.iloc[0]<=42
    print(current.pivot(index="stage",columns="model",values="correct").to_string())
if __name__=="__main__":run()
