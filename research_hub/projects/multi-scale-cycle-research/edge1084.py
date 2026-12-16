"""Calendar-boundary diagnostic. Distinguish the start of a month from its later report."""
from control1078 import pd,np,out,border
labels=["d85","d90","d95","d100","plus3","end3","m1","m3","m6","m12"]
def timelines():
    d=pd.read_csv("r1073/states.csv",parse_dates=["day","since","low","high","first"])
    d=d[d.credit==2]
    rows=[]
    for s,t in [("I","P"),("P","I")]:
        source=d[d.axis.eq(s)&d.active&d.initialized]
        target=d[d.axis.eq(t)].set_index("day").sort_index()
        gaps=target[~target.valid].index
        turns=target[target.turn]
        for e in source.itertuples():
            i=e.day;month=i.to_period("M")
            z=target.index.searchsorted(i,side="right")-1
            if z<0 or not target.iloc[z].initialized:continue
            current=target.iloc[z]
            pos=turns.index.searchsorted(i,side="right")
            date=turns.index[pos] if pos<len(turns) else None
            onset=turns.iloc[pos].low if date is not None else None
            next_gap=gaps[gaps>i].min()
            if date is not None and pd.notna(next_gap) and date>=next_gap:
                date=onset=None
            if date is not None:
                assert date.to_period("M")==onset.to_period("M")+2
            for name in labels:
                if name.startswith("d"):end=i+pd.Timedelta(days=int(name[1:]))
                elif name=="plus3":end=i+pd.DateOffset(months=3)
                elif name=="end3":end=(month+3).end_time.normalize()
                else:end=(month+int(name[1:])+2).end_time.normalize()
                covered=end<=target.index[-1] and (pd.isna(next_gap) or end<next_gap)
                announced=bool(covered and date is not None and date<=end)
                early=announced and i<onset
                if name.startswith("m") and early:assert month<onset.to_period("M")<=month+int(name[1:])
                rows.append(dict(source=s,target=t,origin=i,stage=name,limit=end,source_turn=e.turn,side=e.phase,
                     target_state=current.phase,known=target.index[z].to_period("M")==month,age=(i-current.since).days,
                     valid=covered,reported=announced,early=early,target_date=date if announced else None,
                     target_side=int(turns.iloc[pos].phase) if announced else None,first_month=onset if announced else None,
                     before_month=(onset-i).days if announced else None,gap=(date-i).days if announced else None,
                     month_to_report=(date-onset).days if announced else None))
    a=pd.DataFrame(rows)
    ref=pd.read_csv("r1075/transitions.csv",parse_dates=["origin"]).query("credit==2 and h==90 and source in ['I','P'] and target in ['I','P']")
    check=a[(a.stage=="d90")&a.source_turn].merge(ref,on=["source","target","origin"],validate="one_to_one")
    assert len(check)==len(ref) and (check.early_x==check.early_y).all()
    out(a[a.source_turn&(a.stage=="d90")],"r1079/dates.csv")
    x=a[a.source_turn].copy()
    out(x,"r1080/windows.csv")
    return a
def match(a):
    previous=pd.read_csv("r1077/pairs.csv",parse_dates=["origin"]).query("credit==2 and h==90 and n>=3")
    saved={(v.source,v.origin):[pd.Timestamp(t) for t in v.controls.split("|")] for v in previous.itertuples()
                 if v.source in ["I","P"] and v.target in ["I","P"]}
    rows=[]
    for (s,stage),g in a[a.valid].groupby(["source","stage"]):
        other=g[~g.source_turn].set_index("origin",drop=False)
        for v in g[g.source_turn].itertuples():
            usable=other[(other.limit+pd.Timedelta(days=31)<v.origin)&(other.side==v.side)&(other.target_state==v.target_state)]
            for method in ["fixed","age","release"]:
                if method=="fixed":
                    pick=saved.get((s,v.origin),[])
                    if not all(t in other.index for t in pick):pick=[]
                    current=bool(pick and max(other.loc[pick].limit)+pd.Timedelta(days=31)<v.origin)
                else:
                    pool=usable[usable.known==v.known] if method=="release" else usable
                    dates=sorted(pool.index,key=lambda t:(abs(other.at[t,"age"]-v.age),-t.value))[:5]
                    pick=[]
                    for u in dates:
                        if all(u>=other.at[r,"limit"] or other.at[u,"limit"]<=r for r in pick):pick.append(u)
                    current=True
                ok=len(pick)>=3
                b=other.loc[pick] if ok else None
                rows.append(dict(method=method,source=s,target=v.target,stage=stage,origin=v.origin,limit=v.limit,
                    side=v.side,known=v.known,n=len(pick),matured=current,early=v.early,reported=v.reported,target_date=v.target_date,
                    early_base=b.early.mean() if ok else None,report_base=b.reported.mean() if ok else None,
                    controls="|".join(t.strftime("%Y-%m-%d") for t in pick)))
    f=pd.DataFrame(rows)
    out(f,"r1081/matches.csv")
    return f[f.n>=3]
def summary(a):
    rows=[]
    short=labels[:7]
    for (s,method),x in a.groupby(["source","method"]):
        common=set.intersection(*[set(x[x.stage==k].origin) for k in short])
        for stage,v in x.groupby("stage"):
            sel={"all":v,"rise":v[v.side==1],"fall":v[v.side==-1],
                "past":v[v.limit<border],"recent":v[v.origin>=border],
                "clean":v[(v.origin.dt.year>2021)|(v.limit.dt.year<2020)]}
            if stage in short:sel["same"]=v[v.origin.isin(common)]
            for name,z in sel.items():
                rows.append(dict(source=s,method=method,stage=stage,slice=name,n=len(z),known=z.known.sum(),early=z.early.sum(),
                   reported=z.reported.sum(),distinct=z[z.early].target_date.nunique(),rate=z.early.mean(),
                   base=z.early_base.mean(),compare=z.report_base.mean(),matured=z.matured.sum()))
    r=pd.DataFrame(rows)
    out(r[r.source=="I"],"r1082/industry.csv")
    out(r[r.source=="P"],"r1083/prices.csv")
    out(r[(r["slice"]=="same")&(r.method=="fixed")],"r1084/common.csv")
    print(len(a),len(r))
if __name__=="__main__":summary(match(timelines()))
