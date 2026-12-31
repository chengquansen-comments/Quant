"""MS183 supporting diagnostics. Locked higher-cap representatives, not a new selection."""
from .z8_mtr_risk import *
from . import z8_mtq_risk as stressQ
def scenario(c,k,sc,use):
    alpha=1.075 if use=='raw'or k==B else float(fit(c,k)['scale'])
    if sc=='normal':
        if k==B:return normal(c,k)
        if k==P:return oldcase(c,'normal',use)
        return pair_path(c,k,False,use),minutes(c,k,use)
    if k in ctrl:return older(c,k,sc,use)
    if k in anchors:
        suffix='slow' if alpha==1.075 else 'slowfit'
        return load(file(pathN(k),c,k,suffix)),load(pathN(k)/f'{c}-{k}-{suffix}-minutes.npz')
    suffix=k if alpha==1.075 else k+'-risk'
    source=pressureN if k==subject()else lagR
    return load(file(source,c,suffix,sc)),load(source/f'{c}-{suffix}-{sc}-minutes.npz')
def groupR():
    return list(dict.fromkeys([*controls,*elected()]))
def workerH(c):
    for k in elected()[:3]:
        if k==subject():continue
        for scale in sorted({1.075,float(fit(c,k)['scale'])}):
            p=k if scale==1.075 else k+'-risk'
            for sc in ('slow','single','half3'):
                if sc!='slow' and scale==1.075 and float(fit(c,k)['scale'])!=1.075:continue
                x,t,m=replayN(c,k,spec(k),officialM(c),scale,sc)
                persist(lagR,c,p,sc,x,t,m)
    scores=[];extra=[]
    for k in groupR():
        for use in ['raw','risk']:
            x0,_=scenario(c,k,'normal',use)
            for sc in ['normal','slow']:
                x,m=scenario(c,k,sc,use)
                ref,_=scenario(c,B,sc,use);p,_=scenario(c,P,sc,use)
                assert sum(m['minutes'])==2723100
                np.testing.assert_allclose(x['nav'][1:]/x['nav'][:-1]-1,x['rows'][:,:3].sum(1),atol=1.e-10)
                assert np.min(x['decision'][:,22]-np.maximum(x['third'],x['prior']))>-1.e-9
                assert np.min(x['room'][:,4]-x['prior'])>-1.e-9
                _,v=downside(x,m)
                q=pair.sheet(dict(x,nav=x['nav'][cut:]),1.5)['fixed']
                for ph in ['full','pre','post','late','design']:
                    i,j=segments[ph];sl=slice(max(i-cut,0),j-cut)
                    info=metric(x,ref,i,j);base=metric(p,p,i,j)
                    parent=next((u for u in anchors if spec(k).mode==spec(u).mode),P)
                    lhs=scenario(c,parent,sc,use)[0]
                    vs=lambda a:info['multiple']/(a['nav'][j]/a['nav'][i])-1
                    scores.append(dict(key=k,cost=c,case=sc,series=use,phase=ph,parent=parent,vs25=vs(lhs),vsParent=vs(p),own=vs(x0),refCM=metric(ref,ref,i,j)['calmar'],parentCM=base['calmar'],pressure=max(v[sl]),hits=sum(v[sl]>=1.),heavy=sum(q[sl]>=1.),above=sum(x['approval'][sl,11:13].max(1)>1.25000001),**info))
        if k not in elected()[:3] or k==subject():continue
        for sc in ['single','half3']:
            x,m=scenario(c,k,sc,'risk')
            ref=basic(c,B,sc)[0];p=oldcase(c,sc,'risk')[0]
            _,v=downside(x,m)
            extra.append(dict(cost=c,key=k,case=sc,hits=sum(v>=1.),pressure=max(v),vs168=x['nav'][-1]/p['nav'][-1]-1.,**metric(x,ref,0,N)))
    save(lagR,'slow-'+c,scores)
    if extra:save(lagR,'probe-'+c,extra)
def run():
    if check(lagR):return
    assert check(pressureN)
    freeze(lagR,'183-exit',[*rounds,pressureN,priorQ.lagQ,priorSlow],dict(models=groupR(),related='三条开发期代表和精简版同窗卖出半量，另按相同开发倍率，验证各代表延迟及第三仓半量。未据此改变选择。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(workerH,costs))
        end(lagR,'旧仓退出只按实际完成数量释放。',selected=subject())
    except Exception as e:failed(lagR,e);raise
if __name__=='__main__':run()
