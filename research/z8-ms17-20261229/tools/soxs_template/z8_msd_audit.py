"""MS24. Five-objective audit, including realized cash, attribution and search family."""
from .z8_msd_cash import *
import hashlib

def read(f):return [r for c in COST for r in rec(U/f'{f}-{c}.csv')]
def score_family(emit,focus):
    inherited=eng.load(j.A/'combined.npz')
    previous=list(z.spec)
    trial=[k for k in ms.variants if len(k)>2]
    keys=['D',*candidates]
    current={c:np.column_stack([z.ret(path(c,k)) for k in keys])for c in COST}
    allreturns={c:np.c_[current[c],np.stack([z.ret(ms.get(c,v))for v in trial],1),np.stack([z.ret(h.hist(c,v))for v in h.allkeys],1),
                        np.stack([z.ret(z.joint(c,v))for v in previous],1),inherited[c]]for c in COST}
    labels=keys+['MS'+k for k in trial]+list(h.allkeys)+previous+list(inherited['keys'])
    for kind,mat,lab in [('local',current,keys),('history',allreturns,labels)]:
        for period,l in [('full',0),('post',LAUNCH)]:
            seen={}
            for i,name in enumerate(lab):
                token=hashlib.sha256(b''.join(np.rint(mat[c][l:,i]*1.e10).astype(np.int64).tobytes()for c in COST)).hexdigest()
                seen.setdefault(token,i)
                emit('family',scope=kind,phase=period,index=i,version=name,first=seen[token])
            idx=list(seen.values())
            x={c:mat[c][l:,idx]for c in COST}
            for n in [6,8]:
                y=rb.audit.pbo(x,n,[lab[i] for i in idx])
                emit('pbo',scope=kind,phase=period,blocks=n,total=len(lab),unique=len(idx),pbo=y['pbo'],ties=sum(q['rank_fraction']==.5 for q in y['splits']))
            for k in focus:
                for c in COST:
                    vals=rb.dsr(x[c],idx.index(lab.index(k)),len(lab))
                    if vals:emit('dsr',key=k,cost=c,scope=kind,phase=period,**vals)
def spread(weights):
    amount=weights.sum(1);active=amount>1.e-10
    if not active.any():return ('','','',0)
    w=weights[active];q=w.sum(0)/w.sum()
    per=w/w.sum(1)[:,None]
    return (np.mean((per**2).sum(1)),sum(q**2),np.mean(per.max(1)),sum((w>1.e-10).sum(1)>1))
