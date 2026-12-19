"""Frozen plan compiler and full fill-ledger replay. Offline only."""
from active import *
from datetime import date
def inputs(c,args,ds):
    b,ctx,scores,_=args[0];data,trend,_,_,fee=ctx[1]
    a=arrays(c,ds)
    raw,pre=intentions(c,b)
    a['idle'][:,4:]&=abs(pre).sum(2)<1e-12
    a['idle'][:,:4]&=abs(raw)<1e-12
    a['panel']=risk_panel(a)
    a['now'],a['future']=[np.minimum(1.20,x) for x in old.budget(scores,read_json(d.inp.PANEL),(67,5))]
    a.update(rawplan=raw,pre=pre,book=b,data=data,trend=trend,fee=fee,ds=ds,c=c,shares=np.array(b['shares']),ref=unpack(PANEL,c)['official'])
    return a
def plan(a,key,block=None):
    b,ds,signed,fee=a['book'],a['ds'],a['signed'],a['fee']
    info=configure(a,a['panel'],a['shares'],key,block)
    u=info['coef'];n=len(ds)
    data=list(a['data']);data[3]=signed*u[:,:,None]
    nexttilt=.30*g.z.features(dict(b,shares=np.ones((n,2))),data)[1][:,2,:4]
    tilt=np.vstack([np.zeros(4),nexttilt[:-1]])
    cur=np.einsum('ij,ijk->ik',u,signed)*1.05
    cur[:,:4]*=a['now'][:,None]*(1+tilt)
    future=cur.copy()
    future[:,:4]=a['rawplan']*u[:,:4]*1.05*a['future'][:,None]*(1+nexttilt)
    future[:,4:]+=np.einsum('ij,ijk->ik',u[:,4:],a['pre'])*1.05
    scale=f.guard(b,(a['data'],a['trend'],cur,future,fee),d.cap.c.TABLE,d.cap.c.SEED,d.cap.c.STD,1)[3]
    w=cur*scale
    w[:,:4]=a['raw']*u[:,:4]*1.05*a['now'][:,None]*(1+tilt)*scale[:,:4]
    # No extra V7 proxy credit when the guard withholds the incremental exposure.
    allowed=np.einsum('ijk,ik->ij',abs(signed[:,4:,4:])>1e-12,scale[:,4:]-1)+1
    base=a['shares'][:,1:2]
    extra=u[:,4:]-base
    q=(base+np.minimum(extra,0)+np.maximum(extra,0)*allowed)*1.05
    def credit(mult,ref):
        adj=mult-ref
        turn=(abs(np.diff(adj,axis=0,prepend=adj[:1]))*abs(signed[:,4:]).sum(2)).sum(1)
        value=(mult[:-1]*a['unit'][:,4:]).sum(1)
        return value-fee*turn[:-1],turn
    v,turn=credit(q,base*1.05)
    idx=np.maximum(0,np.arange(n)-1)
    delay=credit(q[idx],base[idx]*1.05)[0]
    if key=='O0':
        original=np.array(a['ref']);err=np.max(abs(w-original))
        print(a['c'],'O0 max target error',err,flush=True)
        assert err<1e-10
        np.testing.assert_allclose(v,np.array(b['returns'])[:,1]*a['shares'][:-1,1]*1.05,atol=1e-12)
        w=original;v=np.array(b['returns'])[:,1]*a['shares'][:-1,1]*1.05
    info.update(tilt=tilt,scale=scale,semi_turn=turn,v7_coef=q,targets=w,credit=v,late=delay)
    return (w,v,delay),info
def sent(info):return info['flow'].sum(2)>1e-12
def residual(a,info,filled):
    # A realized donor may still hold a stale reduce order despite its standalone sleeve being flat.
    # Reject the earliest inconsistent review and re-run from inception; later inventory is recomputed.
    h=np.vstack([a['held'][0,:4],abs(np.array(filled))>1e-12])
    for i in a['reviews']:
        if i+1<len(h):
            bad=sent(info)[i+1,:4]&h[i-2:i+1].any(0)
            if bad.any():return i,bad
    active=sent(info)[:,:4]
    assert not np.any(active&h)
    return None
def build(a,ds,key,history,ref,deep):
    block=np.zeros((len(ds),8),bool);removed=[]
    for count in range(32):
        p0,info=plan(a,key,block)
        q=simulation(history,ds,p0,a['c'],ref,deep)
        bad=residual(a,info,q['actual'])
        if bad is None:break
        i,v=bad;block[i,:4]|=v
        removed.append([ds[i],np.flatnonzero(v)])
    else:raise RuntimeError('inventory reconciliation failed')
    info['rejected']=removed
    return p0,info,q
def run():
    ds=freeze_run();days,args=d.prepare();assert days==ds
    markets={c:inputs(c,args[c],ds) for c in COST}
    _,days,data=tape.load(ds);assert days==ds
    sl,nd,native=engine.calendar('native',dict(dates=ds))
    for c,a in markets.items():
        ref=np.array(unpack(STUDY,c+'-A0')['path']['nav'])
        pack(HOME,c+'-state',dict(dates=ds,**{k:a[k] for k in ('active','listed','signal','held','idle','live','reviews','now','future','shares','panel')}))
        for k in FAMILY_N:
            target=c+'-'+k
            if (HOME/(target+'.json.gz')).exists():continue
            core=k in REGULAR
            p0,info,q=build(a,ds,k,data,ref,core)
            if k=='O0':np.testing.assert_allclose(q['path']['nav'],ref,rtol=1e-10)
            if core:
                for tag in ('delay','half'):
                    st,l=execute(data,ds,p0,c,tag,risk=tag=='half')
                    q[tag]=dict(path=l,metrics=stats(ds,l),execution=st)
                w=p0[0]
                st,l=execute(native,nd,(w[sl],None,None),c,native=True,risk=True)
                q['native']=dict(path=l,metrics=stats(nd,l),execution=st)
            pack(HOME,target+'-plan',info)
            pack(HOME,target,q)
            print(c,k,round(q['metrics']['cagr'],4),round(q['metrics']['calmar'],3),round(info['flow'].sum((1,2)).mean(),4),info['rejected'],flush=True)
if __name__=='__main__':run()
