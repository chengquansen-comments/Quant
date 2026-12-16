"""ASYNC-CYCLE-INFORMATION 1.0. Archive clock in New York local dates."""
from clock1066 import pd,np,out,axes
from pathlib import Path
from itertools import product
rates={"I":62,"P":62,"M":100,"C":135}
first=pd.Timestamp("2004-05-01")
last=pd.Timestamp("2026-08-03")
def run():
    a=pd.read_csv("r1073/states.csv",parse_dates=["day"]).query("credit==2").sort_values("day")
    a=a[a.day<=last]
    b=pd.read_csv("r1004/vintages.csv",index_col="quarter").demand
    payments=pd.read_csv("r690/actions.csv",parse_dates=["date"]).set_index("date").midpoint.sort_index()
    prior={};output=[];omissions=[];dates=[]
    for date,today in a.groupby("day"):
        updated=prior.copy()
        assert today.axis.is_unique
        for item in today.itertuples():
            k=item.axis
            if not item.valid:
                updated.pop(k,None)
                continue
            v=item.value if k!="M" else payments.loc[:date].iloc[-1]
            assert np.isfinite(v)
            extra=b[item.unit] if k=="C" else item.value if k=="M" else 0.
            assert np.isfinite(extra)
            updated[k]=(date,v,extra,item.phase)
        if date>=first and today.valid.any():
            flags=set(today[today.valid].axis)
            announced="".join(sorted(flags))
            dates.append(dict(date=date,which=announced))
            missing=[k for k in axes if k not in prior or k not in updated]
            if missing:
                omissions.append(dict(date=date,reason="gap",axes="".join(missing)))
            else:
                stale=[k for k in axes if (date-prior[k][0]).days>rates[k]]
                if stale:omissions.append(dict(date=date,reason="stale",axes="".join(stale)))
                else:
                    row=dict(date=date,which=announced,simultaneous=len(flags)>1)
                    for k in axes:
                        t,z,q,_=prior[k]
                        t1,z1,q1,phase=updated[k]
                        assert t<date and t1<=date and (t1==date)==(k in flags)
                        row["asof"+k]=t;row["age"+k]=(date-t).days;row["old"+k]=z;row["new"+k]=z1
                        row["flag"+k]=int(k in flags);row["diff"+k]=round(z1-z,10)
                        row["phase"+k]=phase
                        if k=="C":
                            row.update(oldDemand=q,newDemand=q1,diffDemand=round(q1-q,10))
                        if k=="M":
                            assert abs(100*(z1-z)-(q1 if k in flags else 0))<1.e-8
                            row.update(previous_action=q,latest_action=q1)
                    output.append(row)
        prior=updated
    z=pd.DataFrame(output)
    assert z.notna().all().all() and z.date.is_unique and z.date.is_monotonic_increasing
    out(pd.DataFrame(dates),"r1128/dates.csv")
    out(pd.DataFrame(omissions),"r1128/omitted.csv")
    out(z,"r1128/panel.csv")
    out(z.groupby("which").agg(n=("date","size"),first=("date","min"),last=("date","max")).reset_index(),"r1129/combos.csv")
    out(z.groupby(["phase"+k for k in axes]).agg(n=("date","size"),first=("date","min"),last=("date","max")).reset_index(),"r1129/states.csv")
    rows=[]
    for k in axes:
        v=z[z["flag"+k]==1]
        rows.append(dict(axis=k,n=len(v),co=v.simultaneous.sum(),days=v["age"+k].median(),
           higher=(v["diff"+k]>0).sum(),lower=(v["diff"+k]<0).sum(),flat=(v["diff"+k]==0).sum()))
    out(pd.DataFrame(rows),"r1129/distribution.csv")
    print(len(z),len(dates),len(omissions))
if __name__=="__main__":run()
