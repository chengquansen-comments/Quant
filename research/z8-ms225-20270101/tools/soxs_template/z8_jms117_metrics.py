"""Audited risk-matched, raw and fixed-prefix counterfactuals."""
from .z8_jms117_verify import *
from . import z8_jms108_audit as past,z8_jms117_verify as controls0
from . import z8_jms108_heritage_r1 as lineage
rb=a.rb
M0=root/'06-metrics'
compute_stats=a.a.m.d.locally(past.assess,segments=clock)
trials={**fixed,**simple}
def serial(k):
    i,j,rm=config(k)
    return dict(key=k,version=ids[k],signal=rules.signals[i],budget=rules.actions[j],remove='、'.join(sorted(rm)),label=rules.drops[int(k[1:])-1]if k in simple else rules.signals[i]+'＋'+rules.actions[j])
def comparebase(x,ref):
    y={key:x[key] for key in ['nav','cal','rows','turn']}
    return dict(y,nav=np.r_[ref['nav'][:cut],x['nav'][cut:]/x['nav'][cut]*ref['nav'][cut]],
                cal=np.r_[ref['cal'][:days[cut]],x['cal'][days[cut]:]/x['cal'][days[cut]]*ref['cal'][days[cut]]],
                rows=np.r_[ref['rows'][:cut],x['rows'][cut:]],turn=np.r_[ref['turn'][:cut],x['turn'][cut:]])
def earlyrisk(x):
    u=x['early']
    goal=u[:,24:31];held=u[:,31:38]
    gross=np.maximum(abs(held),abs(goal))+np.minimum(abs(held),abs(goal))*(held*goal<0)
    gross[:,4:]=np.maximum(gross[:,4:],abs(u[:,42:45]))
    risk=a.a.guard.pressures(gross*np.sign(-a.a.guard.g.SEVERE),x['rows'][:cut,7],1.3,.45,.15)
    return risk
def attrib(tab,c,k,x,b):
    w=intent(c,k);old=intent(c,B);delta=(w-old)[:-1]
    for ph,(l,h)in clock.items():
        sl=slice(l,h);candidate=x['rows'][sl];base=b['rows'][sl]
        q=candidate[:,:3]-base[:,:3]
        fac=candidate[:,4:7].mean(0)/np.maximum(1e-10,base[:,4:7].mean(0))
        reserved=(1-candidate[:,7])/(1-base[:,7])
        same=base[:,:2].sum(1)*reserved+base[:,2]
        nom=base[:,:3]*fac
        ticket=delta[sl]
        tab['attribution'].append(dict(key=k,cost=c,phase=ph,changed=sum(abs(ticket).max(1)>1e-10),
             btcDays=sum(abs(ticket[:,0])>1e-10),exitDays=sum((w[sl,1:].sum(1)<1e-10)&(old[sl,1:].sum(1)>1e-10)),
             crypto=q[:,0].sum()*S,semi=q[:,1].sum()*S,third=q[:,2].sum()*S,nominal=(1+candidate[:,:3].sum(1)).prod()/(1+nom.sum(1)).prod()-1,
             nominalResidual=max(abs((base[:,4:7]*fac).mean(0)-candidate[:,4:7].mean(0))),reserve=(1+candidate[:,:3].sum(1)).prod()/(1+same).prod()-1,
             reserveResidual=max(abs((1-base[:,7])*reserved-(1-candidate[:,7]))),usedDiff=candidate[:,7].mean()-base[:,7].mean(),
             beforeMean=ticket[:,1:].sum(1).mean(),cryptoDiff=candidate[:,4].mean()-base[:,4].mean()))
    late=checks.trade(x)
    h=earlyrisk(x);q=a.pair.sheet(dict(x,nav=x['nav'][cut:]),1.3)
    stress=np.maximum.reduce([q[j]for j in ['equity','fixed','submission','decision']])
    tab['execution'].append(dict(key=k,cost=c,**late,earlyFees=x['earlyrows'][:,11].sum()*S,bridge=sum(x['bridge'])*S,
                       earlyPeak=max(h),earlyHits=sum(h>=1),peak=max(stress),hits=sum(stress>=1)))
    if k not in reps():return
    r=np.diff(x['nav'])/x['nav'][:-1]
    for i in range(N):
        p=i-cut
        tab['journal'].append(dict(key=k,cost=c,day=dates[i],settle=dates[i+1],proxy=int(i<cut),rawTotal=sum(w[i]),baseTotal=sum(old[i]),
            desiredBTC=w[i,0],desiredETH=w[i,1],desiredSOL=w[i,2],desiredHYPE=w[i,3],goalTotal=sum(x['goal'][p,:4])if p>=0 else sum(x['early'][i,24:28]),
            held=x['rows'][i,4],semi=x['rows'][i,5],third=x['rows'][i,6],reserve=x['rows'][i,7],daily=r[i],log=np.log(x['nav'][i+1]*b['nav'][i]/(b['nav'][i+1]*x['nav'][i])),
            pending=sum(x['approval'][p,38:42])if p>=0 else 0.))
