"""EA-FOUR-CLOCKS 1.1. Common release cutoffs and conservative sign identification."""
from euro1654 import state,pd,np,out,Path
from fx1216 import rates
day=pd.Timedelta(days=1)
def boundary():
    u=pd.read_csv("r1652/production.csv",parse_dates=["day"])
    x=pd.read_csv("r1654/states.csv",parse_dates=["day","low"]).query("axis=='I'")
    states={(0,0)}
    rows=[]
    for r in u.itertuples():
        if np.isnan(r.lower):signs=(0,)
        elif r.lower>0:signs=(1,)
        elif r.upper<0:signs=(-1,)
        else:signs=(-1,0,1)
        new=set();turns=set()
        for last,phase in states:
            for s in signs:
                p=s if s and s==last else phase
                new.add((s,p))
                turns.add(p if p*phase<0 else 0)
        rows.append(dict(period=r.period,day=r.day,possible_up=1 in turns,possible_down=-1 in turns,
                 definite=0 not in turns and len(turns)==1,states=len(new)))
        states=new
    v=x[["day","turn","phase"]].merge(pd.DataFrame(rows),on="day",validate="one_to_one")
    assert (v.definite<=v.turn).all()
    out(v,"r1662/uncertainty.csv")
    variants={"reported":x}
    for k,move in [("minus",-.049),("plus",.049)]:
        b=u.copy()
        b["value"]=100*np.log1p((b.rate+move)/100).rolling(3).sum()
        variants[k]=state("I",b)
        v[k]=variants[k].turn.to_numpy()
        v[k+"_phase"]=variants[k].phase.to_numpy()
        assert (v.loc[v.definite,k]&v.loc[v.definite,k+"_phase"].eq(v.loc[v.definite,"phase"])).all()
    out(v,"r1663/uniform.csv")
    return variants
def pairs(z,events):
    dates=rates().index
    rows=[]
    for r in z.itertuples():
        for clock,origin in [("flash",r.origin_fast),("full",r.origin_full)]:
            fixing=dates[dates.searchsorted(origin,side="right")]
            candidates=events[(events.axis==r.target)&(events.day>origin)]
            for rule,end in [("rolling",origin+day*r.h),("common",r.origin_fast+day*r.h)]:
                y=candidates[candidates.day<=end]
                hit=len(y)>0
                t=y.day.iloc[0] if hit else pd.NaT
                start=y.low.iloc[0] if hit else pd.NaT
                early=hit and origin<start
                if rule=="rolling" and r.target!="I":
                    assert early==(r.early_fast if clock=="flash" else r.early_full)
                rows.append(dict(period=r.period,clock=clock,rule=rule,target=r.target,h=r.h,origin=origin,
                     fixing=fixing,cutoff=end,confirmed=t,start=start,observed=hit,early=early,
                     week=hit and origin+7*day<=start,usable=hit and fixing<start,lead=(start-origin).days))
    return pd.DataFrame(rows)
def group(x):
    return x.groupby(["target","h","clock","rule"]).agg(n=("period","size"),observed=("observed","sum"),
         early=("early","sum"),week=("week","sum"),first_quote=("usable","sum")).reset_index()
def run():
    for n in range(1659,1665):Path("r"+str(n)).mkdir(exist_ok=True)
    z=pd.read_csv("r1657/dates.csv",parse_dates=["origin_fast","origin_full","confirmation_fast","confirmation_full"])
    e=pd.read_csv("r1654/turns.csv",parse_dates=["day","low"]).sort_values("day")
    x=pairs(z,e)
    q=z[z.earlier_only|z.later_only].copy()
    q["reason"]=np.select([q.same_event,q.confirmation_fast.le(q.origin_full),q.confirmation_full.gt(q.origin_fast+q.h*day)],
                 ["economic_boundary","intervening_turn","rolling_end"],default="other")
    out(q,"r1659/changes.csv")
    out(group(x),"r1660/buffers.csv")
    out(x[x.early&~x.usable],"r1661/late.csv")
    items=[]
    for k,v in boundary().items():
        d=pairs(z[z.target=="I"],v[v.turn])
        if k=="reported":
            expected=x[x.target=="I"]
            assert np.array_equal(d.early.to_numpy(),expected.early.to_numpy())
        items.append(group(d).assign(variant=k))
    s=pd.concat(items)
    out(s,"r1664/summary.csv")
    print(s[s.h==180].to_string(index=False))
if __name__=="__main__":run()
