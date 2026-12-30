"""Exposure, risk and family-level diagnostics. Equivalents do not count as extra trials."""
from .z8_msz_controls import *
from .z8_msv_audit import audit
from .z8_msw_delete import get as get1,keys as lastpool
from .z8_msv_rounds import get as get0
ablate=pool
def score_family(emit,focus):
    inherited=eng.load(j.A/'combined.npz')
    previous=list(z.spec)
    trial=[k for k in ms.variants if len(k)>2]
    keys=['63L','63J',*ablate]
    oldpanel=['D',*[k for k in seed.family if k not in ('61','62b')]]
    ancestor=[k for k in audit.spec if k!='41']+list(audit.new)
    prev=audit.prev;prior=audit.prior
    current={c:np.column_stack([z.ret(get(c,k)) for k in keys])for c in COST}
    older=[k for k in prior.spec if k!='26']
    allreturns={c:np.c_[current[c],np.stack([z.ret(get1(c,t))for t in lastpool],1),np.stack([z.ret(get0(c,k))for k in oldpanel],1),np.stack([z.ret(audit.view(c,k))for k in ancestor],1),np.stack([z.ret(prior.get(c,k))for k in older],1),np.stack([z.ret(prev.path(c,v))for v in prev.candidates],1),np.stack([z.ret(ms.get(c,v))for v in trial],1),np.stack([z.ret(h.hist(c,v))for v in h.allkeys],1),
                        np.stack([z.ret(z.joint(c,v))for v in previous],1),inherited[c]]for c in COST}
    labels=keys+['MS'+t for t in lastpool]+['MS'+u for u in oldpanel]+['MS'+x for x in ancestor]+['MS'+k for k in older]+['MS'+v for v in prev.candidates]+['MS'+k for k in trial]+list(h.allkeys)+previous+list(inherited['keys'])
    extra=[(t,u)for t in selected()for u in ('85','95')]
    mat2={c:np.c_[allreturns[c],np.stack([z.ret(eng.load(K/f'line-{c}-{k}-{u}.npz'))for k,u in extra],axis=1)]for c in COST}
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




