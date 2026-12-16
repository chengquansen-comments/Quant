"""FOUR-RELEASE-LONG 1.0. No synthetic monthly release times."""
from clock1066 import PHASE,pd,np,out,history
def extra():
    dates=pd.read_csv("cpi1072.csv",parse_dates=["day"])
    late=pd.read_csv("r156/releases.csv",parse_dates=["day"]).query("name=='cpi' and verified")
    assert dates.period.tolist()==pd.period_range("1998-11","2016-12",freq="M").astype(str).tolist()
    assert (dates.day.dt.to_period("M")==pd.PeriodIndex(dates.period,freq="M")+1).all()
    assert dates.day.iloc[-1]==late[late.period=="2016-12"].day.iloc[0]
    for r in dates.itertuples():
        assert r.day.strftime("%m%d%Y") in r.url or r.day.strftime("%m%d%y") in r.url
    dates["month"]=dates.day.dt.to_period("M")
    dates["age"]=(dates.day-dates.month.dt.start_time).dt.days+1
    out(dates,"r1072/dated.csv")
    cpi=dates.set_index("period").day
    ip=pd.read_csv("g17dates1060.csv",index_col=0).actual
    rows=[]
    for k,name,length,first in [("I","ipt",3,"1997-11"),("P","pcpi",6,"1998-11")]:
        f=history(name)
        for q in pd.period_range(first,"2016-11",freq="M"):
            v=q+1
            t=pd.Timestamp(ip[str(v)] if k=="I" else cpi[str(q)])
            levels=f[v].reindex(pd.period_range(q-length,q,freq="M"))
            valid=levels.notna().all()
            a=levels.iloc[-1]-levels.iloc[-4]
            if k=="P":a-=levels.iloc[-4]-levels.iloc[-7]
            rows.append(dict(axis=k,day=t,unit=str(q),begin=q.start_time,finish=q.end_time.normalize(),
               valid=valid,source="released",value=a if valid else np.nan))
    # Do not treat nonadjacent 2004Q2 and Q4 as two consecutive surveys.
    rows.append(dict(axis="C",day=pd.Timestamp("2004-09-30"),unit="2004Q3",begin=pd.NaT,finish=pd.NaT,
                   valid=False,source="missing",value=np.nan))
    return pd.DataFrame(rows)
def run():
    ref=pd.read_csv("r1066/states.csv",parse_dates=["day","begin","finish"])
    new=extra()
    base=ref[ref.credit==2][new.columns]
    z=pd.concat([base,new],ignore_index=True).sort_values(["axis","day"])
    assert not z.duplicated(["axis","day"]).any()
    x=pd.concat([PHASE(z,c) for c in [2,1]],ignore_index=True)
    x["active"]=x.day>=pd.Timestamp("1998-12-01")
    x["since"]=x.groupby(["credit","axis"]).day.transform(lambda y:y.where(x.loc[y.index,"turn"]|
        (x.loc[y.index,"phase"].ne(0)&x.loc[y.index,"prior"].eq(0))).ffill())
    x["age"]=(x.day-x.since).dt.days.where(x.phase!=0)
    assert x[x.initialized].age.notna().all()
    out(x,"r1073/states.csv")
    z=x[x.active&x.turn].copy()
    out(z,"r1073/events.csv")
    comp=ref[ref.active].merge(x,on=["day","axis","credit"],validate="one_to_one",suffixes=("_short","_long"))
    assert len(comp)==ref.active.sum()
    comp["mismatch"]=comp.turn_short!=comp.turn_long
    comp["reset"]=comp.phase_short!=comp.phase_long
    out(comp[comp.mismatch|comp.reset][["day","axis","credit","phase_short","phase_long","turn_short","turn_long"]],"r1074/differences.csv")
    out(comp.groupby(["axis","credit"]).agg(n=("unit_short","size"),old=("turn_short","sum"),new=("turn_long","sum"),
                  turn_change=("mismatch","sum"),state_change=("reset","sum")).reset_index(),"r1074/comparison.csv")
    print(z.groupby(["axis","credit"]).size())
if __name__=="__main__":run()
