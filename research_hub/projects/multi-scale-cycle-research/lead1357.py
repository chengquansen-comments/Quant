"""WEEKLY-TO-MACRO 1.0. Archive calendar only. No revised inputs or overlapping event votes."""
from turn422 import pd,np,out,Path
from reprice1293 import store
horizons=[30,90,180,365]
axes=list("IPMC")
def build():
    x=pd.read_csv("r1334/inputs.csv",parse_dates=["version","end"]).sort_values("version")
    assert x.status.eq("ok").all()
    rows=[]
    for span in [4,13]:
        state=prior=0;prev=last=None
        for _,v in x.iterrows():
            raw=v["credit"+str(span)]
            s=int(np.sign(raw))
            gap=last is not None and (v.end-last).days!=7
            if gap:prior=0
            before=state
            if s and prior==s:state=s
            flip=state*before<0;warning=state*s<0
            if flip:assert (v.end-last).days==7
            rows.append(dict(day=v.version,axis="B",span=span,end=v.end,signal=raw,sign=s,phase=state,turn=flip,
                 warning=warning,gap=gap,initialized=bool(state),valid=True,first=prev if flip else pd.NaT,
                 low=last-pd.Timedelta(days=6) if flip else pd.NaT,high=last if flip else pd.NaT))
            last=v.end;prev=v.version;prior=s
    d=pd.DataFrame(rows)
    out(d,"r1355/states.csv")
    out(d.groupby(["span","phase"]).agg(n=("day","size"),turn=("turn","sum"),warning=("warning","sum"),gap=("gap","sum")).reset_index(),"r1355/support.csv")
    return d
def macro():
    a=pd.read_csv("r1073/states.csv",parse_dates=["day","low","high","first"]).query("credit==2").copy()
    a["warning"]=a.sign*a.phase<0
    return a
def compare(s,v,span):
    v=v.sort_values("day");t=pd.DatetimeIndex(v.day)
    assert t.is_unique and s.day.is_unique
    target=v.axis.iloc[0];source=s.axis.iloc[0]
    turns=v[v.turn].reset_index(drop=True)
    times=pd.DatetimeIndex(turns.day)
    gaps=pd.DatetimeIndex(v[~v.valid].day)
    rows=[]
    for q in s[s.initialized&s.valid].itertuples():
        date=q.day
        pos=t.searchsorted(date,side="right")-1
        if pos<0:continue
        step=v.iloc[pos]
        nxt=times.searchsorted(date,side="right")
        j=gaps.searchsorted(date,side="right")
        gap=gaps[j] if j<len(gaps) else pd.NaT
        e=turns.iloc[nxt] if nxt<len(turns) else None
        for h in horizons:
            end=date+pd.Timedelta(days=h)
            state="complete"
            if not step.initialized:state="uninitialized"
            elif gap<=end:state="gap"
            elif end>t[-1]:state="censored"
            seen=bool(e is not None and e.day<=end and state=="complete")
            item=dict(span=span,source=source,target=target,origin=date,h=h,through=end,source_turn=q.turn,
                warning=q.warning,phase=q.phase,side=q.sign if q.warning else q.phase,prior=step.phase,watch=step.warning,
                current_month=step.day.to_period("M")==date.to_period("M"),same_update=step.day==date,
                same_turn=step.day==date and step.turn,latest=step.day,status=state,observed=seen,
                early=bool(seen and date<e.low))
            if seen:
                item.update(target_day=e.day,first=e["first"],low=e.low,high=e.high,target_side=e.phase,
                       announcement_days=(e.day-date).days,economic_days=(e.low-date).days)
            rows.append(item)
    return pd.DataFrame(rows)
def run():
    x=build();d=macro();forward=[];reverse=[]
    for span,z in x.groupby("span"):
        for k,g in d.groupby("axis"):
            forward.append(compare(z,g,span))
            reverse.append(compare(g[g.day>=z.day.min()],z,span))
    for folder,a in [(1356,forward),(1357,reverse)]:
        f=pd.concat(a,ignore_index=True)
        assert (f.early<=f.observed).all() and (f[f.early].economic_days>0).all()
        store(f,f"r{folder}/pairs.csv.gz")
        out(f.groupby(["span","source","target","h","status"]).agg(n=("origin","size"),turn=("source_turn","sum"),
          warnings=("warning","sum"),same=("same_turn","sum")).reset_index(),f"r{folder}/coverage.csv")
        print(folder,len(f))
if __name__=="__main__":run()