def run():
    for f in (D,P,U,V):verify_run(f)
    focus=choose_test()
    lock(T,'24-audit',[D,P,U,V,ms.Q,h.T,j.A],dict(focus=focus,method='留现和账户名义分开。逐腿实际持仓、独立季度、原选标事件E03、交易日历后段、双成本同窗家族。首尾窗口均保留原定义，不用短样本晋升。'))
    results={}
    def emit(name0,**data):results.setdefault(name0,[]).append(data)
    for c in COST:
        base=path(c,'D');paired=path(c,'B');cash=path(c,'22b')
        base_e03=eng.load(prior.P/f'{c}-E03.npz')
        for key in [*ref,*spec]:
            x=path(c,key)
            np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-10)
            for phase,(l,r)in spans.items():
                stats=a.stat(x,base,l,r)
                extra0={k:stats['multiple']/z.metric(path(c,k),l,r)['multiple']-1 for k in ['R','JLR96','A','B','22b']}
                emit('metrics',key=key,id=names[key],cost=c,phase=phase,start=dates[l],end=dates[r],n=r-l,**stats,**extra0)
                if key in focus or key in centers:emit('legMatch',key=key,cost=c,phase=phase,**a.matched(x,base,l,r))
            if key in [*centers,'D','B','22a','22b']:
                for i,r0 in enumerate(x['rows']):
                    emit('daily',cost=c,key=key,day=dates[i],end=dates[i+1],nav=x['nav'][i+1],crypto=r0[0],semi=r0[1],third=r0[2],gross=r0[3],reserve=r0[7])
            if key in [*centers,'D','B']:
                labels=np.array([qtr(d) for d in dates[1:]])
                for refkey in ['B','D','22b','R','JLR96']:
                    y=path(c,refkey)
                    log=prior.series(x)-prior.series(y)
                    for period,tags in [('quarter',labels),('year',np.array([t[:4] for t in labels]))]:
                        vals={t:float(sum(log[tags==t])) for t in sorted(set(tags))}
                        for q,u in vals.items():emit('events',cost=c,key=key,ref=refkey,group=period,label=q,net=u,without=np.expm1(sum(log)-u))
                        emit('concentration',cost=c,key=key,ref=refkey,group=period,**rb.concentration(vals))
            if key in ref and key not in ('D','B'):continue
            z0=eng.load(P/f'late-{c}-{key}.npz')
            info=eng.load(P/f'doc-{c}-{key}.npz');f=info['inputs'];flow=info['recovery']
            actual,over=pressure28(z0,1.3,.45,.15)
            old=f[:,6:]
            assert np.all(old>=-1.e-9)
            for phase,l,r in [('original',0,1300),('dual',0,982),('post',982,1300)]:
                section=slice(l,r);v=old[section]
                a0,h0,max0,two=spread(v)
                tar=f[section,2:6]*f[section,1:2]
                u0,u1,top,two0=spread(tar)
                exposure=v.sum(0)/max(v.sum(),1.e-10)
                extra_mass=np.maximum(0,z0['prior'][section]-z0['trace'][section,16])
                overlap=z0['decision'][section,22]-np.maximum(z0['prior'][section],z0['third'][section])
                assert min(overlap)>-1.e-8
                need=flow[section,1];done0=flow[section,5]
                emit('water',key=key,cost=c,phase=phase,active=int(sum(v.sum(1)>1.e-10)),two=two,
                    nominalHHI=h0,dayHHI=a0,targetHHI=u0,top=max0,LLY=exposure[0],GLD=exposure[1],SLV=exposure[2],BNO=exposure[3],
                    coverage=done0.sum()/need.sum() if need.sum()>0 else '',unreturned=(need-done0).sum(),
                    tiedDays=sum(extra_mass>1.e-9),excessU=extra_mass.mean()*S,overlapU=overlap.mean()*S,
                    peak=max(actual[section]),stressHits=sum(actual[section]>=1),overlapHits=sum(over[section]>=1),
                    fee=z0['book'][section,17].sum(),transfer=z0['book'][section,16].sum(),funding=z0['book'][section,15].sum())
            if key in centers:
                for phase in ['original','dual','post']:
                    l,r=spans[phase]
                    b0=eng.load(P/f'late-{c}-D.npz')
                    emit('five',key=key,cost=c,phase=phase,**ms.five(x,base,z0,b0,l,r))
                    for band in [5,21,42]:
                        emit('cycle',key=key,cost=c,phase=phase,band=band,**ms.phase(x,base,z0,b0,eng.load(ms.WX/'clock.npz'),l,r,band))
            if key in candidates:
                for refkey in ['D','R','JLR96']:
                    for phase in ['full','post']:
                        l,r=spans[phase]
                        for n in (126,252):
                            for tail in (False,True):
                                w=rb.windows(dates[l:r+1],x['nav'][l:r+1],path(c,refkey)['nav'][l:r+1],n,tail)
                                emit('windows',cost=c,key=key,ref=refkey,phase=phase,width=n,tail=int(tail),wins=w['wins'],n=w['count'],
                                     jointly=sum(v['joint']for v in w['rows']),status=w['status'])
            if key in [*centers,'D'] or key in candidates and preserved(key):
                alt=base_e03 if key=='D'else eng.load(U/f'{c}-{key}-E03.npz')
                factor=x['nav'][-1]/alt['nav'][-1]
                rest=alt['nav'][-1]/base_e03['nav'][-1]
                refFactor=base['nav'][-1]/base_e03['nav'][-1]
                np.testing.assert_allclose(factor/refFactor*rest,x['nav'][-1]/base['nav'][-1],rtol=1.e-11)
                emit('separate',cost=c,key=key,E03=factor-1,parentE=refFactor-1,retained=np.log(factor)/np.log(refFactor),other=rest-1,
                   vsPaired=alt['nav'][-1]/paired['nav'][-1]-1,net=x['nav'][-1]/base['nav'][-1]-1)
    score_family(emit,focus)
    for key in candidates:
        keep=preserved(key);low0=low(key)
        emit('screen',id=names[key],key=key,center=key in centers,preserved=keep,calmar=low0,
             neighbors=sum(low(k)>low('D') for k in candidates if k[:2]==key[:2]and k!=key),qualified=False)
    for name,rows in results.items():tab(T/(name+'.csv'),rows)
    done(T,tested=len(candidates),retained=[k for k in candidates if preserved(k)],selected=focus)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(T,e);raise
