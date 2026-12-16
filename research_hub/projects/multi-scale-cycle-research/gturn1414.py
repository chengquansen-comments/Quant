"""GDP-NOW-TURN 1.0. Strict calendar comparison in both directions, no use of later truth in alert selection."""
from gturn1411 import gdp,pd,np,out
from lead1357 import macro
from predict956 import nonoverlap
def clock():
    q=gdp()
    g=q[q.speed.notna()].copy()
    g["day"]=g.edition;g["phase"]=g.speed;g["initialized"]=g.speed.ne(0);g["valid"]=True
    g["axis"]="GDP"
    b=pd.read_csv("r1355/states.csv",parse_dates=["day","low"]).query("span==13")
    a=macro()
    source=pd.concat([a,b],ignore_index=True)
    cols=["day","phase","turn","initialized","valid","axis","low"]
    v=pd.read_csv("r1410/alerts.csv",parse_dates=["day","end","reported"])
    s=v[(v.target=="turn")&v.indicator].copy()
    paths=pd.read_csv("r1409/decisions.csv",parse_dates=["day"]).query("target=='turn' & alert")
    s=s.merge(paths[["quarter","day","direction"]],on=["quarter","day"],validate="many_to_one")
    return g[cols],source[cols],s
def pairs(events,target,source,label,minimum):
    rows=[];key=target.axis.iloc[0]
    target=target.sort_values("day")
    assert target.day.is_unique
    t=target.day.max()
    for d,side in events:
        if d<minimum:continue
        old=target[target.day<=d]
        if old.empty:continue
        prev=old.iloc[-1]
        for h in [90,180,365]:
            end=d+pd.Timedelta(days=h)
            future=target[(target.day>d)&(target.day<=end)]
            why="complete"
            if not prev.initialized:why="no_state"
            elif end>t:why="censored"
            elif not future.valid.all():why="gap"
            found=future[future.turn]
            row=dict(source=source,target=key,method=label,origin=d,side=side,h=h,end=end,current=prev.phase,
                   prior=prev.day,age=(d-prev.day).days,simultaneous=(d==prev.day),status=why)
            if why=="complete" and not found.empty:
                q=found.iloc[0]
                row.update(seen=True,early=d<q.low,low=q.low,confirmation=q.day,direction=q.phase,
                     announcement=(q.day-d).days,economic=(q.low-d).days)
            else:row.update(seen=False,early=False)
            rows.append(row)
    return pd.DataFrame(rows)
def run():
    g,a,s=clock()
    lower=pd.Timestamp("2016-05-17")
    f=[];r=[]
    for axis,v in a.groupby("axis"):
        sources=v[v.turn&v.valid&v.initialized]
        r.append(pairs(list(zip(sources.day,sources.phase)),g,axis,"confirmed",lower))
        for name,p in s.groupby("method"):
            f.append(pairs(list(zip(p.day,p.direction)),v,"GDPNow",name,lower))
        p=g[g.turn&g.low.ge(pd.Timestamp("2016-04-01"))]
        f.append(pairs(list(zip(p.day,p.phase)),v,"GDP","confirmed",lower))
    forward=pd.concat(f,ignore_index=True);reverse=pd.concat(r,ignore_index=True)
    out(forward,"r1412/forward.csv")
    out(reverse,"r1413/reverse.csv")
    x=pd.concat([forward,reverse],ignore_index=True)
    rows=[]
    for k,q in x.groupby(["source","method","target","h"]):
        z=q[q.status=="complete"].sort_values("origin")
        v=z[z.early]
        events=v.drop_duplicates("confirmation")
        rows.append(dict(zip(["source","method","target","h"],k),all=len(q),n=len(z),unavailable=len(q)-len(z),
              split=nonoverlap(z.assign(end=z.end+pd.Timedelta(days=1))).sum(),confirmed=z.seen.sum(),early=len(v),
              unique=len(events),up=events.direction.gt(0).sum(),down=events.direction.lt(0).sum(),same=v.side.eq(v.direction).sum(),
              median_lead=v.economic.median() if len(v) else None))
    summary=pd.DataFrame(rows)
    out(summary,"r1414/order.csv")
    print(summary.query("h==180 & method in ['first','confirmed']").to_string(index=False))
if __name__=="__main__":run()
