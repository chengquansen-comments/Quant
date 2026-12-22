"""Causal labels retained for the life of a positive target, including unfilled attempts."""
from .z3_priorityflip import *
from . import z3_priorityflip as core,z3_v18_inputs as feed18
import itertools
SNAPSHOT=feed18.FROZEN/'states.json'
NAMES0=('dip','break','reopen','btc','other')
def labels(ds,w):
    rows=read_json(SNAPSHOT)['rows']
    assert [v['day'] for v in rows]==ds
    live=[None]*4;table=[]
    for i,(d,row) in enumerate(zip(ds,rows)):
        for j,sym in enumerate(SYMS[:4]):
            if w[i,j]<=1e-12:live[j]=None
            elif live[j] is None:
                hi=row['high'].get(sym,{})
                if i:assert len(hi)==4,(d,sym)
                flat=bool(i and np.all(w[i-1,:4]<=1e-12))
                live[j]=dict(birth=i,day=d,cut=row['cut'],regime=row['regime'],high=hi,restore=flat,btc=j==0,low=row['regime'] in ('floor','deep'))
        table.append(live.copy())
    return table
def classify(v,h=20,mode='primary'):
    if mode=='restore' and v['restore']:return 2
    if v['btc']:return 3
    if v['low']:return 0
    if v['high'].get(str(h),-1)>0:return 1
    return 2 if v['restore'] else 4
def cover(ds,p0):
    out={}
    for c,(w,y) in p0.items():
        table=labels(ds,w)
        for lab in ('pre','post'):
            births=[q for i,row in enumerate(table[:-1]) if (ds[i]<HYPE)==(lab=='pre') for q in row if q and q['birth']==i]
            counts={}
            for h in (5,10,20,30):
                for j,n in enumerate(NAMES0):
                    dates=[q['birth'] for q in births if classify(q,h)==j]
                    counts[n+str(h)]=dict(legs=len(dates),days=len(set(dates)),groups=sum(not k or t-dates[k-1]>5 for k,t in enumerate(dates)),years=dict(Counter(ds[l][:4] for l in dates)))
            for tag,condition in [('restoreAll',lambda v:v['restore']),('btcFromOther',lambda v:v['btc'] and not v['restore']),('dipReopen',lambda v:v['low'] and v['restore']),('allHigh',lambda v:v['high'].get('20',0)>0)]:
                counts[tag]=sum(condition(v) for v in births)
            out[c+'/'+lab]=counts
    return out
if __name__=='__main__':
    for k,w0 in cover(*paths()).items():
        print(k,{s0:[v['legs'],v['groups']] if isinstance(v,dict) else v for s0,v in w0.items() if s0.endswith('20') or s0.startswith('break') or not isinstance(v,dict)})