def selected():return focus()
def fromboth(p,f):return [v for c in COST for v in rec(p/f'{f}-{c}.csv')]
def run():
    for q in [P,E,U,D,K,ref.A]:valid(q)
    lock(A,'MS69-80-audit',[P,E,U,D,I,K,ref.A,j.A],dict(method='双成本全窗及分段。主比较MS63L，MS63J为对照。继承历史同窗已见家族。原审批、回撤频率、集中度、交易延迟和无前瞻分别评估。'),names)
    out={}
    def emit(table_name,**v):out.setdefault(table_name,[]).append(v)
    for c in COST:
        for k in [*refs,*models]:
            b='63J' if k=='69J' else '63L'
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
                        emit('events',cost=c,key=k,group=group,block=label,delta=e0,without=np.expm1(gain.sum()-e0))
                    emit('concentration',cost=c,key=k,group=group,residual=gain.sum()-sum(amounts.values()),**rb.concentration(amounts))
            if k in ['69L','69J']:continue
            all_cases=k in refs or k in selected()
            for s in scenes if all_cases else ('normal','single'):
                x0=raw(c,k,s);base0=raw(c,'63L',s)
                event=dict(key=k,cost=c,case=s)
                emit('execution',**event,**a.stressrow(x0,base0,s))
                if s=='native':continue
                for mult in [1.1,1.3,1.5]:
                    other=sheet(base0,mult)
                    for tag,v0 in sheet(x0,mult).items():
                        p=other[tag]
                        emit('risk',**event,stage=tag,power=mult,**conditioned(v0,p))
                        if mult==1.3 and tag!='upper':
                            for i in np.flatnonzero((v0>=1.)|(p>=1.)):
                                emit('alerts',**event,stage=tag,day=dates[CUT+i],end=dates[CUT+i+1],value=v0[i],parent=p[i])
                if k not in pool:continue
                t=x0['book']-base0['book']
                money=np.c_[t[:,1],t[:,2]-t[:,16],t[:,3]+t[:,16]]
                np.testing.assert_allclose(money.sum(1),t[:,0],atol=1.e-7)
                for ph in ['original','dual','post']:
                    l,r=spans[ph];sl=slice(l-CUT,r-CUT)
                    v0=money[sl]
                    emit('cash',**event,phase=ph,crypto=sum(v0[:,0]),v7=sum(v0[:,1]),third=sum(v0[:,2]),total=v0.sum(),changed=sum(abs(v0.sum(1))>1.e-7),
                      riskCut=sum(x0['approval'][sl,4]),earliest=next((dates[l+i]for i in range(len(v0))if max(abs(v0[i]))>1.e-7),''))
                    if s=='normal':
                        emit('five',key=k,cost=c,phase=ph,**ms.five(x,get(c,'63L'),x0,base0,l,r))
                        for period in [5,21,42]:emit('cycle',key=k,cost=c,phase=ph,band=period,**ms.phase(x,get(c,'63L'),x0,base0,eng.load(ms.WX/'clock.npz'),l,r,period))
    score_family(emit,['63L','63J',*pool])
    controls=fromboth(K,'equal');withdraw=fromboth(K,'restore');forward=fromboth(K,'walk')
    for k in pool:
        checks={}
        def mark(name,passed):
            checks[name]='不足'if passed is None else ('通过'if passed else '未通过')
        def pick(t,**q):return [v for v in t if v.get('key')==k and all(v.get(a)==b for a,b in q.items())]
        mark('threeWindows',qualified(k))
        mark('strict',all(compare0(c,k,'full')['cm']>compare0(c,k,'full')['otherCM']+1.e-10 for c in COST))
        mark('PBO',next(v['pbo']for v in out['pbo']if v['scope']=='all'and v['blocks']==8 and v['phase']=='full')<=.2)
        vals=pick(out['dsr'],phase='full',scope='all')
        mark('DSR',all(v['adjusted']>=.95 for v in vals)if len(vals)==2 else None)
        for n in [126,252]:
            v=pick(out['windows'],phase='full',width=n)
            mark('w'+str(n),all(t['wins']/t['count']>=.6 for t in v)if len(v)==4 and min(x['count']for x in v)>=4 else None)
        cc=pick(out['concentration'],group='block')
        mark('positive',True if min(v['positive'] for v in cc)>=5 else None)
        mark('concentration',all(t['top1']<=.3 and t['top3']<=.6 for t in cc)if all(q['top1']for q in cc)else None)
        eq=pick(controls,phase='full',ref='63L')
        mark('matched',all(float(t['cm'])>float(t['otherCM'])+1.e-10 for t in eq)if len(eq)==2 and all(t['matched']=='1'for t in eq)else None)
        mark('delay',all(t['delta']>1.e-10 for t in pick(out['execution'],case='single')))
        ev=[v for v in pick(withdraw,phase='full')if v['case']in ('main1','stress1')]
        mark('withoutBest',all(float(t['relative'])>0 and float(t['cm'])>float(t['otherCM'])+1.e-10 for t in ev)if len(ev)==4 else None)
        nb=[v for v in pick(withdraw,phase='full')if v['case']in ('85','95')]
        mark('neighbor',all(float(t['cm'])>float(t['otherCM'])+1.e-10 for t in nb)if len(nb)==4 else None)
        r=[v for v in pick(out['risk'],power=1.3)if v['stage']!='upper']
        mark('noAdded',False if sum(t['added']for t in r)else True if len(r)==48 else None)
        mark('walk',all(float(t['calmar'])>float(t['otherCM'])+1.e-10 for t in forward if t['key']=='combined'and t['ref']=='63L'))
        mark('independent',None)
        emit('review',key=k,**checks,eligible=False)
    for tag,data in out.items():tab(A/f'{tag}.csv',data)
    done(A,lead=leader(),focus=selected())
if __name__=='__main__':
    try:run()
    except Exception as e:fail(A,e);raise
