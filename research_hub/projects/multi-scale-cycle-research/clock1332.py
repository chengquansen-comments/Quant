"""Publication audit for all common observation endpoints. Drop from training as well as scoring."""
from financial1275 import pd,np,out,registry,snapshot
from rolling1330 import data,fit,score,groups
def run():
    x=pd.read_csv("r1274/observed.csv",parse_dates=["end"]).set_index("version")
    rows=[]
    for q in registry().query("status=='ok'").itertuples():
        if q.date not in x.index:continue
        s=snapshot(q);known=x.at[q.date,"end"];end=s.index[-1]
        rows.append(dict(origin=q.date,series=q.series,end=end,common=known,days=(end-known).days))
    c=pd.DataFrame(rows)
    assert len(c)==len(x)*5 and c.days.min()>=0
    out(c,"r1332/actual.csv")
    omit=pd.to_datetime(c[c.days>0].origin.unique())
    a=data()
    old=pd.read_csv("r1327/paths.csv",parse_dates=["origin","mature"])
    records=[];logs=[]
    for (axis,w,h),group in a.groupby(groups):
        v=group[~group.origin.isin(omit)]
        for name,d in [("all",v),("since2018",v[v.origin.dt.year>=2018])]:
            z=fit(d,axis,w,h)
            if z is None:continue
            former=old[(old.axis==axis)&(old.w==w)&(old.h==h)&(old["sample"]==name)]
            for key,part in [("any",z),("past",z[z.days<=0]),("ahead",z[z.days>0])]:
                if part.empty:continue
                q=former[former.origin.isin(part.origin)]
                assert len(q)==len(part)
                original=score(q)
                current=score(part)
                records.append(dict(axis=axis,w=w,h=h,sample=name,criterion=key,n=len(part),old=original["C_gain"],
                      revised=current["C_gain"],revised_S=current["S_gain"],pass_screen=current["pass_screen"],support=current["support"]))
            earlier=former.set_index("origin")
            s=z.set_index("origin")
            delta=s[["S","C","Sx","Cx"]]-earlier.loc[s.index,["S","C","Sx","Cx"]]
            logs.append(dict(axis=axis,w=w,h=h,sample=name,old=len(earlier),new=len(s),changed_train=s.n_train.ne(earlier.loc[s.index,"n_train"]).sum(),
                 largest=delta.abs().max().max()))
    out(pd.DataFrame(records),"r1332/refit.csv")
    out(pd.DataFrame(logs),"r1332/impact.csv")
if __name__=="__main__":run()
