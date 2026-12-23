"""Observe V18 exits at 08:00 using the reference ledger, without simulating new orders."""
from .z3_v35_replay_r2 import *
from . import z3_v35_replay_r2 as base35
def budget(held,request,px,eq,flat,table):
    # Reserve additions as if filled first. Do not give credit for an unfilled exit.
    exit_mask=np.r_[flat[:4] & (held[:4]>0) & (request[:4]<0),[False]*3]
    if not np.any(exit_mask):return (0.,0.,0.,0.)
    before=held.copy()
    before[:4]+=np.maximum(request[:4],0.)*px[:4]/eq
    after=before.copy();after[exit_mask]=0.
    used,residual=g.stress(np.array([before,after]),g.SEVERE,eq,table)
    amount=max(0.,used-residual)
    free=max(0.,.85-used)
    score=amount/max(1e-12,amount+free)
    return tuple(float(n) for n in (used,amount,free,score))
def collect():
    src=inspect.getsource(base35.compiler)
    src=src.replace('if full:classes.append([category,i,submit,stop])','if full:classes.append([i,submit,stop,bool(flat[j]),not any(common[:4]),budget(held,request,px,eq,flat,TABLE)])')
    ns=dict(vars(base35));exec(src,ns)
    fn=ns['compiler']('normal')
    ds,plans=paths();market=tape();marks=read_json(feed35.INPUT)['rows']
    mt,deadline=base35.clock(market,marks,[B]*len(ds),False)
    fn.__globals__.update(budget=budget,policies=[B]*len(ds),vols=compute(market,ds),deadlines=deadline,marks=marks,proxy=False)
    old=read_json(base35.ROOT18/'ledger.json')['paths'][B]
    out={}
    for c,(w,v) in plans.items():
        st,b=fn(mt,ds,w,v,x.Z1.FEES[c],REF,seed=SIZE,fixed=True,full=True)
        np.testing.assert_allclose(b['nav'],old[c]['nav'],rtol=1e-11)
        rows=[]
        for o,cl in zip(b['orders'],b['classes'],strict=True):
            i,m,stop,flat,empty,vals=cl
            if not flat or o[4]>=0:continue
            j=o[2];a=market[0];entry=a[m,j,0]
            move=1-a[stop-1,j,3]/entry if stop-m==1440 else None
            rows.append(dict(i=i,day=ds[i],j=j,allflat=empty,amount=abs(o[4])*entry,left=o[8]*entry,
                decline=move,used=vals[0],released=vals[1],free=vals[2],score=vals[3]))
        out[c]=rows
    return out
def support(rows):
    data={}
    for c,t in rows.items():
        for side in ('all','single'):
            for lab in ('pre','post'):
                r=[v for v in t if v['allflat']==(side=='all') and (v['day']<HYPE)==(lab=='pre')]
                def count(t):
                    ids=sorted(set(v['i'] for v in t))
                    return dict(n=len(t),days=len(ids),years=dict(Counter(v['day'][:4] for v in t)),episodes=sum(j==0 or i-ids[j-1]>21 for j,i in enumerate(ids)))
                res=data[c+'/'+side+'/'+lab]=dict(total=count(r),pending=count([q0 for q0 in r if q0['left']>.01]),score=np.percentile([q0['score'] for q0 in r],[10,50,90]).tolist())
                for h in (.03,.05,.07):
                    for s0 in (False,True):
                        res[f'{h}/{s0}']=count([q0 for q0 in r if q0['decline'] is not None and (q0['decline']>=h)==s0])
    return data
if __name__=='__main__':
    rows=collect()
    for k,t in support(rows).items():print(k,*[[t[q0][j] for j in ('n','days','episodes')] for q0 in ('total','pending','0.05/True')],np.round(t['score'],3))
    print('usage',[(c,max(q['used'] for q in a)) for c,a in rows.items()])
