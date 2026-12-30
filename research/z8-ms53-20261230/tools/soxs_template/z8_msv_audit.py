"""Paired evidence for the complete ten-round family. No path is picked after this stage."""
from .z8_msv_attribution_r1 import *
Q=H/'15-performance'
def score_family(emit,focus):
    inherited=eng.load(j.A/'combined.npz')
    previous=list(z.spec)
    trial=[k for k in ms.variants if len(k)>2]
    keys=['D',*family]
    ancestor=[k for k in audit.spec if k!='41']+list(audit.new)
    prev=audit.prev;prior=audit.prior
    current={c:np.column_stack([z.ret(get(c,k)) for k in keys])for c in COST}
    older=[k for k in prior.spec if k!='26']
    allreturns={c:np.c_[current[c],np.stack([z.ret(audit.view(c,k))for k in ancestor],1),np.stack([z.ret(prior.get(c,k))for k in older],1),np.stack([z.ret(prev.path(c,v))for v in prev.candidates],1),np.stack([z.ret(ms.get(c,v))for v in trial],1),np.stack([z.ret(h.hist(c,v))for v in h.allkeys],1),
                        np.stack([z.ret(z.joint(c,v))for v in previous],1),inherited[c]]for c in COST}
    labels=keys+['MS'+x for x in ancestor]+['MS'+k for k in older]+['MS'+v for v in prev.candidates]+['MS'+k for k in trial]+list(h.allkeys)+previous+list(inherited['keys'])
    for kind,mat,lab in [('local',current,keys),('history',allreturns,labels)]:
        for period,l in [('full',0),('pre',0),('post',LAUNCH)]:
            end=LAUNCH if period=='pre'else N
            seen={};rep=[]
            for i,name in enumerate(lab):
                token=hashlib.sha256(b''.join(np.rint(mat[c][l:end,i]*1.e10).astype(np.int64).tobytes()for c in COST)).hexdigest()
                rep.append(seen.setdefault(token,i))
                emit('family',scope=kind,phase=period,index=i,version=name,first=seen[token])
            idx=list(seen.values())
            x={c:mat[c][l:end,idx]for c in COST}
            for n in [6,8]:
                y=rb.audit.pbo(x,n,[lab[i] for i in idx])
                emit('pbo',scope=kind,phase=period,blocks=n,total=len(lab),unique=len(idx),pbo=y['pbo'],ties=sum(q['rank_fraction']==.5 for q in y['splits']))
            for k in focus:
                if k not in lab:continue
                for c in COST:
                    vals=rb.dsr(x[c],idx.index(rep[lab.index(k)]),len(lab))
                    if vals:emit('dsr',key=k,cost=c,scope=kind,phase=period,**vals)



def wins(k,ph,hard=False):
    for c in COST:
        v=compare(get(c,k),get(c,'D'),ph)
        if v['cm']<=v['otherCM']+1.e-10:return False
        if hard and (v['dd']>v['otherDD']+1.e-10 or v['cagr']<v['otherCAGR']-1.e-10):return False
    return True
