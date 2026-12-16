"""OIL-PHASE-PROB 1.0. Shared release dates enter the state, never the future event count."""
from energy1616 import pd,np,out,Path,compare,macro,day,summary,store,nonoverlap
from turn422 import ridge
keys=["target","delay"]
def build():
    oil=pd.read_csv("r1611/states.csv",parse_dates=["day","low","high","first"])
    b=pd.read_csv("r1355/states.csv",parse_dates=["day","low","high","first"]).query("span==13").copy()
    b["since"]=b.day.where(b.initialized&(b.turn|~b.initialized.shift(fill_value=False))).ffill()
    b["value"]=b.signal
    m=macro();m["since"]=pd.to_datetime(m.since)
    legs={k:v for k,v in m.groupby("axis")}
    legs["B"]=b
    x=oil.pivot(index="day",columns="span",values="signal").rename(columns={4:"oil4",13:"oil13"})
    stats=[];inputs=[]
    for span,s in oil.groupby("span"):
        for delay in (0,1):
            v=s.copy()
            v["day"]=v.day+delay*day
            assert (v.day.iloc[:-1].to_numpy()<s.day.iloc[1:].to_numpy()).all()
            for code,g in legs.items():
                a=compare(v,g,span)
                a=a[(a.status=="complete")&~a.latest.isin(g.loc[~g.valid,"day"])].copy()
                a["whole"]=a.early
                for h,u in a[a.source_turn].groupby("h"):
                    stats.append(dict(span=span,delay=delay,target=code,h=h,coincident=u.same_update.sum(),coincident_turn=u.same_turn.sum(),**summary(u)))
                if span!=4 or code not in ("P","B"):continue
                z=a[a.h==180].copy()
                z["delay"]=delay
                z["publication"]=z.origin-delay*day
                z=z.join(x,on="publication").join(g.set_index("day")[["value","since"]],on="latest")
                z["age"]=np.log1p((z.origin-z.since).dt.days)
                z["stale"]=(z.origin-z.latest).dt.days
                z["conflict"]=z.phase*z.prior<0
                z["y"]=z.early.astype(int)
                assert (z.latest<=z.origin).all() and (z.since<=z.latest).all() and (z.loc[z.observed,"target_day"]>z.loc[z.observed,"origin"]).all()
                inputs.append(z)
    out(pd.DataFrame(stats),"r1617/same_day.csv")
    d=pd.concat(inputs,ignore_index=True)
    store(d,"r1618/labels.csv.gz")
    return d
def expand(g):
    a=g.sort_values("origin")
    assert a.origin.is_unique and a.through.is_monotonic_increasing
    n=np.searchsorted(a.through.values,a.origin.values,side="left")
    ix=np.flatnonzero(n>=104)
    z=a.iloc[ix].copy()
    z["n_train"]=n[ix];z["last"]=a.through.iloc[n[ix]-1].array
    assert (z["last"]<z.origin).all()
    y=a.y.to_numpy()
    state=2*a.prior.to_numpy()+a.watch.to_numpy().astype(int)
    z["history"]=[y[:n[i]].mean() for i in ix]
    def conditional(j):
        use=state[:n[j]]==state[j]
        return (1+y[:n[j]][use].sum())/(2+use.sum())
    z["stratum"]=[conditional(i) for i in ix]
    z["half"]=.5
    s=["prior","watch","age","value"]
    c=s+["current_month","stale","oil4","oil13","phase","conflict","same_update"]
    for label,cols in [("S",s),("C",c),("Sx",s+["source_turn"]),("Cx",c+["source_turn"])]:
        x=a[cols].to_numpy(float)
        assert np.isfinite(x).all()
        z[label]=np.clip([ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix],0.,1.)
    return z
def evaluate(g):
    z=g.sort_values("origin").reset_index(drop=True)
    stats=summary(z)
    sep=nonoverlap(z.assign(end=z.through+day))
    y=z.origin.dt.year;end=z.through.dt.year
    ok=(stats["n"]>=60 and stats["distinct"]>=20 and min(stats["up"],stats["down"])>=8 and
        stats["separate"]>=20 and y.nunique()>=8)
    variables=["half","history","stratum","S","Sx","C","Cx"]
    losses=z[variables].sub(z.y,axis=0).pow(2)
    result=dict(**stats,support=ok,**losses.mean().to_dict())
    i,j=np.where(z.through.values[:,None]<z.origin.values[None,:])
    for base in ("S","C"):
        delta=(losses[base]-losses[base+"x"]).to_numpy()
        pick=np.argmax(delta[i]+delta[j])
        def gain(mask):return delta[mask].sum()/losses.loc[mask,base].sum()
        effects=dict(full=gain(y.notna()),trim=gain(~np.isin(np.arange(len(z)),[i[pick],j[pick]])),split=gain(sep),
                 annual=min(gain((y>t)|(end<t)) for t in range(y.min(),end.max()+1)),pandemic=gain((end<2020)|(y>2021)))
        ok &= effects["full"]>=.01 and min(effects.values())>0 and losses[base+"x"].mean()<losses[variables[:3]].mean().min()
        result.update({base+"_"+k:v for k,v in effects.items()})
    return dict(**result,pass_screen=bool(ok))
def run():
    for n in range(1617,1623):Path("r"+str(n)).mkdir(exist_ok=True)
    d=build()
    a=pd.concat([expand(g) for _,g in d.groupby(keys)],ignore_index=True)
    store(a,"r1619/forecasts.csv.gz")
    out(a.groupby(keys+["source_turn","conflict"]).agg(n=("origin","size"),positive=("early","sum"),first=("origin","min"),
        last=("origin","max"),prob=("Cx","mean")).reset_index(),"r1620/conflict.csv")
    rows=[]
    for label,v in a.groupby(keys):
        for kind,g in [("all",v),("turn",v[v.source_turn])]:
            rows.append(dict(zip(keys,label),sample=kind,**evaluate(g)))
    m=pd.DataFrame(rows)
    out(m,"r1621/metrics.csv")
    scores=[]
    for k,g in m.groupby("target"):
        r=g[(g["sample"]=="turn")&g.delay.eq(0)].iloc[0]
        scores.append(dict(id="BRENT-TIME-"+k,asset=k,n=r.n,independent=r.separate,skill=r.C_full,simple=r.S_full,events=r.distinct,
                       pass_screen=g.pass_screen.all(),outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if g.pass_screen.all() else "REJECTED"))
    out(pd.DataFrame(scores),"r1622/scores.csv")
    print(m[["target","delay","sample","n","true_leads","distinct","separate","S_full","C_full","C_trim","Cx","history","stratum"]].round(4).to_string(index=False))
if __name__=="__main__":run()
