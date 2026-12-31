"""MS177-179. Paired release attribution with and without persistent exit delays."""
from .z8_mtq_risk import *
def scenario(c,k,case,series):
    if k in ctrl:
        if case=='normal':
            if k==B or series=='raw':return normal(c,k)
            return oldcase(c,'normal','risk')
        return older(c,k,case,series)
    path=pathN(k)
    change=series=='risk' and float(fit(c,k)['scale'])!=1.075
    suffix=('matched'if change else'raw')if case=='normal'else ('slowfit'if change else 'slow')
    return load(file(path,c,k,suffix)),load(path/f'{c}-{k}-{suffix}-minutes.npz')
def collect(t,c):
    v0=priorN
    for use in ('raw','risk'):
        for k in [B,P,*trials]:
            anchor,mm=scenario(c,k,'normal',use)
            for case in ['normal','slow']:
                x,mm=scenario(c,k,case,use);ref,_=scenario(c,B,case,use);mom,_=scenario(c,P,case,use)
                if k not in ctrl and use=='risk' and float(fit(c,k)['base'])!=1.075:
                    ref=load(file(pathN(k),c,k,'matched'if case=='normal'else 'slowfit'))
                assert sum(mm['minutes'])==2723100
                assert max(mm['submit_error'])<1.e-5 and max(mm['close_error'])<1.e-5
                parts,v=downside(x,mm);heavy=pair.sheet(dict(x,nav=x['nav'][cut:]),1.5)['fixed']
                z.capital(x,'normal')
                np.testing.assert_allclose(x['nav'][1:]/x['nav'][:-1]-1,x['rows'][:,:3].sum(1),atol=1.e-9)
                np.testing.assert_array_equal(x['rights'][1:,:7],x['rights'][:-1,7:14])
                reserve=x['room'][:,4];prior=x['prior'];goal=x['third'];owed=x['decision'][:,22]
                assert np.min(owed-np.maximum(prior,goal))>-1.e-8 and np.min(reserve-prior)>-1.e-8
                actual=x['approval'][:,11:13].max(1);parent=mom['approval'][:,11:13].max(1)
                base=anchor['approval'][:,11:13].max(1)
                blocked=(mom['room'][:,4]>1.e-10)&(mom['prior']>1.e-10)&(mom['third']<=1.e-10)
                gate=x.get('recordQ',np.zeros((1300,23))).copy()
                # The simulator calls the policy in a preliminary crypto reference and
                # then the final book. On the fast return only cols 3:10 are refreshed.
                # Use the explicit final call flag and verify it against final obligations.
                if k not in ctrl:
                    activeBranch=gate[:,9]>0.
                    np.testing.assert_array_equal(activeBranch,reserve>1.e-10)
                    hidden=(~activeBranch)&(gate[:,16]>0.)
                    t['log_check'].append(dict(key=k,cost=c,case=case,series=use,stale=int(sum(hidden)),days='|'.join(dates[cut+i] for i in np.flatnonzero(hidden))))
                    gate[~activeBranch,16:23]=0.
                    expected={'legacy':(prior>1.e-10)&(goal<=1.e-10),'exit':(prior>1.e-10)&(goal<=1.e-10),'simple':(prior>1.e-10)&(goal<=1.e-10),'reduce':prior>goal+1.e-10,'pool':activeBranch,'direct':activeBranch}
                    np.testing.assert_array_equal(gate[:,16]>0,expected[spec(k).mode]&activeBranch)
                end=x['book']
                gross=abs(x['core']).sum(1)
                delta=(x['rows'][cut:,:3]-mom['rows'][cut:,:3])*S
                active=gate[:,16]>0
                contribution=np.diff(np.log(x['nav'][cut:]/mom['nav'][cut:]))
                if k not in ctrl:
                    assert np.allclose(gate[:,6],owed,rtol=1.e-9)
                    assert not np.any((gate[:,16]>0)&(reserve<=1.e-10))
                    assert np.min(gate[:,22])>=-1.e-10 and np.max(gate[:,22])<=1.+1.e-10
                    for i in range(1300):
                        t['days'].append(dict(cost=c,key=k,series=use,case=case,day=dates[cut+i],prior=prior[i],goal=goal[i],owed=owed[i],reserve=reserve[i],eligible=int(active[i]),joint=gate[i,17],thirdStress=gate[i,18],before=gate[i,19],full=gate[i,20],increment=gate[i,21],release=gate[i,22],enhance=actual[i],parent=parent[i],nominal=gross[i],pressure=v[i],cash=sum(delta[i]),log=contribution[i]))
                for ph in ['full','design','late','pre','post','actual']:
                    l,h=segments[ph];sl=slice(max(l,cut)-cut,h-cut)
                    q=metric(x,ref,l,h);b=metric(ref,ref,l,h);m=metric(mom,mom,l,h)
                    extra=(actual>1.15000001)&(parent<=1.15000001)
                    ix=int(np.argmax(v[sl]))+sl.start
                    cash=delta[sl].sum(0)
                    weights=(1.-reserve[sl])/(1.-mom['room'][sl,4])
                    y0=mom['rows'][sl.start+cut:h]
                    ours=x['rows'][sl.start+cut:h]
                    held=np.prod(1.+ours[:,:3].sum(1))/np.prod(1.+weights*y0[:,:2].sum(1)+y0[:,2])-1
                    t['scenarios'].append(dict(cost=c,key=k,phase=ph,case=case,series=use,vsParent=q['multiple']/m['multiple']-1,parentCM=m['calmar'],parentDD=m['dd'],refCM=b['calmar'],refDD=b['dd'],own=q['multiple']/(anchor['nav'][h]/anchor['nav'][l])-1,vol=vol(x,l,h),volParent=vol(mom,l,h),residual=max(abs((1-mom['room'][sl,4])*weights-(1-reserve[sl]))),sameCash=held,high=sum(actual[sl]>1.15000001),extra=sum(extra[sl]),lost=sum(((actual<=1.15000001)&(parent>1.15000001))[sl]),highHold=sum(((actual>1.15000001)&blocked)[sl]),eligible=sum(active[sl]),approved=sum((active&(actual>1.00000001))[sl]),approvals=sum((active&(actual>1.15000001))[sl]),increase=sum((active&(actual>parent+1.e-8))[sl]),demand=sum((gate[sl,22]>1.e-10)),small=sum((blocked&(mom['prior']<.001)&extra)[sl]),reject=sum(x['approval'][sl,4]>0),avg=gross[sl].mean(),peak13=v[ix],day=dates[cut+ix],stage=max(parts,key=lambda j:parts[j][ix]),hits=sum(v[sl]>=1.),heavy=sum(heavy[sl]>=1.),meanThird=reserve[sl].mean(),debt=sum((prior>goal+1.e-10)[sl]),deltaC=cash[0],deltaS=cash[1],deltaT=cash[2],fees=end[sl][:,[14,16,17]].sum(),transfer=end[sl,16].sum(),fund=end[sl,15].sum(),**q))
                    for band,mask in [('exit',blocked),('small',blocked&(mom['prior']<.001)),('mid',blocked&(mom['prior']>=.001)&(mom['prior']<.01)),('large',blocked&(mom['prior']>=.01)),('active',mom['third']>1.e-10),('free',mom['room'][:,4]<=1.e-10)]:
                        a0=mask[sl];rr=delta[sl][a0].sum(0)
                        t['bands'].append(dict(cost=c,key=k,phase=ph,case=case,series=use,band=band,n=sum(a0),extra=sum(extra[sl][a0]),cash=sum(rr),coin=rr[0],semi=rr[1],third=rr[2],log=sum(contribution[sl][a0])))
                if case=='slow':
                    for yr in sorted({z0[:4]for z0 in dates[cut+1:]}):
                        sel=np.array([v0[:4]==yr for v0 in dates[cut+1:]])
                        t['years'].append(dict(cost=c,key=k,year=yr,series=use,relative=np.expm1(sum(contribution[sel])),extra=sum(extra[sel]),hits=sum(v[sel]>=1.)))
def run():
    if check(lagQ):return
    assert all(check(p)for p in rounds)
    freeze(lagQ,'179-exit-check',[*rounds,planN,priorSlow],dict(selected=subject(),revision='前置参考路径和实际模拟路径共用记录数组。实际未占用时，仅在归因中清除未被使用的前置附加日志，并按最终状态逐日复核。交易和净值不变。',detail='按原母版的目标零、旧仓正、预留未清分组。0.1%及1%残量分层仅事后归因，不豁免库存。实批增强、组合名义、收益和压力分开统计。同预留将母版双核单位可用资本收益按候选可用份额折算，保持母版第三仓净贡献，只作归因。'))
    try:
        t=defaultdict(list)
        for c in costs:collect(t,c)
        for key,data in t.items():save(lagQ,key,data)
        end(lagQ,'统计执行延误时的收益来源和重叠风险。',selected=subject())
    except Exception as e:failed(lagQ,e);raise
if __name__=='__main__':run()
