"""MS50. Count old and new breaches separately and do not count the same date as multiple crises."""
from .z8_msu_pair_r1 import *
from . import z8_msu_fill_r1 as fill
from . import z8_msu_counter as counter
from .z8_msf_switch import compare
prev=prior.prev
badAudit=A
A=H/'05-audit-r2'
def view(c,k):
    if k in new:return eng.load(F/f'{c}-{k}.npz')
    return get(c,k)
def resolve(k,c,s):
    if s=='native' and k in targets():return eng.load(E2/f'native-{c}-{k}.npz')
    if k in new or k=='46b' and s=='stuck':
        return eng.load(F/f'late-{c}-{k}.npz' if s=='normal'else F/f'{s}-{c}-{k}.npz')
    return data(k,c,s)
def score_family(emit,focus):
    inherited=eng.load(j.A/'combined.npz')
    previous=list(z.spec)
    trial=[k for k in ms.variants if len(k)>2]
    keys=['D',*[k for k in spec if k!='41']]
    current={c:np.column_stack([z.ret(view(c,k)) for k in keys])for c in COST}
    older=[k for k in prior.spec if k!='26']
    allreturns={c:np.c_[current[c],np.stack([z.ret(prior.get(c,k))for k in older],1),np.stack([z.ret(prev.path(c,v))for v in prev.candidates],1),np.stack([z.ret(ms.get(c,v))for v in trial],1),np.stack([z.ret(h.hist(c,v))for v in h.allkeys],1),
                        np.stack([z.ret(z.joint(c,v))for v in previous],1),inherited[c]]for c in COST}
    labels=keys+['MS'+k for k in older]+['MS'+v for v in prev.candidates]+['MS'+k for k in trial]+list(h.allkeys)+previous+list(inherited['keys'])
    plus={c:np.c_[allreturns[c],np.stack([z.ret(view(c,k))for k in new],1)]for c in COST}
    for kind,mat,lab in [('local',current,keys),('history',allreturns,labels),('extended',plus,labels+list(new))]:
        for period,l in [('full',0),('pre',0),('post',LAUNCH)]:
            end=LAUNCH if period=='pre'else N
            seen={}
            for i,name in enumerate(lab):
                token=hashlib.sha256(b''.join(np.rint(mat[c][l:end,i]*1.e10).astype(np.int64).tobytes()for c in COST)).hexdigest()
                seen.setdefault(token,i)
                emit('family',scope=kind,phase=period,index=i,version=name,first=seen[token])
            idx=list(seen.values())
            x={c:mat[c][l:end,idx]for c in COST}
            for n in [6,8]:
                y=rb.audit.pbo(x,n,[lab[i] for i in idx])
                emit('pbo',scope=kind,phase=period,blocks=n,total=len(lab),unique=len(idx),pbo=y['pbo'],ties=sum(q['rank_fraction']==.5 for q in y['splits']))
            for k in focus:
                if k not in lab:continue
                for c in COST:
                    vals=rb.dsr(x[c],idx.index(next(i for i in idx if np.array_equal(np.round(mat[c][l:end,i],10),np.round(mat[c][l:end,lab.index(k)],10)))),len(lab))
                    if vals:emit('dsr',key=k,cost=c,scope=kind,phase=period,**vals)


def conditioned(x,y):
    u=x>=1;v=y>=1
    return dict(hits=sum(u),before=sum(v),added=sum(u&~v),avoided=sum(~u&v),remain=sum(u&v),
        warnings=sum(x>=.95),priorWarnings=sum(y>=.95),peak=max(x),basePeak=max(y))
def sheet(x,multiple):
    w=x['core'];t=x['book'][:,5]/S
    p=guard.pressures(w,t,multiple,.45,.15)
    legacy=np.vstack([x['goal'][0],w[:-1]])
    extreme=calc(guard.stack(legacy,x['goal']),x['prior']+x['third'],multiple)
    mass,owed=existing(x)
    close=calc(mass,owed,multiple)
    eq=1+x['book'][:,0]/S
    np.testing.assert_allclose(eq,x['nav'][1:]/x['nav'][:-1],atol=1.e-9)
    out=dict(fixed=p,equity=p/eq,decision=close,upper=extreme)
    if multiple==1.3:
        a0=x['limits']
        assert len(a0)==1300
        np.testing.assert_array_equal(a0[:,0],np.arange(1300))
        out.update(submission=a0[:,4])
    return out