def decompose(tab,c,k,mode,x,b):
    info=fitinfo()[c,k]
    fac=float(info['scale'])if mode=='risk'else 1.
    baseline0=float(info['base'])if mode=='risk'else 1.
    w=intent(c,k)
    err=np.max(abs(pre_v(x)-pre_v(b)))
    assert err<1.e-10
    for ph,(l,r) in clock.items():
        y=x['rows'][l:r];q=b['rows'][l:r]
        ids0=slice(max(0,l-cut),r-cut)
        if r>cut:
            vx=x['goal'][ids0,4:];vb=b['goal'][ids0,4:]
            amt=abs(vx).sum(1).mean()-abs(vb).sum(1).mean()
            diff=np.mean(np.abs(vx-vb).sum(1))
        else:amt=diff=None
        s0=(y[:,:3]-q[:,:3]).sum(0)*S
        tab['isolation'].append(dict(cost=c,key=k,mode=mode,phase=ph,v7error=err,cryptoFactor=fac,refFactor=baseline0,
            cryptoCash=s0[0],v7Cash=s0[1],thirdCash=s0[2],v7Shift=y[:,5].mean()-q[:,5].mean(),
            cryptoShift=y[:,4].mean()-q[:,4].mean(),actualTargetChange=amt,meanAbsTargetChange=diff,
            thirdShift=y[:,6].mean()-q[:,6].mean(),reserveShift=y[:,7].mean()-q[:,7].mean()))
    if k in diag and mode=='risk':
        prior,b0=h.riskpair(c,k)
        for ph,(l,r)in clock.items():
            old=a.metric(prior,b0,l,r);new=a.metric(x,b,l,r)
            tab['oldcalibration'].append(dict(key=k,cost=c,phase=ph,oldCM=old['calmar'],newCM=new['calmar'],
             oldYear=old['cagr'],newYear=new['cagr'],oldDD=old['dd'],newDD=new['dd'],
             cryptoCash=(x['rows'][l:r,0]-prior['rows'][l:r,0]).sum()*S,v7Cash=(x['rows'][l:r,1]-prior['rows'][l:r,1]).sum()*S,
             v7Change=x['rows'][l:r,5].mean()-prior['rows'][l:r,5].mean(),oldRelative=old['relative'],newRelative=new['relative']))
