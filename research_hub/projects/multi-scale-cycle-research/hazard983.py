"""QUARTER-LEAD-HAZARD 1.0. One first event can generate many overlapping positive labels."""
from quantity743 import pd,np,out,all_clocks,names,product
terms=[1,2,4,8]
ids=["sector","lag","band"]
def panel():
    p=all_clocks()
    labels=[];features=[];counts=[]
    for key,z in p.items():
        sector,lag,band=key
        meta=dict(zip(ids,key))
        parts={k:v.set_index("q") for k,v in z.groupby("k")}
        for k,d in parts.items():
            for sign in [-1,1]:
                q=d[d.turn&d.phase.eq(sign)]
                counts.append(dict(**meta,target=k,sign=sign,events=len(q),first=q.index.min(),last=q.index.max(),years=q.index.year.nunique()))
        grid=parts["I"].index
        assert all(g.index.equals(grid) for g in parts.values())
        for i,q in enumerate(grid):
            if not all(s.valid.iloc[i] and s.phase.iloc[i]!=0 for s in parts.values()):continue
            f=dict(**meta,origin=q)
            for k,d in parts.items():
                v=d.reading.iloc[i];phase=d.phase.iloc[i]
                f.update({k:v,k+"phase":phase,k+"aligned":v*phase,k+"age":np.log(d.age.iloc[i])})
            features.append(f)
            for k,d in parts.items():
                phase=d.phase.iloc[i]
                assert phase!=0
                for h,mode in product(terms,["report","early"]):
                    need=h+(lag+1 if mode=="early" else 0)
                    if i+need>=len(grid):continue
                    future=d.iloc[i+1:i+need+1]
                    if not future.valid.all():continue
                    pos=np.flatnonzero(future.turn.values)
                    event=first=None;delta=None
                    if len(pos):
                        event=future.index[pos[0]]
                        first=event-lag-1
                        assert future.phase.iloc[pos[0]]==-phase
                        delta=first.ordinal-q.ordinal
                    hit=bool(event is not None and (mode=="report" or 1<=delta<=h))
                    labels.append(dict(**meta,target=k,h=h,mode=mode,origin=q,mature=q+need,
                            phase=phase,report=event,economic=first,lead=delta,y=int(hit)))
    v=pd.DataFrame(labels);x=pd.DataFrame(features)
    out(pd.DataFrame(counts),"r982/events.csv")
    out(x,"r982/origins.csv");out(v,"r983/labels.csv")
    assert not x.duplicated(ids+["origin"]).any()
    def distinct(g):
        last=None;n=0
        for t in g.origin:
            if last is None or t>=last:
                n+=1;last=t+g.h.iloc[0]
        return n
    inventory=[]
    for key,g in v.groupby(ids+["target","h","mode"]):
        observed=g[g.y==1]
        inventory.append(dict(zip(ids+["target","h","mode"],key),n=len(g),positive=len(observed),
                     events=observed.report.nunique(),separate=distinct(g),past=(g.lead<0).sum(),same=(g.lead==0).sum()))
    out(pd.DataFrame(inventory),"r983/support.csv")
    print(len(v),len(x))
if __name__=="__main__":panel()