def stress(emit):
    for s in scenes:
        keys=(list(dict.fromkeys([*refs,*selected(s)]))if s!='normal'else [*refs,*centers])
        keys+=['51']
        if s=='stuck':keys+=['46b']
        for c in COST:
            anchor=data('D',c,s)
            std={mult:sheet(anchor,mult)for mult in (1.1,1.3,1.5)}if s!='native'else {}
            for k in keys:
                x=resolve(k,c,s)
                event=dict(cost=c,case=s,key=k)
                stats=a.stressrow(x,anchor,s)
                emit('performance',**event,**stats)
                if s=='native':continue
                span=(np.array([t[:7]for t in dates[CUT:-1]])!='2024-11')
                for mult,ref in std.items():
                    table=sheet(x,mult)
                    for tag,q in table.items():
                        v=ref[tag]
                        emit('shock',**event,stress=mult,stage=tag,outside=sum((q>=1)&span),outsidePeak=max(q[span]),outsideBefore=max(v[span]),
                            **conditioned(q,v))
                        for i in np.flatnonzero((q>=1)|(v>=1)):
                            emit('alarms',**event,stress=mult,stage=tag,decision=dates[i+CUT],settled=dates[i+CUT+1],weight=q[i],previous=v[i],hit=int(q[i]>=1))
                    if mult!=1.3:continue
                    for i in np.flatnonzero((table['fixed']>=.95)|(table['equity']>=.95)|(table['submission']>=.95)|(table['decision']>=.95)|(np.arange(1300)==778)|(np.arange(1300)==779)):
                        emit('dates',**event,day=dates[i+CUT],settled=dates[i+CUT+1],**{n:t[i]for n,t in table.items()},
                           oldThird=x['prior'][i],owedThird=x['decision'][i,22],pending=x['policy'][i,15],fraction=x['limits'][i,2],
                           grossC=sum(abs(x['core'][i,:4])),grossV=sum(abs(x['core'][i,4:])),cashEnd=S+x['book'][i,0])
                if k not in selected(s) and not (k=='51' and s!='normal'or k=='46b' and s=='stuck'):continue
                path=F if k in new or k=='46b'else E
                file=eng.load(path/f'{s}-{c}-{k}.npz')
                t=file['arrival'];order=file['sent']
                ov=(t[:,3]>1.e-10)&(t[:,4]>1.e-10)
                anybuy=(t[:,3]>1.e-10)
                left=(t[:,4]-t[:,5])>1.e-9
                emit('arrival',**event,buy=sum(anybuy),swap=sum(ov),first=sum(t[:,0]),overlap=sum(t[:,1]),sameMinute=sum(t[:,2]),
                    uncleared=sum(left&anybuy),maxFirst=max(t[:,7]),maxEnd=max(t[:,9]),maxOrder=max(t[:,6]),high=sum(t[:,7]>=1),
                    highWhileBuying=sum(anybuy&(t[:,7]>=1)),maxWithBuy=max(t[anybuy,7],default=0),maxRotate=max(t[ov,7],default=0),
                    partial=1-sum(t[:,5])/sum(t[:,4]),denied=sum((order[:,5]>0)&(order[:,6]==0)),legacyHits=sum(order[:,2]>=1))
                for i in np.flatnonzero(ov|(t[:,7]>.95)):
                    emit('arrivalsByDay',**event,decision=dates[i+CUT],close=dates[i+CUT+1],first=t[i,0],overlap=t[i,1],tie=t[i,2],buy=t[i,3]*S,
                         wanted=t[i,4]*S,sold=t[i,5]*S,approvedFirst=t[i,6],filledFirst=t[i,7],byClose=t[i,8],end=t[i,9],priorPressure=order[i,2])
def approvals(c,k,emit):
    v=experiments[k]
    folder=F if k in new else P
    x=resolve(k,c,'normal')
    f=eng.load(folder/f'flow-{c}-{k}.npz')['decision']
    d=x['decision'];old=abs(f[:,30:34])+f[:,37:41]
    assert np.all(d[:,6:10]>=old-1.e-9)
    g=f[:,16:20];held=f[:,30:34]
    inc=np.maximum(0.,abs(g)-np.where(g*held>0,np.minimum(abs(g),abs(held)),0.)-f[:,37:41])
    np.testing.assert_allclose(inc.sum(1),f[:,13],atol=1.e-9)
    mass,q=existing(x)
    joint=mass.copy();joint[:,:4]+=inc*f[:,5:6]
    both=calc(joint,q)
    if v.mode=='both':assert max(both-np.maximum(f[:,0],f[:,4]))<1.e-8
    np.testing.assert_allclose(f[:,23:30],x['goal'],atol=1.e-10)
    for name,l,r in [('original',0,1300),('dual',0,LAUNCH-CUT),('post',LAUNCH-CUT,1300)]:
        t=f[l:r]
        emit('admission',key=k,cost=c,phase=name,newV=sum(t[:,6]<1.-1.e-9),newC=sum(t[:,5]<1.-1.e-9),collateral=sum(t[:,8]>1.e-9),
             touchedOld=sum(t[:,8])*S,recover=sum(t[:,4]<v.ceiling-1.e-9),inherited=sum(t[:,0]>v.ceiling+1.e-9),incrementAbove=sum(t[:,2]>np.maximum(t[:,0],v.ceiling)+1.e-8),
             jointPeak=max(both[l:r]),peak=max(t[:,2]),newBlocked=sum((t[:,1]>t[:,0]+1.e-9)&(t[:,2]<=t[:,0]+1.e-9)))
    for i in np.flatnonzero((f[:,5]<1)|(f[:,6]<1)|(f[:,0]>.9)):
        emit('intervention',cost=c,key=k,decision=dates[i+CUT],end=dates[i+CUT+1],prior=f[i,0],initial=f[i,1],after=f[i,2],joint=both[i],
        fCrypto=f[i,5],fV=f[i,6],cutExisting=f[i,8]*S,postExtra=f[i,4],heldGross=f[i,10],pending=f[i,11],third=q[i],
        netU=(x['book'][i,0]-raw('D',c)['book'][i,0]))
