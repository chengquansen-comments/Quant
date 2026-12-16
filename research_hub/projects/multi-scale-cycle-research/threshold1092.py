"""BEFORE-CONFIRMATION 1.0. Counterfactual break-even change is known at the preceding release."""
from clock1066 import history,pd,np,out
def panels():
    a=pd.read_csv("r1073/states.csv",parse_dates=["day"]).query("credit==2")
    c=pd.read_csv("r1089/paired.csv",parse_dates=["day"])
    core=c[["unit","day","value_core","phase_core","turn_core","sign_core","valid_core"]].copy()
    core.columns=[k.split("_")[0] for k in core.columns]
    core["axis"]="K"
    fields=list(core.columns)
    state=pd.concat([a[a.axis.isin(["I","P"])][fields],core],ignore_index=True)
    values=[]
    for axis,k in [("I","ipt"),("P","pcpi"),("K","pcpix")]:
        x=history(k)
        g=state[state.axis==axis].sort_values("day").copy()
        age=0;pool=[]
        def barrier(s,t):
            return (s[t-2] if axis=="I" else 2*s[t-2]-s[t-5])-s[t]
        for row in g.itertuples():
            u=pd.Period(row.unit);v=u+1
            if row.valid:
                assert row.phase in [-1,0,1] and np.sign(row.value)==row.sign
                m=x[v]
                pool.append(m[u]-m[u-1])
            if not row.phase:
                age=0
                continue
            age=1 if row.turn or not age else age+1
            assert row.valid
            if v<pd.Period("1998-12"):continue
            watch=row.phase*row.sign<0
            threshold=barrier(m,u)
            past=np.asarray(pool[-60:])
            recent=np.median(past[-12:]) if len(past)>=12 else np.nan
            prior=-(row.phase)
            def cross(a):return (a-threshold)*prior>0
            props=dict(axis=axis,period=u,origin=row.day,phase=row.phase,age=age,logage=np.log1p(age),
                 reading=row.value,amplitude=abs(row.value),watch=watch,cut=threshold,known_history=len(past),
                 mechanical=float(cross(past).mean()) if len(past)==60 else np.nan,zero=int(cross(0.)),
                 median=int(cross(recent)) if np.isfinite(recent) else np.nan,
                 momentum=m[u]-2*m[u-3]+m[u-6] if m.loc[u-6:u].notna().all() else np.nan)
            for j,other in enumerate(sorted(set(["P","K","I"])-{axis})):
                eligible=state[(state.axis==other)&(state.day<=row.day)]
                if len(eligible):
                    latest=eligible.iloc[-1]
                    props["other"+str(j)]=other
                    props["other_day"+str(j)]=latest.day
                    props["value"+str(j)]=latest.value if latest.valid else np.nan
                    props["phase"+str(j)]=latest.phase if latest.phase else np.nan
            follow=g[g.unit==str(u+1)]
            if len(follow) and follow.valid.iloc[0]:
                nxt=follow.iloc[0]
                assert nxt.day>row.day and not (nxt.turn and not watch)
                new=x[v+1]
                change=new[u+1]-new[u];updated=barrier(new,u)
                assert abs(change-updated-nxt.value)<1e-8
                assert bool(nxt.turn)==bool(watch and (change-updated)*prior>0)
                props.update(mature=nxt.day,gap=(nxt.day-row.day).days,y=int(nxt.turn),observed=change,
                             new_cut=updated,revision=updated-threshold,flip=int(cross(change)!=((change-updated)*prior>0)))
            values.append(props)
    return pd.DataFrame(values)
def run():
    a=panels()
    out(a,"r1091/origins.csv")
    rows=[]
    for k,g in a.groupby("axis"):
        for width in [0,.1,.25]:
            for side in [1,-1]:
                v=g[(g.reading*side>width)&g.watch]
                rows.append(dict(axis=k,width=width,side=side,n=len(v),confirmed=v.y.sum(),mature=v.y.count(),
                     years=v.origin.dt.year.nunique()))
    out(pd.DataFrame(rows),"r1091/support.csv")
    z=a[a.watch&a.y.notna()]
    out(z.groupby("axis").agg(n=("origin","size"),turn=("y","sum"),flips=("flip","sum"),revision=("revision",lambda s:s.abs().mean()),
        gap=("gap","median"),median_cut=("cut","median"),minimum=("cut","min"),maximum=("cut","max")).reset_index(),"r1092/revisions.csv")
    print(z.groupby("axis").size())
if __name__=="__main__":run()
