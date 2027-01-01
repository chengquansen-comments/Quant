"""Descriptive pair audit on pre-registered simulations, never used in selection."""
import sys
sys.setrecursionlimit(4500)
from .z8_mts_risk import *
extra=home/'09-contrast'
sources=[priorQ.home/'04c-diagnostics',priorQ.home/'04b-slow',priorR.home/'05-stress',priorR.home/'00b-delay']
def cross():
    if check(extra):return
    assert all(check(p) for p in rounds+[pressureN])
    k=subject()
    pairs=[('184E','177C'),('184B','184E'),('185M','177C'),('185EM','185M'),('185EM','184E'),('186F','177C'),('186EF','186F'),('186A','185EM'),('186A','186EF'),('187S','186EF'),('187L','186EF'),('187D','186A')]
    pairs+=list(dict.fromkeys((q,h)for q in [k,'185EM']for h in ['177C','180C-30','180C-45']))
    freeze(extra,'187-contrast',[*rounds,pressureN,*sources],dict(pairs=pairs,selected=k,role='查看常规路径后追加分解，所有曲线沿用原封存。与25%和30%同延迟、同卖慢对比。按原分段撤掉对数增量为事后诊断，不代替逐笔反事实。两项同时开启的交互用四条对数终值的差中差。'))
    rows=[];effects=[];parts=[];stress=[]
    for c in costs:
        for mode in ['raw','risk']:
            paths={j:pair_path(c,j,False,mode) for j in [*anchors,*models]}
            logs={j:np.log(x['nav'])for j,x in paths.items()}
            for j,h in pairs:
                x0=paths[j];x1=paths[h]
                qlog=logs[j]-logs[h]
                for ph in ['full','pre','post','late','design']:
                    l,r=segments[ph]
                    rel=qlog[r]-qlog[l]
                    q=metric(x0,x1,l,r);orig=metric(x1,x1,l,r)
                    assert abs(np.expm1(rel)-q['relative'])<1.e-8
                    impact=S*(x0['rows'][l:r,:3]-x1['rows'][l:r,:3]).sum(0)
                    rows.append(dict(cost=c,key=j,ref=h,series=mode,phase=ph,coin=impact[0],semiDelta=impact[1],thirdDelta=impact[2],dDD=q['dd']-orig['dd'],dCAGR=q['cagr']-orig['cagr'],dSort=q['sortino']-orig['sortino'],**q))
                delta=np.array([qlog[r]-qlog[l]for l,r in breaks]);total=qlog[-1]-qlog[0]
                pos=sorted((v for v in delta if v>1.e-10),reverse=True)
                assert abs(total-sum(delta))<1.e-8
                effects.append(dict(cost=c,key=j,ref=h,series=mode,total=np.expm1(total),n=len(pos),negative=sum(delta[delta<0.]),top3=sum(pos[:3])/sum(pos)if pos else None,remove1=np.expm1(total-sum(pos[:1])),remove3=np.expm1(total-sum(pos[:3]))))
            for ph in ['full','pre','post','late','design']:
                l,r=segments[ph]
                def gain(j):return logs[j][r]-logs[j][l]
                for tag,j,h,f in [('EM','185EM','184E','185M'),('EF','186EF','184E','186F')]:
                    parts.append(dict(cost=c,series=mode,phase=ph,term=tag,both=gain(j)-gain('177C'),first=gain(h)-gain('177C'),second=gain(f)-gain('177C'),interaction=gain(j)-gain(h)-gain(f)+gain('177C')))
            for scene in ['single','slow']:
                cur=only(table(pressureN,'scenes-'+c),key=k,phase='full',case=scene,series=mode)
                low=only(table(sources[2],'scenes-'+c),key='180C-30',phase='full',case=scene,series=mode)
                if scene=='single':
                    if mode=='raw':base=only(table(sources[3],'delay-'+c),key='177C')
                    else:base=only(table(sources[0],'extra-'+c),key='177C',phase='full',case='single')
                else:base=only(table(sources[1],'scenarios'),key='177C',cost=c,phase='full',case='slow',series=mode)
                for h,ref in [('177C',base),('180C-30',low)]:
                    stress.append(dict(key=k,ref=h,case=scene,cost=c,series=mode,relative=float(cur['multiple'])/float(ref['multiple'])-1.,excessCM=float(cur['calmar'])-float(ref['calmar']),dDD=float(cur['dd'])-float(ref['dd']),pressure=cur['pressure'],refPressure=ref.get('pressure',ref.get('peak13'))))
    for name,items in [('pairs',rows),('events',effects),('interactions',parts),('stress',stress)]:save(extra,name,items)
    end(extra,'只作归因，换仓重演另存。',selected=k)
if __name__=='__main__':cross()
