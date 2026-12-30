"""Exposure, risk and family-level diagnostics. Equivalents do not count as extra trials."""
from .z8_msx_controls import *
from . import z8_msz_controls as past
from .z8_msv_audit import audit
from .z8_msw_delete import get as get1,keys as lastpool
from .z8_msv_rounds import get as get0
ablate=[k for k in trials if k!='81']
def score_family(emit,focus):
    inherited=eng.load(j.A/'combined.npz')
    previous=list(z.spec)
    trial=[k for k in ms.variants if len(k)>2]
    keys=['69L','69J',*ablate]
    oldpanel=['D',*[k for k in seed.family if k not in ('61','62b')]]
    ancestor=[k for k in audit.spec if k!='41']+list(audit.new)
    prev=audit.prev;prior=audit.prior
    current={c:np.column_stack([z.ret(get(c,k)) for k in keys])for c in COST}
    older=[k for k in prior.spec if k!='26']
    allreturns={c:np.c_[current[c],np.stack([z.ret(past.get(c,t))for t in past.pool],1),np.stack([z.ret(get1(c,t))for t in lastpool],1),np.stack([z.ret(get0(c,k))for k in oldpanel],1),np.stack([z.ret(audit.view(c,k))for k in ancestor],1),np.stack([z.ret(prior.get(c,k))for k in older],1),np.stack([z.ret(prev.path(c,v))for v in prev.candidates],1),np.stack([z.ret(ms.get(c,v))for v in trial],1),np.stack([z.ret(h.hist(c,v))for v in h.allkeys],1),
                        np.stack([z.ret(z.joint(c,v))for v in previous],1),inherited[c]]for c in COST}
    labels=keys+['MS'+t for t in past.pool]+['MS'+t for t in lastpool]+['MS'+u for u in oldpanel]+['MS'+x for x in ancestor]+['MS'+k for k in older]+['MS'+v for v in prev.candidates]+['MS'+k for k in trial]+list(h.allkeys)+previous+list(inherited['keys'])
    extra=[(t,u)for t in past.focus()for u in ('85','95')]
    mat2={c:np.c_[allreturns[c],np.stack([z.ret(eng.load(past.K/f'line-{c}-{k}-{u}.npz'))for k,u in extra],axis=1)]for c in COST}
    for kind,mat,lab in [('local',current,keys),('history',allreturns,labels),('all',mat2,labels+[k+'-'+u for k,u in extra])]:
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