def run():
    if (M0/'results.json').exists():return check(M0)
    for p in [D,I,P,L,E]:check(p)
    writestage(M0,'metrics',[P,E,M,MX,bd],dict(method='110项原始与等风险配对，另列母版代理未变的同窗反事实。按14组、年、63期及126/252首尾统计，同预留与静态同名义仅用于归因。早段压力是承诺量日级估计，不能替代真实合约分钟重演。',script=digest(Path(past.__file__))),__file__)
    tab=defaultdict(list);matrix={};ranked={};labels=[*refs,*trials]
    for c in costs:
        matrix[c]=np.zeros((N,len(labels)))
        ref=host(c)
        for i,k in enumerate(labels):
            x,b=retrieve(c,k);matrix[c][:,i]=np.diff(x['nav'])/x['nav'][:-1]
            np.testing.assert_allclose(matrix[c][:,i],x['rows'][:,:3].sum(1),atol=1e-10,rtol=0)
            if k in trials or k in diag:
                attrib(tab,c,k,x,b)
                no=comparebase(x,b);tab['unchanged'].append(dict(key=k,cost=c,**a.metric(no,b,0,N)))
            for style in (['raw','risk'] if k in trials or k in diag else ['raw']):
                y,u=riskpair(c,k) if style=='risk' else (x,b)
                compute_stats(tab,c,k,y,u,style)
                if k not in [B,J]:decompose(tab,c,k,style,y,u)
                if style=='risk':
                    assert abs(a.metric(y,u,0,train)['calmar']-float(fitinfo()[c,k]['cm']))<1.e-8
            if i%35==0:print(c,i,flush=True)
    for k in reps():
        for mode in ['raw','risk']:
            vals=[]
            for c in costs:
                y,b=riskpair(c,k)if mode=='risk'else retrieve(c,k)
                vals.append(np.diff(np.log(y['nav']/b['nav'])))
            past.sample(tab,k,mode,np.stack(vals,1))
    ix={(r['key'],r['cost'],r['mode'],r['phase']):r for r in tab['metrics']}
    exe={(r['key'],r['cost']):r for r in tab['execution']}
    for k in trials:
        rec=serial(k)|dict(chosen=int(k in reps()),match=min(int(fitinfo()[c,k]['matched'])for c in costs),daily=sum(exe[k,c]['hits']for c in costs))
        for mode in ['raw','risk']:
            for ph in ['design','late','post','actual','proxy','full']:
                rr=[ix[k,c,mode,ph]for c in costs]
                h=mode+'_'+ph
                rec[h]=min(y['calmar']for y in rr);rec[h+'CM']=min(y['excessCM']for y in rr)
                for short,get in [('CAGR',lambda u:u['cagr']/u['refYear']-1 if u['refYear']>0 else np.nan),
                     ('points',lambda u:u['cagr']-u['refYear']),('MDD',lambda u:1.-u['dd']/u['refDD']),('saved',lambda u:u['refDD']-u['dd'])]:
                    rec[h+short]=min(get(row)for row in rr)
            for c in costs:
                s0=ix[k,c,mode,'full']
                for field in ['cagr','dd','turn','calmar','relative','refCM','refYear','refDD','multiple','n20','d20','sortino']:
                    rec[mode+'_'+c+'_'+field]=s0[field]
            t=mode+'_full'
            rec[mode+'RelativePass']=int(rec[t+'CAGR']>=1. and rec[t+'MDD']>=.05)
            rec[mode+'PointPass']=int(rec[t+'points']>=1. and rec[t+'saved']>=.05)
        tab['ranking'].append(rec)
    tab['ranking'].sort(key=lambda r:-r['risk_full'])
    for k in [*trials,*diag]:
        for c in costs:
            p,tag=resolve(c,k)
            file=p/f'{c}-{tag}.json'
            rec=read(file)
            for f0,sha in rec['files'].items():assert digest(p/f0)==sha
            for row in rec['handover']:tab['handover'].append(dict(row,version=k))
    for name,lines in tab.items():
        if lines:csvout(M0,name,lines)
    z.store(M0/'returns.npz',keys=np.array(labels),**matrix)
    done(M0,chosen=reps(),count=len(trials))
if __name__=='__main__':
    try:run()
    except Exception:fail(M0);raise


