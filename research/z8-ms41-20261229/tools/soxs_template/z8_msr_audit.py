"""MS38. Return diagnostics, matched budgets, five elements and decision gates."""
from .z8_msr_check_r1 import *
def score_family(emit,focus):
    inherited=eng.load(j.A/'combined.npz')
    previous=list(z.spec)
    trial=[k for k in ms.variants if len(k)>2]
    keys=['D',*[k for k in spec if k!='26']]
    current={c:np.column_stack([z.ret(get(c,k)) for k in keys])for c in COST}
    allreturns={c:np.c_[current[c],np.stack([z.ret(prev.path(c,v))for v in prev.candidates],1),np.stack([z.ret(ms.get(c,v))for v in trial],1),np.stack([z.ret(h.hist(c,v))for v in h.allkeys],1),
                        np.stack([z.ret(z.joint(c,v))for v in previous],1),inherited[c]]for c in COST}
    labels=keys+['MS'+v for v in prev.candidates]+['MS'+k for k in trial]+list(h.allkeys)+previous+list(inherited['keys'])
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
                    vals=rb.dsr(x[c],idx.index(next(i for i in idx if np.array_equal(np.round(mat[c][l:,i],10),np.round(mat[c][l:,lab.index(k)],10)))),len(lab))
                    if vals:emit('dsr',key=k,cost=c,scope=kind,phase=period,**vals)

core=['27','28','29','30','31','32','33','34','35']
def preserved(k):
    for c in COST:
        for ph in ('full','pre','post'):
            v=compare(get(c,k),get(c,'D'),ph)
            if v['cm']<=v['otherCM'] or v['dd']>v['otherDD']+1.e-10 or v['cagr']<v['otherCAGR']-1.e-10:return False
    return True
