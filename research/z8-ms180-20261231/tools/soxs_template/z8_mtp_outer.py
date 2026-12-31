"""Nested evaluation with fully continuous strategy state and stock obligations."""
from .z8_mtp_select import *
from .z8_mtp_dynamic_r2 import timed
def rules(scheme,method,c,typ):
    flow=[B]*1300;sizes=[1.075]*1300
    periods=pick(table(lock,'schedule'),scheme=scheme,method=method,cost=c)
    assert len(periods)==5
    cursor=777
    for p in periods:
        i,j=int(p['i']),int(p['j'])
        assert int(p['r'])+21==i==cursor and dates[i]==p['start'] and j<=N
        flow[i-cut:j-cut]=[p['key']]*(j-i)
        if typ=='risk':sizes[i-cut:j-cut]=[float(p['scale'])]*(j-i)
        cursor=j
    assert cursor==N and len(flow)==len(sizes)==1300
    return flow,sizes,periods
def inspect_outer(c):
    tab=defaultdict(list);cache={}
    bo=bank(c,B)
    for scheme in ['expand','roll']:
        for method in ['mother','nested','point','platform','ensemble','worst']:
            for typ in ['risk','raw']:
                flow,sizes,periods=rules(scheme,method,c,typ)
                sig=tuple(zip(flow,sizes))
                if sig not in cache:
                    code=f'{scheme}-{method}-{typ}'
                    if max(sizes)==min(sizes):
                        x,q,m=branch(c,code,route=flow)
                    else:x,q,m=timed(c,code,flow,sizes)
                    np.testing.assert_allclose(x['nav'][:778],bo['nav'][:778],atol=1.e-10,rtol=1.e-11)
                    for name in ('goal','rights','core','book','approval'):
                        np.testing.assert_allclose(x[name][:777-cut],bo[name][:777-cut],atol=1.e-7,rtol=1.e-10)
                    assert sum(m['minutes'])==2723100
                    z.capital(x,'normal')
                    total=downside(x,m)[1]
                    z.store(walk/(c+'-'+code+'.npz'),**x,stress13=total,scaleUsed=np.asarray(sizes),routeUsed=np.asarray(flow))
                    cache[sig]=(x,code,total)
                    print(c,code,flush=True)
                x,code,stress=cache[sig]
                if method=='mother':
                    if typ=='risk':rm=x
                    else:rr=x
                m=rm if typ=='risk' else rr
                for idx,p in enumerate(periods):
                    i,j=int(p['i']),int(p['j'])
                    tab['folds'].append(dict(cost=c,scheme=scheme,method=method,series=typ,fold=idx,chosen=p['key'],scale=p['scale']if typ=='risk'else 1.075,matched=p['matched']if typ=='risk'else '',fitGap=p['gap']if typ=='risk'else '',fromDay=dates[i],toDay=dates[j],penalty=sum(stress[i-cut:j-cut]>=1.),base=cm(bo['nav'],i,j),mother=cm(m['nav'],i,j),candidate=cm(x['nav'],i,j),multiple=x['nav'][j]/x['nav'][i],refMultiple=bo['nav'][j]/bo['nav'][i],parentMultiple=m['nav'][j]/m['nav'][i]))
                for ph,i,j in [('walk',777,N),('pre',777,1091),('post',1091,N),('late',train,N)]:
                    q=metric(x,bo,i,j);ref=metric(bo,bo,i,j);base=metric(m,m,i,j)
                    tab['metrics'].append(dict(cost=c,scheme=scheme,method=method,series=typ,case=code,phase=ph,start=dates[i],end=dates[j],n=j-i,vsParent=q['multiple']/base['multiple']-1,refCM=ref['calmar'],parentCM=base['calmar'],refDD=ref['dd'],parentDD=base['dd'],refCAGR=ref['cagr'],parentCAGR=base['cagr'],hits=sum(stress[i-cut:j-cut]>=1.),peakRisk=max(stress[i-cut:j-cut]),changes=sum(flow[a]!=flow[a-1]for a in range(i-cut,j-cut)),matched=sum(int(p['matched'])for p in periods),vol=vol(x,i,j),baseVol=vol(bo,i,j),**q))
                for i in range(777,N+1):
                    tab['nav'].append(dict(cost=c,scheme=scheme,method=method,series=typ,i=i,day=dates[i],nav=x['nav'][i],ref=bo['nav'][i],parent=m['nav'][i]))
    for k,v in tab.items():save(walk,k+'-'+c,v)
def run():
    if check(walk):return
    assert check(lock)
    freeze(walk,'176-nested',[lock,grid],dict(selected=subject(),methods=elected(),commonStart=dates[777],notes='所有外层方法在 777 期前使用同一正式版账本。第 777 个收益结束后按冻结折表配置下一期，最后一折128期。母版同一开账切入，不跨折重置。两成本分别应用该折训练内的倍率，保留不达标折。连续调拨、持仓、费用、在途和换参换手通过全量重演。完全相同的时序只回放一次。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(inspect_outer,costs))
        end(walk,'内外各折按日志重新选择，无事后切换到胜出方法。',selected=subject())
    except Exception as e:failed(walk,e);raise
if __name__=='__main__':run()
