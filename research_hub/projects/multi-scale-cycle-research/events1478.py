"""Day and event windows are different measurements. Only overlap dates count."""
from events1475 import pd,np,out,sign,compare,rates
def run():
    v=pd.read_csv("r1473/phases.csv",parse_dates=["meeting"])
    a=pd.read_csv("r1456/meetings.csv",parse_dates=["meeting"])
    raw=a[a.status.eq("ok")]
    z=raw[["meeting"]+rates].melt(id_vars=["meeting"],var_name="item",value_name="daily")
    x=v.merge(z,on=["meeting","item"],validate="one_to_one")
    x["opposite"]=(sign(x.daily)*sign(x.whole))<0
    x["same"]=(sign(x.daily)*sign(x.whole))>0
    x["difference"]=x.daily-x.whole
    x["zero"]=sign(x.daily).eq(0)|sign(x.whole).eq(0)
    assert (x[["opposite","same","zero"]].sum(axis=1)==1).all()
    out(x,"r1476/same_days.csv")
    rows=[];contrasts=[]
    for k,d in x.groupby("item"):
        cases=[("all",d),("press",d[d.press]),("statement_only",d[~d.press]),("before2020",d[d.meeting.dt.year<2020]),
               ("since2020",d[d.meeting.dt.year>=2020]),("action",d[d.target.ne(0)]),("unchanged",d[d.target.eq(0)])]
        for name,q in cases:
            diff=q.difference.abs()
            trim=~q.index.isin(diff.nlargest(2).index)
            rows.append(dict(item=k,group=name,**compare(q,"whole","daily"),
               mean_abs=diff.mean(),trim=diff[trim].mean(),opposed_after_trim=q.opposite[trim].sum(),
               max_day=q.loc[diff.idxmax(),"meeting"],rank=q[["whole","daily"]].rank().corr().iloc[0,1]))
            for window in ["opening","whole","daily"]:
                contrasts.append(dict(item=k,group=name,window=window,**compare(q,"target",window)))
    out(pd.DataFrame(rows),"r1477/windows.csv")
    out(pd.DataFrame(contrasts),"r1478/policy.csv")
    print(len(x),x.groupby("item").opposite.sum().to_dict())
if __name__=="__main__":run()