def audit():
    for f in [P,D,E]:validate(f)
    lock(A,'38-review',[P,D,E,prev.T,ms.Q,h.T,j.A],dict(method='保留所有新试验。独立核对实际返还、固定需求日、名义匹配归因、第三仓净现金及费用、跨期风险、事件集中度、首尾不重叠与累计试验。预先筛选条件沿用第二阶段。验证滚动、等敞口及迁移的结果另行绑定。'),names)
    results={}
    def emit(name,**data):results.setdefault(name,[]).append(data)
    for c in COST:
        ref0=get(c,'D');w0=eng.load(P/f'late-{c}-26.npz')
        f0=eng.load(P/f'actions-{c}-26.npz')['actual']
        refnew=f0[:,:2]>1.e-9
        states=['idle','crypto','v7','both']
        driver=refnew[:,0]*1+2*refnew[:,1]
        for key in [*refs,*spec]:
            x=get(c,key)
            np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-10)
            check=np.prod(1+x['rows'][:,:3].sum(1))
            np.testing.assert_allclose(check,x['nav'][-1],rtol=1.e-10)
            for ph,(l,r)in spans.items():
                stats=a.stat(x,ref0,l,r)
                other={k:stats['multiple']/z.metric(get(c,k),l,r)['multiple']-1 for k in refs[1:]}
                emit('metrics',key=key,id=(names|baseline)[key],cost=c,phase=ph,start=dates[l],end=dates[r],n=r-l,**stats,**other)
                if key in core+refs:
                    for b in refs:
                        if key!=b:emit('legMatch',key=key,ref=b,cost=c,phase=ph,**a.matched(x,get(c,b),l,r))
            if key in [*refs,*core]:
                for i,rr in enumerate(x['rows']):
                    emit('daily',cost=c,key=key,day=dates[i],end=dates[i+1],nav=x['nav'][i+1],crypto=rr[0],semi=rr[1],third=rr[2],gross=rr[3],reserve=rr[7])
            if key in spec and key!='26' or key=='D':
                for b in refs:
                    if key==b:continue
                    y=get(c,b)
                    for ph in ('full','pre','post'):
                        l,r=spans[ph]
                        for n in (126,252):
                            for tail in (False,True):
                                w=rb.windows(dates[l:r+1],x['nav'][l:r+1],y['nav'][l:r+1],n,tail)
                                emit('windows',cost=c,key=key,ref=b,phase=ph,width=n,tail=int(tail),wins=w['wins'],n=w['count'],jointly=sum(v['joint']for v in w['rows']),status=w['status'])
                    if key not in core+['D']:continue
                    net=old.series(x)-old.series(y)
                    for unit in ['quarter','year','block']:
                        if unit=='block':
                            vals={dates[i]+'_'+dates[t]:float(sum(net[i:t]))for i,t in blocks}
                        else:
                            labels=[prev.qtr(t)if unit=='quarter'else t[:4]for t in dates[1:]]
                            vals={d:float(sum(net[np.array(labels)==d]))for d in sorted(set(labels))}
                        np.testing.assert_allclose(sum(vals.values()),sum(net),atol=1.e-11)
                        for label,v in vals.items():emit('events',key=key,cost=c,ref=b,group=unit,label=label,net=v,without=np.expm1(sum(net)-v))
                        emit('concentration',cost=c,key=key,ref=b,group=unit,**rb.concentration(vals))
            if key not in ['26',*core]:continue
            x0=eng.load(P/f'late-{c}-{key}.npz')
            active=eng.load(P/f'actions-{c}-{key}.npz')['actual']
            actual,overlap0=pressure28(x0,1.3,.45,.15)
            reference=pressure28(w0,1.3,.45,.15)[0]
            cash=water(x0)
            diff=(x['rows'][CUT:,:3]-ref0['rows'][CUT:,:3])*S
            for ph in ['original','dual','post']:
                l,r=spans[ph];sl=slice(l-CUT,r-CUT)
                info=dict(key=key,cost=c,phase=ph)
                emit('five',**info,**ms.five(x,ref0,x0,w0,l,r))
                for band in [5,21,42]:emit('cycle',**info,band=band,**ms.phase(x,ref0,x0,w0,eng.load(ms.WX/'clock.npz'),l,r,band))
                f=active[sl];g=cash[sl];pressure=actual[sl];old0=reference[sl]
                passive=np.maximum(0.,f[:,23]-f[:,20])
                owed=f[:,13]-x0['trace'][sl,16]
                need=(f[:,:2].sum(1)>1.e-9)
                share=(f[:,18:20]-f[:,16:18])
                n=lambda v:int(sum(v>1.e-9))
                emit('funds',**info,days=len(f),new=int(sum(need)),both=int(sum((f[:,0]>1.e-9)&(f[:,1]>1.e-9))),
                    C=n(f[:,0]),V=n(f[:,1]),newheld=n(need*f[:,13]),newpassive=n(need*f[:,22]),buffer=n(need*(f[:,22]-.025)),
                    eligible=n(f[:,4:6].sum(1)),pause=n(f[:,25]),extra=n(f[:,26]),freed=n(passive),meanFreed=passive.mean()*S,
                    before=n(f[:,16:18].sum(1)),changed=n(abs(share).sum(1)),shiftC=share[:,0].mean(),shiftV=share[:,1].mean(),
                    tied=n(owed),during=n(owed*need),perDay=g[:,0].mean(),liquid=f[:,22].mean()*S,netNeed=sum(g[:,1]),recovered=sum(g[:,5]),
                    coverage=sum(g[:,5])/sum(g[:,1]),deficit=sum(g[:,1]-g[:,5]),peak=max(pressure),hits=sum(pressure>=1),
                    additions=sum((pressure>=1)&(old0<1)),overlapHits=sum(overlap0[sl]>=1),transfer=x0['book'][sl,16].sum(),thirdFee=x0['book'][sl,17].sum())
                for j0,state in enumerate(states):
                    mask=driver[sl]==j0
                    d=diff[sl][mask]
                    emit('sources',**info,condition=state,n=sum(mask),crypto=sum(d[:,0]),v7=sum(d[:,1]),third=sum(d[:,2]),net=d.sum(),
                      netChange=(old.series(x)-old.series(ref0))[l:r][mask].sum(),heldOver=n(owed[mask]),able=n(passive[mask]))
            for i,(st,f,w) in enumerate(zip(driver,active,cash)):
                emit('flows',cost=c,key=key,date=dates[i+CUT],frozen=states[st],growthC=f[0],growthV=f[1],needC=f[4],needV=f[5],
                 held=w[0],netToReturn=w[1],received=w[5],short=w[1]-w[5],pauseRaw=f[25],extraCut=f[26],cashCut=max(0.,f[23]-f[20]),passive=f[22],
                 originalC=f[16],originalV=f[17],revisedC=f[18],revisedV=f[19],stress=actual[i],overlap=overlap0[i])
        for ph,(l,r)in spans.items():
            L=lambda k:float(np.log(z.metric(get(c,k),l,r)['multiple']/z.metric(ref0,l,r)['multiple']))
            for k,i,t in [('29','27','28'),('33','29','32'),('34','30','32')]:
                emit('joint',cost=c,phase=ph,key=k,left=i,right=t,leftLog=L(i),rightLog=L(t),bothLog=L(k),cross=L(k)-L(i)-L(t))
    for key in candidate:
        near=[k for k in spec if k in [key+'d1',key+'d5']]
        emit('screen',key=key,version=names[key],preserved=preserved(key),low=lower(key),pre=lower(key,'pre'),post=lower(key,'post'),
             neighbors=len(near),calmarWins=sum(lower(k)>lower('D')for k in near),allGates=sum(preserved(k)for k in near),qualified=False)
    score_family(emit,[*targets(),'D'])
    for name,rows in results.items():tab(A/(name+'.csv'),rows)
    done(A,selected=targets(),preserved=[k for k in candidate if preserved(k)])
if __name__=='__main__':
    try:audit()
    except Exception as err:fail(A,err);raise