def fromboth(p,f):return [v for c in COST for v in rec(p/f'{f}-{c}.csv')]
def run():
    for q in (P,E,U,D,past.A,past.K):valid(q)
    lock(A,'MS81-87-audit',[P,E,U,D,past.A,past.K,j.A],dict(targets=picks(),method='首尾计分和原14段，补充合并跨2024-11-11的同一次行情。所有新旧同窗变体联合去重。单列两种权益、授权、已持与退出上界。分拆改变日在高压日、非两次危机月份、HYPE 前后的效果。自助法为额外历史诊断，63/126期成对循环移动区块，2000组。'),names)
    out={}
    def emit(table_name,**v):out.setdefault(table_name,[]).append(v)

    for c in COST:
        for k in [*refs,*ablate]:
            b='69L'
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
                if k in centers or k=='69J':emit('sleeves',**info,**a.matched(x,y,l,r))
                if ph in ('full','pre','post')and k in centers:
                    for width in (126,252):
                        for tail in (False,True):
                            z0=rb.windows(dates[l:r+1],x['nav'][l:r+1],y['nav'][l:r+1],width,tail)
                            extra=(r-l)%width;i0=l if tail else r-extra
                            rem=x['nav'][i0+extra]/x['nav'][i0]/(y['nav'][i0+extra]/y['nav'][i0])-1
                            emit('windows',**info,width=width,tail=int(tail),wins=z0['wins'],count=z0['count'],status=z0['status'],
                                 both=sum(t['joint']for t in z0['rows']),rest=extra,residual=rem)
            if k in centers or k=='69J':
                gain=np.diff(np.log(x['nav']/y['nav']))
                for group in ('block','merged','year','quarter'):
                    if group=='block':parts={dates[i]+'_'+dates[r]:slice(i,r)for i,r in blocks}
                    elif group=='merged':
                        # Adjoining windows around the November repricing are one episode.
                        groups=[tuple(q)for q in blocks]
                        i=next(j for j,p in enumerate(groups)if p[1]==dates.index('2024-11-11'))
                        groups[i:i+2]=[(groups[i][0],groups[i+1][1])]
                        parts={dates[i]+'_'+dates[r]:slice(i,r)for i,r in groups}
                    else:
                        tags=np.array([d[:4]if group=='year'else audit.prev.qtr(d)for d in dates[1:]])
                        parts={t:tags==t for t in sorted(set(tags))}
                    amounts={}
                    for label,ix in parts.items():
                        e0=gain[ix].sum()
                        amounts[label]=0. if abs(e0)<1.e-12 else e0
                        emit('events',cost=c,key=k,group=group,block=label,delta=e0,without=np.expm1(gain.sum()-e0))
                    emit('concentration',cost=c,key=k,group=group,residual=gain.sum()-sum(amounts.values()),**rb.concentration(amounts))

            if k not in [*refs,*centers]:continue
            for s in scenes if k in refs or k in picks()else ('normal','half','half3'):
                u=points(c,k,s);ref0=original(c,'69L',s)
                record=dict(key=k,cost=c,case=s)
                emit('execution',**record,**a.stressrow(u,ref0,s))
                for k0 in ['69J','R','JLR96']:
                    emit('also',**record,ref=k0,**a.stressrow(u,original(c,k0,s),s))
                if s=='native':continue
                mask=np.array([d[:7] not in ('2024-02','2024-11')for d in dates[CUT:-1]])
                for mult in (1.1,1.3,1.5):
                    other=sheet(ref0,mult)
                    for tag,v0 in sheet(u,mult).items():
                        prev=other[tag]
                        emit('risk',**record,power=mult,stage=tag,outside=sum(v0[mask]>=1.),outsideBase=sum(prev[mask]>=1.),
                             outsidePeak=max(v0[mask]),worst=dates[CUT+int(v0.argmax())],**conditioned(v0,prev))
                        if tag=='upper':continue
                        for i in np.flatnonzero((prev>=1.)|(v0>=1.)):
                            emit('alerts',**record,power=mult,stage=tag,day=dates[CUT+i],end=dates[CUT+i+1],pressure=v0[i],base=prev[i],granted=u['limits'][i,2])
                if k not in centers:continue
                diff=u['book']-ref0['book']
                money=np.c_[diff[:,1],diff[:,2]-diff[:,16],diff[:,3]+diff[:,16]]
                np.testing.assert_allclose(money.sum(1),diff[:,0],atol=1.e-7)
                t=u['approval']
                adv=np.max(abs(u['goal']-ref0['goal']),1)>1.e-9
                extra=(t[:,6]+t[:,7])>(ref0['approval'][:,6]+ref0['approval'][:,7]+1.e-9)
                for i in np.flatnonzero(adv|extra|(abs(diff[:,0])>.01)|(t[:,0]>.9)):
                    emit('timing',**record,day=dates[CUT+i],end=dates[CUT+i+1],changed=int(adv[i]),increment=int(extra[i]),debt=t[i,0],pressureV=t[i,1],
                        originalCrypto=ref0['approval'][i,6],originalV=ref0['approval'][i,7],declinedC=t[i,6],declinedV=t[i,7],
                        approvedOrder=u['limits'][i,4],crypto=money[i,0],v7=money[i,1],third=money[i,2],net=diff[i,0])
                for ph in ['original','dual','post']:
                    l,r=spans[ph];sl=slice(l-CUT,r-CUT)
                    v0=money[sl]
                    emit('cash',**record,phase=ph,crypto=sum(v0[:,0]),v7=sum(v0[:,1]),third=sum(v0[:,2]),total=v0.sum(),days=sum(adv[sl]),extra=sum(extra[sl]),
                         inherited=sum(t[sl,0]>1),increase=sum((t[sl,0]>1)&(t[sl,4]>0)),worst=dates[l+int(v0.sum(1).argmin())],best=dates[l+int(v0.sum(1).argmax())])
                    if s=='normal':
                        emit('five',key=k,cost=c,phase=ph,**ms.five(x,get(c,'69L'),u,ref0,l,r))
                        for period in [5,21,42]:
                            emit('cycle',key=k,cost=c,phase=ph,band=period,**ms.phase(x,get(c,'69L'),u,ref0,eng.load(ms.WX/'clock.npz'),l,r,period))
    for ph in ['full','pre','post']:
        l,r=spans[ph];n=r-l
        for length in [63,126]:
            rng=np.random.default_rng(8100+length);nb,remainder=divmod(n,length)
            roll=rng.integers(0,n,(2000,nb));tails=rng.integers(0,n,2000)
            for c in COST:
                for k in centers:
                    gain=np.diff(np.log(get(c,k)['nav']/get(c,'69L')['nav']))[l:r]
                    agg=np.r_[0.,np.cumsum(np.tile(gain,2))]
                    sample=(agg[roll+length]-agg[roll]).sum(1)+agg[tails+remainder]-agg[tails]
                    lo,hi=np.expm1(np.quantile(sample,[.025,.975]))
                    emit('bootstrap',phase=ph,key=k,cost=c,length=length,positive=np.mean(sample>0),low=lo,high=hi)
    score_family(emit,['69L','69J',*centers])
    controls=fromboth(K,'equal');withdraw=fromboth(K,'restore');forward=fromboth(K,'walk')
    for k in centers:
        checks={}
        def mark(name,passed):
            checks[name]='不足'if passed is None else ('通过'if passed else '未通过')
        def pick(t,**q):return [v for v in t if v.get('key')==k and all(v.get(a)==b for a,b in q.items())]
        mark('threeWindows',all(keep(k,p)for p in ('full','pre','post')))
        mark('strict',all(compare(get(c,k),get(c,'69L'),'full')['cm']>compare(get(c,k),get(c,'69L'),'full')['otherCM']+1.e-10 for c in COST))
        mark('PBO',next(v['pbo']for v in out['pbo']if v['scope']=='all'and v['blocks']==8 and v['phase']=='full')<=.2)
        vals=pick(out['dsr'],phase='full',scope='all')
        mark('DSR',all(v['adjusted']>=.95 for v in vals)if len(vals)==2 else None)
        for n in [126,252]:
            v=pick(out['windows'],phase='full',width=n)
            mark('w'+str(n),all(t['wins']/t['count']>=.6 for t in v)if len(v)==4 and min(x['count']for x in v)>=4 else None)
        cc=pick(out['concentration'],group='block')
        mark('positive',True if min(v['positive'] for v in cc)>=5 else None)
        mark('concentration',all(t['top1']<=.3 and t['top3']<=.6 for t in cc)if all(q['top1']for q in cc)else None)
        eq=pick(controls,phase='full',ref='69L')
        mark('matched',all(float(t['cm'])>float(t['otherCM'])+1.e-10 for t in eq)if len(eq)==2 and all(t['matched']=='1'for t in eq)else None)
        dd0=pick(out['execution'],case='single')
        mark('delay',all(t['delta']>1.e-10 for t in dd0) if len(dd0)==2 else None)
        ev=[v for v in pick(withdraw,phase='full')if v['case']in ('main1','stress1')]
        mark('withoutBest',all(float(t['relative'])>0 and float(t['cm'])>float(t['otherCM'])+1.e-10 for t in ev)if len(ev)==4 else None)
        mark('neighbor',all(compare(get(c,k+suffix),get(c,'69L'),'full')['cm']>compare(get(c,k+suffix),get(c,'69L'),'full')['otherCM']+1.e-10 for c in COST for suffix in ('a','b')))
        r=[v for v in pick(out['risk'],power=1.3)if v['stage']!='upper']
        mark('noAdded',False if sum(t['added']for t in r)else True if len(r)==48 else None)
        mark('noGap',False if sum(t['hits'] for t in r)else True if len(r)==48 else None)
        mark('walk',all(float(t['calmar'])>float(t['otherCM'])+1.e-10 for t in forward if t['key']=='combined'and t['ref']=='69L'))
        mark('independent',None)
        emit('review',key=k,**checks,eligible=False)

    for table,rows in out.items():tab(A/f'{table}.csv',rows)
    done(A,lead=champion(),tested=picks())
if __name__=='__main__':
    try:run()
    except Exception as e:fail(A,e);raise
