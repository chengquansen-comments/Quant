"""FOUR-RELEASE-CLOCK 1.0. Availability day and economic reference interval are separate."""
from macro1055 import history,pd,np,out
from itertools import groupby
axes=["I","P","M","C"]
start=pd.Timestamp("2017-01-01")
def raw():
    cpi=pd.read_csv("r156/releases.csv").query("name=='cpi' and verified").set_index("period").day
    ip=pd.read_csv("g17dates1060.csv",index_col=0).actual
    items=[]
    for k,name in [("I","ipt"),("P","pcpi")]:
        x=history(name)
        for u in pd.period_range("2016-12","2026-09",freq="M"):
            t=u+1
            when=ip.get(str(t)) if k=="I" else cpi.get(str(u))
            if k=="I" and t==pd.Period("2025-12"):when="2025-12-23"
            date=pd.Timestamp(when) if pd.notna(when) else t.end_time.normalize()
            assert date.to_period("M")==t
            valid=pd.notna(when)
            m=x[t].reindex(pd.period_range(u-(3 if k=="I" else 6),u,freq="M"))
            valid &= m.notna().all()
            value=m[u]-m[u-3] if k=="I" else m[u]-2*m[u-3]+m[u-6]
            items.append(dict(axis=k,day=date,unit=str(u),begin=u.start_time,finish=u.end_time.normalize(),valid=bool(valid),
                         source="released" if pd.notna(when) else "missing",value=value if valid else None))
    policy=pd.read_csv("r976/clock.csv",parse_dates=["date"]).query("event=='FOMC'").set_index("date").v1
    extra=pd.read_csv("r690/actions.csv",parse_dates=["date"]).query("unscheduled==1").set_index("date").delta*100
    all_actions=pd.concat([policy,extra]).sort_index()
    assert all_actions.index.is_unique
    for day,v in all_actions.items():
        items.append(dict(axis="M",day=day,unit=day.strftime("%Y-%m-%d"),begin=day,finish=day,valid=True,
             source="unscheduled" if day in extra.index else "scheduled",value=v))
    bank=pd.read_csv("r1004/vintages.csv").query("usable").set_index("quarter")
    dates=pd.read_csv("r1003/calendar.csv").set_index("quarter").reported
    for q,v in bank.iterrows():
        t=pd.Period(q)
        date=pd.Timestamp(dates[q]).normalize()
        assert date.to_period("Q")==t
        items.append(dict(axis="C",day=date,unit=q,begin=(t-1).start_time,finish=t.start_time.to_period("M").end_time.normalize(),
                         valid=True,source="survey",value=v.supply))
    d=pd.DataFrame(items).sort_values(["axis","day"])
    assert not d.duplicated(["axis","day"]).any()
    return d
def PHASE(d,credit):
    rows=[]
    for k,g in d.groupby("axis"):
        state=last=0
        prior=None
        for e in g.itertuples(index=False):
            before=state
            count=1 if k=="M" else credit if k=="C" else 2
            s=int(np.sign(e.value)) if e.valid else 0
            if not e.valid:
                state=last=0
            else:
                if s and (count==1 or last==s):state=s
                last=s
            turn=before*state<0
            row=dict(e._asdict(),credit=credit,sign=s,prior=before,phase=state,turn=turn,
                    active=e.day>=start,initialized=bool(state))
            if turn:
                first=e if count==1 else prior
                assert first.valid and first.day<=e.day and np.sign(first.value)==state
                row.update(first=first.day,low=first.begin,high=first.finish)
            prior=e
            rows.append(row)
    return pd.DataFrame(rows)
def run():
    d=raw()
    x=pd.concat([PHASE(d,lag) for lag in [2,1]],ignore_index=True)
    out(x,"r1066/states.csv")
    live=x[x.active]
    out(live[live.turn],"r1066/turns.csv")
    out(live.groupby(["credit","axis"]).agg(reports=("valid","sum"),initialized=("initialized","sum"),
             turns=("turn","sum"),earliest=("day","min"),last=("day","max")).reset_index(),"r1066/counts.csv")
    print(live[live.turn].groupby(["credit","axis","phase"]).size())
if __name__=="__main__":run()
