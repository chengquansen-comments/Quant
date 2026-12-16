"""BRENT-TURN 1.0. First real-time reversal from dated vintages, without imputing economic start times."""
from vintages1602 import pd,np,Path,out,sources
from lead1357 import compare,macro,store
from eurofx1510 import nonoverlap
day=pd.Timedelta(days=1)
def phases():
    a=sources()
    rows=[]
    for span in [4,13]:
        previous=None;phase=prior=0
        for t,v in a.items():
            end=v.index.max()
            start=v.index[v.index<=end-span*7*day][-1]
            lag=0 if previous is None else (t-previous).days
            if lag>10:prior=0
            value=100*np.log(v.iloc[-1]/v.loc[start])
            s=int(np.sign(value))
            old=phase
            if s and prior==s:phase=s
            flip=phase*old<0
            rows.append(dict(axis="O",span=span,day=t,start=start,end=end,signal=value,sign=s,
                   phase=phase,turn=flip,warning=phase*s<0,gap=lag>10,initialized=phase!=0,valid=True,
                   first=previous if flip else pd.NaT,low=last if flip else pd.NaT,high=last if flip else pd.NaT,
                   full=begin if flip else pd.NaT))
            prior=s;previous=t;last=end;begin=start
    x=pd.DataFrame(rows)
    out(x,"r1611/states.csv")
    out(x.groupby(["span","sign"]).agg(n=("day","size"),turns=("turn","sum"),warnings=("warning","sum"),gaps=("gap","sum")).reset_index(),"r1611/sides.csv")
    return x
def links():
    x=phases()
    c=pd.read_csv("r1355/states.csv",parse_dates=["day","first","low","high"]).query("span==13")
    m=macro()
    legs={k:g.copy() for k,g in m.groupby("axis")}
    legs["B"]=c
    a=[];b=[]
    for span,z in x.groupby("span"):
        for key,g in legs.items():
            for src,tgt,bag in [(z,g,a),(g[g.day>=z.day.min()],z,b)]:
                v=compare(src,tgt,span)
                invalid=v.latest.isin(tgt.loc[~tgt.valid,"day"])
                v.loc[invalid,"status"]="invalid_start"
                v.loc[v.same_update,"status"]="same_day"
                if bag is b:
                    v["full_start"]=v.target_day.map(z.set_index("day").full)
                    v["whole"]=v.observed&(v.origin<v.full_start)
                else:v["whole"]=v.early
                bag.append(v)
    ans=[]
    for n,rows in [(1612,a),(1613,b)]:
        v=pd.concat(rows,ignore_index=True)
        v["type"]=np.select([v.source_turn,v.warning],["turn","warning"],default="ordinary")
        that=["span","target","source","h","type","status"]
        out(v.groupby(that).size().reset_index(name="n"),f"r{n}/coverage.csv")
        v=v[v.status=="complete"].copy()
        store(v[v.type!="ordinary"],f"r{n}/events.csv.gz")
        ans.append(v)
    return ans
keys=["span","source","target","h"]
def summary(g):
    hits=g[g.early]
    return dict(n=len(g),announced=g.observed.sum(),true_leads=len(hits),distinct=hits.target_day.nunique(),
                whole=g.whole.sum(),distinct_whole=g.loc[g.whole,"target_day"].nunique(),
                up=hits.loc[hits.target_side>0,"target_day"].nunique(),down=hits.loc[hits.target_side<0,"target_day"].nunique(),
                aligned=(hits.target_side==hits.side).sum(),opposite_initial=(hits.prior*hits.side<0).sum(),
                forced=(hits.target_side==-hits.prior).sum(),median_to_news=g.announcement_days.median(),
                median_to_start=hits.economic_days.median(),separate=nonoverlap(g.assign(end=g.through+day)).sum())
def controls(g):
    c=g[g.type=="ordinary"]
    pool=c.origin.to_numpy(dtype="datetime64[D]")
    for r in g[g.type=="turn"].itertuples():
        days=(pool-np.datetime64(r.origin.date())).astype(int)
        eligible=c.prior.eq(r.prior)&c.watch.eq(r.watch)&c.current_month.eq(r.current_month)&(np.abs(days)>=28)&(np.abs(days)<=1095)
        picks=np.flatnonzero(eligible)
        use=picks[np.lexsort((days[picks],np.abs(days[picks])))[:4]]
        group=c.iloc[use]
        valid=len(group)>=2
        yield dict(origin=r.origin,prior=r.prior,watch=r.watch,current_month=r.current_month,lead=r.early,
                   target_day=r.target_day,valid=valid,n=len(group),rate=group.early.mean() if valid else np.nan,
                   days="|".join(group.origin.dt.strftime("%Y-%m-%d")))
def run():
    for n in range(1611,1617):Path("r"+str(n)).mkdir(exist_ok=True)
    a,b=links()
    d=pd.concat([a,b],ignore_index=True)
    d["common"]=d.groupby(["span","source","target","origin"]).h.transform("size").eq(4)
    groups=keys+["type"]
    rows=[]
    for sample,v in [("all",d),("common",d[d.common])]:
        for name,g in v.groupby(groups):
            rows.append(dict(zip(groups,name),sample=sample,**summary(g)))
    s=pd.DataFrame(rows)
    out(s,"r1614/support.csv")
    pairs=pd.DataFrame([dict(zip(keys,name),**u) for name,g in a.groupby(keys) for u in controls(g)])
    out(pairs,"r1615/pairs.csv")
    z=pairs[pairs.valid].copy()
    z["delta"]=z.lead.astype(int)-z.rate
    m=z.groupby(keys).agg(paired=("lead","size"),hit=("lead","mean"),ordinary=("rate","mean"),gap=("delta","mean")).reset_index()
    v=s.query("sample=='all' & type=='turn'").merge(m,on=keys,how="left",validate="one_to_one")
    v["support"]=(v.distinct>=20)&(v.up>=8)&(v.down>=8)
    out(v,"r1616/turns.csv")
    print(v.query("span==13 & h==180")[["source","target","n","announced","true_leads","distinct","distinct_whole","gap"]].round(3).to_string(index=False))
    print(v[v.support][keys].to_string(index=False))
if __name__=="__main__":run()
