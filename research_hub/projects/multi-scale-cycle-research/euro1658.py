"""EA-FOUR-CLOCKS 1.0. Separate release order from the start of the first reversing observation."""
from euro1654 import pd,np,out,Path
from predict956 import nonoverlap
day=pd.Timedelta(days=1)
axes=["I","P","M","C"]
horizons=[30,90,180,365]
def sources(x):
    dates=x[x.turn].copy()
    dates["mode"]="full"
    flash=pd.read_csv("r1642/main.csv",parse_dates=["flash_day"])
    # Keep every real-time call, even if it would later fail.
    f=flash[flash.quick==1].copy()
    v=pd.DataFrame(dict(axis="P",period=f.period,day=f.flash_day,phase=-f.prior,mode="flash",
                        low=(pd.PeriodIndex(f.period,freq="M")-1).start_time))
    return pd.concat([dates,v],ignore_index=True)
def pairs(x):
    rows=[]
    for r in sources(x).itertuples():
        t=r.day
        for k in axes:
            if k==r.axis:continue
            a=x[x.axis==k]
            current=a[a.day<=t]
            after=a[a.day>t]
            next_turn=after[after.turn]
            for h in horizons:
                end=t+h*day
                info=dict(source=r.axis,mode=r.mode,period=r.period,origin=t,source_start=r.low,sign=r.phase,
                          target=k,h=h,through=end,observed=False,early=False,whole=False)
                status="complete"
                if not len(current) or not current.initialized.iloc[-1]:status="uninitialized"
                elif (after[~after.valid].day<=end).any():status="gap"
                elif end>a.day.max():status="censored"
                info["status"]=status
                if status=="complete":
                    info.update(same_day=current.day.iloc[-1]==t,prior=current.phase.iloc[-1])
                    if len(next_turn) and next_turn.day.iloc[0]<=end:
                        y=next_turn.iloc[0]
                        info.update(observed=True,early=t<y.low,whole=t<y.whole,confirmation=y.day,first=y["first"],start=y.low,
                               target_phase=y.phase,announcement_lead=(y.day-t).days,economic_lead=(y.low-t).days,
                               initial_order=(y.low-r.low).days,news_order=(y.day-t).days)
                rows.append(info)
    d=pd.DataFrame(rows)
    assert (d.whole<=d.early).all() and (d.early<=d.observed).all()
    assert d.loc[d.observed,"confirmation"].gt(d.loc[d.observed,"origin"]).all()
    out(d,"r1655/pairs.csv")
    return d
def counts(v):
    e=v[v.early]
    a=v[v.observed]
    return dict(n=len(v),observed=len(a),early=len(e),distinct=e.confirmation.nunique(),
                up=e[e.target_phase>0].confirmation.nunique(),down=e[e.target_phase<0].confirmation.nunique(),
                whole=v.whole.sum(),whole_distinct=v[v.whole].confirmation.nunique(),
                no_longer_early=(a.initial_order<=0).sum(),underway=((a.initial_order>0)&~a.early).sum(),
                median_to_confirm=a.announcement_lead.median(),median_true=e.economic_lead.median(),
                independent=nonoverlap(v.assign(end=v.through+day)).sum())
def run():
    for n in range(1655,1659):Path("r"+str(n)).mkdir(exist_ok=True)
    x=pd.read_csv("r1654/states.csv",parse_dates=["day","first","low","whole"])
    d=pairs(x)
    v=d[d.status=="complete"].copy()
    v["common"]=v.groupby(["mode","origin","source","target"]).h.transform("size")==4
    rows=[]
    cols=["mode","source","target","h"]
    for sample,g in [("all",v),("common",v[v.common])]:
        for name,z in g.groupby(cols):rows.append(dict(zip(cols,name),sample=sample,**counts(z)))
    table=pd.DataFrame(rows)
    out(table,"r1656/leads.csv")
    a=v[v.source=="P"].copy()
    k=["period","target","h"]
    f=a[a["mode"]=="flash"].merge(a[a["mode"]=="full"],on=k,suffixes=("_fast","_full"),validate="one_to_one")
    f["same_event"]=f.confirmation_fast.eq(f.confirmation_full)&f.observed_fast
    f["saved"]=(f.origin_full-f.origin_fast).dt.days
    f["earlier_only"]=f.early_fast&~f.early_full
    f["later_only"]=~f.early_fast&f.early_full
    out(f[k+["origin_fast","origin_full","early_fast","early_full","confirmation_fast","confirmation_full",
        "same_event","saved","earlier_only","later_only"]],"r1657/dates.csv")
    out(f.groupby(["target","h"]).agg(n=("period","size"),early_fast=("early_fast","sum"),early_full=("early_full","sum"),
        fast_only=("earlier_only","sum"),full_only=("later_only","sum"),both_same=("same_event","sum"),
        saved=("saved","median")).reset_index(),"r1657/comparison.csv")
    c=table[table["sample"]=="all"].copy()
    c["supported"]=(c.distinct>=20)&(c.up>=8)&(c.down>=8)
    out(c,"r1658/support.csv")
    print(table.query("sample=='common' & mode=='full' & h==180")[["source","target","n","observed","early","distinct","whole","no_longer_early","underway"]].to_string(index=False))
    print(len(c),c.supported.sum())
if __name__=="__main__":run()
