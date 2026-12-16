"""WEEKLY-LABOR 1.0. Distinct publication dates, only same-version changes in adjacent windows."""
from claims1422 import root,pd,out,parse,hashlib,codes,Path
from turn422 import np
def books():
    x=pd.read_csv("r1422/registry.csv")
    calendar=pd.read_csv("r1422/calendar.csv",parse_dates=["day"])
    data={}
    for k in codes:
        values={}
        for item in x[x.series==k].to_dict("records"):
            b=(root/item["file"]).read_bytes()
            assert hashlib.sha256(b).hexdigest()==item["sha256"]
            z=parse(b,item)
            for col in z:
                t=pd.to_datetime(col.split("_")[-1],format="%Y%m%d")
                assert t not in values
                values[t]=z[col].dropna()
        assert sorted(values)==calendar[calendar.series==k].day.tolist()
        data[k]=values
    return data
def measures(s,e):
    grid=pd.date_range(end=e,periods=17,freq="W-SAT")
    a=s.reindex(grid)
    if not a.notna().all():return None
    values=a.to_numpy()
    last=values[-4:].mean()
    return dict(level=values[-1],mean=last,near=100*np.log(last/values[-8:-4].mean()),
             quarter=100*np.log(last/values[:4].mean()),weekly=100*np.log(values[-1]/values[-2]))
def publication(data):
    rows=[];history=[]
    for k,by in data.items():
        cal=sorted(by)
        prior=None
        for i,t in enumerate(cal):
            x=by[t];e=x.index[-1];v=measures(x,e)
            old=by[prior].index[-1] if prior is not None else None
            info=dict(axis=k,day=t,week=e,days=(t-e).days,weekday=t.dayofweek,previous=prior,previous_week=old,
                       calendar_gap=(t-prior).days if prior is not None else None,
                       added=(e-old).days//7 if old is not None else None,points=len(x),complete=v is not None)
            if prior is not None and old in x.index:
                delta=x[e]-by[prior][old]
                revision=x[old]-by[prior][old]
                update=x[e]-x[old]
                assert abs(delta-revision-update)<1e-10
                info.update(apparent=delta,revision=revision,move=update,opposite=int(delta*update<0))
            rows.append(dict(**info,**(v or {})))
            prior=t
            if v is None:continue
            for lag in [1,4,13,26]:
                if i+lag>=len(cal):continue
                u=cal[i+lag];s=by[u];w=measures(s,e)
                if w is None:continue
                history.append(dict(axis=k,day=t,week=e,later=u,lag=lag,actual=(s.index[-1]-e).days//7,
                    level_change=s[e]-x[e],revised=w["near"],original=v["near"],diff=w["near"]-v["near"],
                    opposite=(w["near"]*v["near"]<0),nonpositive_switch=((w["near"]>0)!=(v["near"]>0)),
                    quarter_opposite=(w["quarter"]*v["quarter"]<0)))
    a=pd.DataFrame(rows);d=pd.DataFrame(history)
    out(a,"r1423/issues.csv")
    out(a.groupby(["axis","weekday","days","added"],dropna=False).size().rename("n").reset_index(),"r1423/support.csv")
    out(d,".local/insurance1422/edits.csv")
    out(d.groupby(["axis","lag"]).agg(n=("day","size"),changes=("level_change",lambda a:a.ne(0).sum()),
        near=("opposite","sum"),positive=("nonpositive_switch","sum"),quarter=("quarter_opposite","sum"),
        median=("diff",lambda a:a.abs().median()),max_abs=("diff",lambda a:a.abs().max())).reset_index(),"r1424/revisions.csv")
    return a
def align(data):
    dates=sorted(set().union(*[set(v) for v in data.values()]))
    seen={};rows=[]
    for day in dates:
        item=dict(day=day)
        for name,series in data.items():
            item[name+"_update"]=day in series
            if day in series:seen[name]=day
        if len(seen)<2:continue
        for name,d in seen.items():
            series=data[name][d]
            item[name+"_date"]=d
            item[name+"_last"]=series.index[-1]
            item[name+"_age"]=(day-series.index[-1]).days
        e=min(item["ICSA_last"],item["CCSA_last"])
        item["same_day"]=item["ICSA_update"] and item["CCSA_update"]
        item["end"]=e
        item["gap"]=(item["ICSA_last"]-item["CCSA_last"]).days//7
        valid=True
        for name,d in seen.items():
            series=data[name][d]
            for prefix,t in [("current",series.index[-1]),("common",e)]:
                a=measures(series,t)
                if a is None:valid=False;continue
                for key,v in a.items():item[name+"_"+prefix+"_"+key]=v
        rows.append(dict(**item,valid=valid))
    v=pd.DataFrame(rows)
    out(v,"r1424/panel.csv")
    return v
def signals(p):
    rows=[]
    for clock in ["current","common"]:
        for key in ["near","quarter"]:
            prior=None;prev=0
            for _,r in p.iterrows():
                if not r["valid"] or not r["same_day"]:continue
                i=r["ICSA_"+clock+"_"+key]
                c=r["CCSA_"+clock+"_"+key]
                alert=int(i>0 and c>0)-int(i<0 and c<0)
                regular=prior is not None and (r["end"]-prior).days==7
                confirmed=regular and alert!=0 and prev==alert
                rows.append(dict(clock=clock,window=key,day=r["day"],end=r["end"],initial=i,continuing=c,
                    aligned=alert,regular=regular,started=alert!=0 and not confirmed,confirmed=confirmed))
                prior=r["end"];prev=alert
    d=pd.DataFrame(rows)
    out(d,"r1425/directions.csv")
    return d
def run():
    data=books();a=publication(data);p=align(data);v=signals(p)
    print(a.groupby("axis").days.describe(),p.groupby(["same_day","gap"]).size())
    out(v.groupby(["clock","window","aligned"]).agg(n=("day","size"),first=("started","sum"),
        confirmed=("confirmed","sum"),years=("day",lambda a:a.dt.year.nunique())).reset_index(),"r1426/support.csv")
    late=a.groupby("axis").tail(1)
    out(late,"r1427/latest.csv")
if __name__=="__main__":run()