def beats(k,ph,hard):
    for c in COST:
        t=compare(view(c,k),get(c,'D'),ph)
        if t['cm']<=t['otherCM']+1.e-10:return False
        if hard and (t['cagr']<t['otherCAGR']-1.e-10 or t['dd']>t['otherDD']+1.e-10):return False
    return True
def run50():
    for q in (P,D,E2,U,F):valid(q)
    assert saved()==read_json(E2/'protocol.json')['parameters']['snapshot']
    lock(A,'50-audit',[P,E2,U,F,prior.A,j.A],dict(failed=digest(badAudit/'failed_run.json'),repair='区分日期列day和决策压力列decision，未改变任何试验或计算。',method='分列固定规模、当期外提前权益、决策未平、加密提交许可及保守未批全目标上界。按日期不重复聚合。MS46另验证含当日加密新需求的共同压力。时间窗与判据沿用02-full-r2，附加MS51单列历史族。'),versions)
    cache={}
    def emit(table,**v):cache.setdefault(table,[]).append(v)
    cohort=[*centers,'51'];panel=[*refs,*cohort,'46b']
    for c in COST:
        ref=get(c,'D')
        for k in [*refs,*experiments]:
            x=view(c,k)
            if k in experiments:approvals(c,k,emit)
            np.testing.assert_allclose(x['nav'],x['cal'][days],atol=1.e-9)
            for ph,(l,r)in spans.items():
                stats=a.stat(x,ref,l,r)
                extra={b:stats['multiple']/z.metric(get(c,b),l,r)['multiple']-1 for b in refs[1:]}
                emit('metrics',cost=c,key=k,id=versions[k],phase=ph,start=dates[l],end=dates[r],n=r-l,**stats,**extra)
                if k not in panel:continue
                for b in refs:
                    if k!=b:emit('legs',cost=c,key=k,ref=b,phase=ph,**a.matched(x,get(c,b),l,r))
                if ph in ('original','dual','post'):
                    y=resolve(k,c,'normal')
                    emit('five',key=k,cost=c,phase=ph,**ms.five(x,ref,y,raw('D',c),l,r))
                    for cycle in (5,21,42):
                        emit('cycle',key=k,cost=c,phase=ph,band=cycle,**ms.phase(x,ref,y,raw('D',c),eng.load(ms.WX/'clock.npz'),l,r,cycle))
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
                        labels=np.array([d[:4] if group=='year'else prev.qtr(d)for d in dates[1:]])
                        parts={t:labels==t for t in sorted(set(labels))}
                    dist={}
                    for lab,ix in parts.items():
                        amount=sum(diff[ix]);dist[lab]=0. if abs(amount)<1.e-12 else float(amount)
                        u=net[ix].sum(0)
                        emit('events',cost=c,key=k,ref=b,group=group,event=lab,log=amount,without=np.expm1(diff.sum()-amount),crypto=u[0],semi=u[1],third=u[2])
                    emit('concentration',cost=c,key=k,ref=b,group=group,unexplained=diff.sum()-sum(dist.values()),**rb.concentration(dist))
    for k in cohort:
        near=[k+'a',k+'b']
        emit('screen',key=k,id=versions[k],full=beats(k,'full',False),pre=beats(k,'pre',False),post=beats(k,'post',False),
             allMetrics=all(beats(k,ph,True)for ph in ('full','pre','post')),neighborWins=sum(beats(t,'full',False)for t in near),qualified=False)
    stress(emit)
    score_family(emit,['D',*cohort])
    for name,v in cache.items():tab(A/f'{name}.csv',v)
    done(A,keys=panel)
if __name__=='__main__':
    try:run50()
    except Exception as e:fail(A,e);raise
