"""Independent ablation of the MS187L signal feed and execution checks, after screening."""
import sys
sys.setrecursionlimit(4500)
from .z8_mts_risk import *
from . import z8_mts_core as livecalc
light=home/'10-lean-check'
def run():
    if check(light):return
    assert all(check(p)for p in rounds)
    k='187L'
    freeze(light,'187L-verify',[*rounds,priorR.home/'05-stress'],dict(key=k,trainingChoice=subject(),test='已知主回测后，单独验证复用原票的MS187L。以全零数组代替三条收益势能，普通路径逐数组对照，另做原及配平延迟一期和加密半量。公式、时钟和成本不变。不得更改排名。'))
    try:
        data=[];equal=[]
        for c in costs:
            inner=officialM(c)
            with patch.object(livecalc,'signs',lambda c:np.zeros((1300,3,2))):
                for u0 in ['raw','risk']:
                    scale=1.075 if u0=='raw'else float(fit(c,k)['scale'])
                    for sc in ['normal','single','half']:
                        x,j,m=replayN(c,k,spec(k),inner,scale,sc)
                        if sc=='normal':
                            full=pair_path(c,k,False,u0)
                            mm=minutes(c,k,u0)
                            assert set(full)==set(x) and set(mm)==set(m)
                            for q in full:np.testing.assert_array_equal(full[q],x[q],err_msg=q)
                            for q in mm:np.testing.assert_array_equal(mm[q],m[q],err_msg=q)
                            equal.append(dict(key=k,cost=c,series=u0,fields=len(x),minuteFields=len(m),returns=N,minutes=sum(m['minutes'])))
                        else:persist(light,c,k+'-'+u0,sc,x,j,m)
                        ref=basic(c,B,sc)[0]
                        _,v=downside(x,m)
                        for ph in ('full','pre','post','late'):
                            a0,b0=segments[ph];sl=slice(max(a0-cut,0),b0-cut)
                            compare=only(table(priorR.home/'05-stress','scenes-'+c),key='180C-30',case=sc,phase=ph,series=u0)
                            q=metric(x,ref,a0,b0)
                            data.append(dict(key=k,cost=c,phase=ph,series=u0,case=sc,peak13=max(v[sl]),hits=sum(v[sl]>=1.),delta30=q['multiple']/float(compare['multiple'])-1,cm30=q['calmar']-float(compare['calmar']),**q))
        save(light,'probe',data);save(light,'equal',equal)
        end(light,'仅验证原有精简项，不改变决策。',selected='none')
    except Exception as e:failed(light,e);raise
if __name__=='__main__':run()
