"""J54 paired funding counterfactual. Keep the reference capital plan, rerun actual crypto fills."""
from .z8_j54_run import *
lockpath=root.with_name('z8-j54-locked_20261225')
def run():
    lockpath.mkdir(exist_ok=True)
    p=read_json(runpath/'protocol.json')
    p.update(strategy_id='Z8.J54-locked@0.1.0',variants={f'Z8.J54-fixedfunds-{k[3:6]}@0.1.0':k for k in probe},
       data_visibility=dict(parent=verified(runpath),code=digest(Path(__file__))),
       scoring='事后反事实，不可直接实盘。给原资金分配器输入J01前收模拟加密库存，逐日核对预留、倍率、V7和第三仓。加密执行仍按各自真实模拟库存与分档限制。监控候选旧仓高于参考的日数，不能据此主张可提前使用任何卖出余量。')
    freeze(lockpath,p)
    z=dict(np.load(runpath/'paths.npz'));ds=z['dates'].tolist()
    ix={(r['cost'],r['key']):i for i,r in enumerate(data(runpath,'metrics'))if r['scenario']=='normal'}
    boot(state())
    stats=[];nav=[];cal=[];book=[]
    needle='shadow[:4]=np.maximum(shadow[:4],prior_sol)'
    code=bind_engine()
    assert code.count(needle)==1
    code=code.replace(needle,'shadow[:4]=reference[i-1]')
    for c in cost:
        j=ix[c,j1];base=z['book'][j]
        glue=SimpleNamespace(**(vars(guard24)|dict(reference=z['hold'][j])))
        paired=locally(engine,guard24=glue,bind_engine=lambda:code)
        for k in probe:
            y=paired(c,k)
            d=diagnostics(y,c,size);b=d['book']
            np.testing.assert_allclose(b[:,[2,3,4,5,7,23,24]],base[:,[2,3,4,5,7,23,24]],rtol=0,atol=1.e-7)
            if k==j1:np.testing.assert_array_equal(y.nav,z['nav'][j])
            nav.append(y.nav);cal.append(y.calendar);book.append(b)
            for tag,l,h in spans:
                rel=lambda u:(u[h]/u[l])/(z['nav'][j,h]/z['nav'][j,l])-1
                gap=b[l:h,6]-base[l:h,6]
                stats.append(dict(cost=c,key=k,phase=tag,actual=rel(z['nav'][ix[c,k]]),locked=rel(y.nav),cash=(b[l:h,1]-base[l:h,1]).sum(),
                  more=sum(gap>1.e-6),peak=max(gap),calmar=gate.engine.nav_stats(y.nav[l:h+1],ds[l:h+1])['calmar']))
    rowsave(lockpath,'summary.csv',stats)
    store(lockpath/'paired.npz',dates=ds,nav=np.stack(nav),cal=np.stack(cal),book=np.stack(book))
    finish(lockpath,dict(count=len(nav),forward=0));print(verified(lockpath))
if __name__=='__main__':run()