def run():
    for p in (B,T,G):valid(p)
    lock(Q,'MS53-62-audit',[Y,G,T,old.A,j.A],dict(picks=picks(),method='主压完整三仓和三分段。旧同窗试验族含MS51组，增加本轮30个版本，双成本去重前后分列。保留所有失败。附加63与126期移动区块配对抽样，2000次，只描述不确定性，不代替独立前瞻。'),labels)
    panel=[*refs,*centers]
    rows={}
    def emit(nm,**v):rows.setdefault(nm,[]).append(v)
    for c in COST:
        ref=get(c,'D')
        for k in [*refs,*family]:
            x=get(c,k)

            np.testing.assert_allclose(x['nav'],x['cal'][days],atol=1.e-9)
            for ph,(l,r)in spans.items():
                stats=a.stat(x,ref,l,r)
                extra={b:stats['multiple']/z.metric(get(c,b),l,r)['multiple']-1 for b in refs[1:]}
                emit('metrics',cost=c,key=k,id=labels[k],phase=ph,start=dates[l],end=dates[r],n=r-l,**stats,**extra)
                if k not in panel:continue
                for b in refs:
                    if k!=b:emit('legs',cost=c,key=k,ref=b,phase=ph,**a.matched(x,get(c,b),l,r))
                if ph in ('original','dual','post'):
                    y=sub(c,k,'normal')
                    emit('five',key=k,cost=c,phase=ph,**ms.five(x,ref,y,sub(c,'D'),l,r))
                    for cycle in (5,21,42):
                        emit('cycle',key=k,cost=c,phase=ph,band=cycle,**ms.phase(x,ref,y,sub(c,'D'),eng.load(ms.WX/'clock.npz'),l,r,cycle))
            if k not in panel:continue
            for i,v in enumerate(x['rows']):
                emit('daily',cost=c,key=k,day=dates[i],end=dates[i+1],nav=x['nav'][i+1],crypto=v[0],semi=v[1],third=v[2],gross=v[3],reserve=v[7])
            for b in refs:
                if b==k:continue
                y=get(c,b)
                for ph in ('full','pre','post'):
                    l,r=spans[ph]
                    for width in (126,252):
                        for tail in [0,1]:
                            w=rb.windows(dates[l:r+1],x['nav'][l:r+1],y['nav'][l:r+1],width,bool(tail))
                            extra=(r-l)%width
                            sl=(l,l+extra)if tail else (r-extra,r)
                            emit('windows',key=k,ref=b,cost=c,phase=ph,width=width,tail=tail,wins=w['wins'],n=w['count'],
                                joint=sum(t['joint']for t in w['rows']),status=w['status'],rest=extra,
                                restGain=np.expm1((np.diff(np.log(x['nav']/y['nav']))[slice(*sl)]).sum()))
                diff=np.diff(np.log(x['nav']/y['nav']))
                net=(x['rows'][:,:3]-y['rows'][:,:3])*S
                for group in ['block','year','quarter']:
                    if group=='block':parts={dates[i]+'_'+dates[t]:slice(i,t)for i,t in blocks}
                    else:
                        tags=np.array([d[:4] if group=='year'else audit.prev.qtr(d)for d in dates[1:]])
                        parts={t:tags==t for t in sorted(set(tags))}
                    dist={}
                    for lab,ix in parts.items():
                        amount=sum(diff[ix]);dist[lab]=0. if abs(amount)<1.e-12 else float(amount)
                        u=net[ix].sum(0)
                        emit('events',cost=c,key=k,ref=b,group=group,event=lab,log=amount,without=np.expm1(diff.sum()-amount),crypto=u[0],semi=u[1],third=u[2])
                    emit('concentration',cost=c,key=k,ref=b,group=group,unexplained=diff.sum()-sum(dist.values()),**rb.concentration(dist))

    for k in centers:
        near=[k+'a',k+'b']
        emit('screen',id=labels[k],key=k,calmar=low(k),full=wins(k,'full'),pre=wins(k,'pre'),post=wins(k,'post'),
            allMetrics=all(wins(k,ph,True)for ph in ['full','pre','post']),neighbors=sum(wins(q,'full')for q in near),promotion=False)
    for ph in ['full','pre','post']:
        l,r=spans[ph];n=r-l
        for length in [63,126]:
            rng=np.random.default_rng(20261230+length)
            count,rem=divmod(n,length)
            ix=rng.integers(0,n,(2000,count));end=rng.integers(0,n,2000)
            for c in COST:
                for k in centers:
                    gain=np.diff(np.log(get(c,k)['nav']/get(c,'D')['nav']))[l:r]
                    u=np.r_[0.,np.cumsum(np.tile(gain,2))]
                    draws=(u[ix+length]-u[ix]).sum(1)+u[end+rem]-u[end]
                    a0,b0=np.expm1(np.quantile(draws,[.025,.975]))
                    emit('bootstrap',phase=ph,cost=c,key=k,block=length,positive=np.mean(draws>0),lo=a0,hi=b0)
    score_family(emit,['D',*centers])
    output(Q,rows)
    done(Q,selected=picks(),window=N)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(Q,e);raise
