"""Exposure, risk and family-level diagnostics. Equivalents do not count as extra trials."""
from .z8_msw_delete import *
from .z8_msv_rounds import get as get0
ablate=keys
previousAudit=A
A=H/'04-audit-r1'
def score_family(emit,focus):
    inherited=eng.load(j.A/'combined.npz')
    previous=list(z.spec)
    trial=[k for k in ms.variants if len(k)>2]
    keys=['61','62b',*ablate]
    oldpanel=['D',*[k for k in seed.family if k not in ('61','62b')]]
    ancestor=[k for k in audit.spec if k!='41']+list(audit.new)
    prev=audit.prev;prior=audit.prior
    current={c:np.column_stack([z.ret(get(c,k)) for k in keys])for c in COST}
    older=[k for k in prior.spec if k!='26']
    allreturns={c:np.c_[current[c],np.stack([z.ret(get0(c,k))for k in oldpanel],1),np.stack([z.ret(audit.view(c,k))for k in ancestor],1),np.stack([z.ret(prior.get(c,k))for k in older],1),np.stack([z.ret(prev.path(c,v))for v in prev.candidates],1),np.stack([z.ret(ms.get(c,v))for v in trial],1),np.stack([z.ret(h.hist(c,v))for v in h.allkeys],1),
                        np.stack([z.ret(z.joint(c,v))for v in previous],1),inherited[c]]for c in COST}
    labels=keys+['MS'+u for u in oldpanel]+['MS'+x for x in ancestor]+['MS'+k for k in older]+['MS'+v for v in prev.candidates]+['MS'+k for k in trial]+list(h.allkeys)+previous+list(inherited['keys'])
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



def run():
    for q in [P,E,U,D]:valid(q)
    lock(A,'MS63-68-audit',[P,E,U,D,prior.Q,j.A],dict(failed=digest(previousAudit/'failed_run.json'),repair='区分汇总表名与事件标签。原主窗、路径和验证门槛保持不变。',method='无损实现单列，不重复纳入搜索。保留所有删项失败、原日历净值、共同收盘、同风险和撤段诊断。全族6/8块、DSR、126/252首尾、年度、完整压力对照，缺资料不晋升。'),names)
    out={}
    def emit(table_name,**row):out.setdefault(table_name,[]).append(row)
    for c in COST:
        for k in [*refs,*spec]:
            b=parent(k)if k in spec else 'D'
            x=get(c,k);y=get(c,b)
            np.testing.assert_allclose(x['nav'],x['cal'][days],atol=1.e-9)
            np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],x['rows'][:,:3].sum(1),atol=1.e-9)
            for i,v in enumerate(x['rows']):
                emit('daily',cost=c,key=k,day=dates[i],end=dates[i+1],nav=x['nav'][i+1],crypto=v[0],semi=v[1],third=v[2],gross=v[3],reserve=v[7])
            for ph,(l,r)in spans.items():
                stats=a.stat(x,y,l,r)
                info=dict(key=k,id=names[k],ref=b,cost=c,phase=ph,start=dates[l],end=dates[r],n=r-l)
                extras={v:stats['multiple']/z.metric(get(c,v),l,r)['multiple']-1 for v in refs}
                emit('metrics',**info,**stats,**extras)
                if k in ablate:emit('sleeves',**info,**a.matched(x,y,l,r))
                if ph in ('full','pre','post')and k in ablate:
                    for width in (126,252):
                        for tail in (False,True):
                            z0=rb.windows(dates[l:r+1],x['nav'][l:r+1],y['nav'][l:r+1],width,tail)
                            extra=(r-l)%width;i0=l if tail else r-extra
                            rem=x['nav'][i0+extra]/x['nav'][i0]/(y['nav'][i0+extra]/y['nav'][i0])-1
                            emit('windows',**info,width=width,tail=int(tail),wins=z0['wins'],count=z0['count'],status=z0['status'],
                                 both=sum(t['joint']for t in z0['rows']),rest=extra,residual=rem)
            if k in ablate:
                gain=np.diff(np.log(x['nav']/y['nav']))
                for group in ('block','year','quarter'):
                    if group=='block':parts={dates[i]+'_'+dates[r]:slice(i,r)for i,r in blocks}
                    else:
                        tags=np.array([d[:4]if group=='year'else audit.prev.qtr(d)for d in dates[1:]])
                        parts={t:tags==t for t in sorted(set(tags))}
                    amounts={}
                    for label,ix in parts.items():
                        e0=gain[ix].sum()
                        amounts[label]=0. if abs(e0)<1.e-12 else e0
                        emit('events',cost=c,key=k,group=group,label=label,delta=e0,without=np.expm1(gain.sum()-e0))
                    emit('concentration',cost=c,key=k,group=group,residual=gain.sum()-sum(amounts.values()),**rb.concentration(amounts))
            if k not in spec:continue
            for s in scenes if k.startswith('63')or k in picks()else ('normal','stuck'):
                sim=latepath(c,k,s);ref=gold(c,b,s)
                st=a.stressrow(sim,ref,s)
                event=dict(key=k,cost=c,case=s,ref=b)
                emit('execution',**event,**st)
                if s=='native':continue
                for mult in (1.1,1.3,1.5):
                    oldcase=audit.sheet(ref,mult)
                    for n,q in audit.sheet(sim,mult).items():
                        before=oldcase[n]
                        emit('risk',**event,stage=n,power=mult,**audit.conditioned(q,before))
                        if n=='upper':continue
                        for i in np.flatnonzero((q>=1)|(before>=1)):
                            emit('alerts',**event,stage=n,power=mult,decision=dates[CUT+i],end=dates[CUT+i+1],pressure=q[i],previous=before[i])
    score_family(emit,['61','62b',*ablate])
    for k in ablate:
        risk=[v for v in out['risk'] if v['key']==k and v['power']==1.3 and v['stage']!='upper']
        shock=sum(v['added']for v in risk)
        w=[t for t in out['windows']if t['key']==k and t['phase']=='full']
        eq=[r for c in COST for r in rec(U/f'equal-{c}.csv') if r['key']==k]
        tests=[v for v in out['execution']if v['key']==k and v['case']in ('single','native')]
        emit('review',key=k,threeWindows=keep(k),added=shock,checked=k in picks(),wins=all(v['status']=='通过'for v in w),matched=len(eq)==2 and all(r['matched']=='1' for r in eq),
          noninferior=len(tests)==4 and all(v['relative']>=-1.e-10 and v['delta']>=-1.e-10 and v['dd']<=v['refdd']+1.e-10 for v in tests),eligible=False)
    for t,v in out.items():tab(A/f'{t}.csv',v)
    done(A,equivalent=['63L','63J'],extra=picks())
if __name__=='__main__':
    try:run()
    except Exception as e:fail(A,e);raise
