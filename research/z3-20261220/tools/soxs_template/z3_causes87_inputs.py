"""Trace the effective Z3.73-20 risk and tilt components at every common close."""
from . import z3_retry85 as r85,z3_80_prepare as src
from .z3_retry85 import *
from collections import Counter
ROOT87=ROOT/'z3-causes-87_20261220'
CATS=('flat','ordinary','budget','tilt')
def reason(w,i,j,mult,trend):
    if w[i,j]==0:return (0,[0.,0.,0.],False)
    if not i or w[i,j]>=w[i-1,j]-1e-12:return (1,[0.,0.,0.],False)
    full=np.log(w[i-1,j]/w[i,j])
    b=np.log(mult[i-1]/mult[i]);t=np.log((1+trend[i-1,j])/(1+trend[i,j]))
    logs=[float(full-b-t),float(b),float(t)]
    return (1+int(np.argmax(logs)),logs,sum(u>1e-12 for u in logs)>1)
def run():
    ROOT87.mkdir(exist_ok=True)
    verify()
    z.pool.shared.old.verified(r85.OUT)
    pre=read_json(old.SOURCE/'plans.json')
    dates=pre['dates'];raw=read_json(src.s.shared.SOURCE/'ledger.json')
    marks=read_json(d.inp.PANEL);signals=read_json(src.qa.src.align.SIGNAL)
    early=read_json(src.s.OLD);tail=read_json(src.s.TAIL)['scenario'];extra=read_json(src.DUAL/'complete.json')
    clock=x.PH.F.schedule(dates[0],dates[-1]);table=g.tiers()
    prior=read_json(r85.OUT/'ledger.json')['cuts'][LABEL]
    out={}
    for cost,book in read_json(src.s.RUN/'ledger.json').items():
        plan=g.p.intentions(book,cost,early[cost],tail[cost])
        state,frames=src.off.build_frames(cost,book,raw[cost],plan,marks,signals[cost],clock)
        frames.extend(e['frame'] for e in extra[cost])
        trend=[];mult=[];weights=[]
        for frame in frames:
            trend.append(state['tilt'])
            y=src.off.advance(state,frame,table,x.Z1.FEES[cost])
            mult.append(y['budget']);weights.append(y['target'])
        assert [frame['day'] for frame in frames]==dates
        trend=np.array(trend);w=np.array(pre['plans'][cost]['20'][0])
        np.testing.assert_allclose(w,weights,rtol=0,atol=1e-10)
        causes=[[reason(w,i,j,mult,trend) for j in range(4)] for i in range(len(w))]
        groups={};rows=prior[cost]
        for i,j,age,flat,lower,q,filled,anchor,miss,quotes in rows:
            cat,logs,mix=causes[i][j]
            assert (cat==0)==flat
            labels=[CATS[cat]]
            if flat:labels.append('allflat' if w[i,:4].sum()==0 else 'oneflat')
            if mix:labels.append('mixed')
            if not lower and not flat:labels.append('drift')
            if not flat and lower and cat==1:labels.append('othercut')
            for label in labels:groups.setdefault(label,[]).append((i,j,miss,q*anchor))
        support={}
        for label,items in groups.items():
            ids=sorted(set(i for i,*_ in items))
            support[label]=dict(n=len(items),miss=sum(a[2] for a in items),starts=[dates[i] for idx,i in enumerate(ids) if not idx or i-ids[idx-1]>5],years=dict(Counter(dates[i][:4] for i,*_ in items)),by_asset=dict(Counter(BUCKETS[2*j+1] for i,j,*_ in items)),amount=sum(a[-1] for a in items))
            print(cost,label,len(items),support[label]['miss'],len(support[label]['starts']),support[label]['years'],flush=True)
        out[cost]=dict(support=support,causes=causes,budget=mult,tilt=trend.tolist())
    atomic_write(ROOT87/'factors.json',canonical(out))
if __name__=='__main__':run()
