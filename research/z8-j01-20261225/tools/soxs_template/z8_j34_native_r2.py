"""Native-window check with actual inventory retained under fixed-size settlement."""
from .z8_j34_run import *
from . import z8_j34_run as sim
failed_native=nativepath
nativepath=root.with_name('z8-j34-36-native-r2_20261225')
def corrected():
    code=bind_engine()
    old='if prior_v is not None:'
    assert code.count(old)==1
    return code.replace(old,"if prior_v is not None and mult[at-1]<1.:")
def run():
    write_frozen(failed_native/'failed_run.json',dict(strategy_id='Z8.J34-J36-native',protocol_sha256=digest(failed_native/'protocol.json'),error='未限额日错误使用未缩放V7计划额，原生基线未通过，最大指数差11.82U以内。仅在前期确有限额时保留影子占用，未限额日用原生实际库存。'))
    replay=locally(sim.engine,bind_engine=corrected)
    nativepath.mkdir(exist_ok=True)
    p=read_json(runpath/'protocol.json')
    p.update(strategy_id='Z8.J34-J36-native-r2',windows=['2026-07-29','2026-12-10'],data_visibility=dict(prior=digest(failed_native/'failed_run.json'),parent=digest(runpath/'protocol.json'),baseline=verified(extra),panel=verified(du.panel.out),code=digest(Path(__file__)),masks={c:digest(runpath/(c+'_signals.npz'))for c in cost}))
    freeze(nativepath,p)
    nt.prepare_native();rows=[];curves=[];day=[]
    for c in cost:
        raw=readw(home,c,'dyn25');du.control[c]={'dyn25':raw}
        for k in new:
            w=raw.copy();w[:-1,:4]*=masks(c)[k][:,:4]
            du.control[c][k]=w
    for c,k in product(cost,probe):
        fn,fees=nt.exec_fn('liquid');fees[0]=nt.ctx[c].fee
        a,t=replay(c,k,native=(nt.sl,nt.dates,nt.tape,nt.ctx[c],fn,size))
        nav=a['nav'];q=a['calendar'];curves.append(nav);day.append(q)
        if k==j1:
            j=next(i for i,v in enumerate(data(extra,'native'))if(v['cost'],v['key'])==(c,k))
            with np.load(extra/'native.npz')as z:
                np.testing.assert_array_equal(nav,z['nav'][j])
                np.testing.assert_array_equal(q,z['cal'][j])
        assert len(nav)==95
        item=dict(cost=c,key=k,start=nt.dates[0],end=nt.dates[-1],total=nav[-1]/size-1,dd=max(1-q/np.maximum.accumulate(q)),cash=a['raw'].sum())
        for l,r,s in [(0,4,'crypto'),(4,7,'v7')]:
            orders=[v for v in a['requests']if l<=v[2]<r];req=sum(abs(v[6])*v[7]for v in orders)
            item[s+'_fill']=sum(v[8]*v[7]for v in orders)/req if req else None
        req=sum(v['request']for v in t)
        rows.append(dict(item,third_fill=sum(v['matched']for v in t)/req if req else None))
    rowsave(nativepath,'native.csv',rows)
    store(nativepath/'native.npz',dates=nt.dates,nav=np.stack(curves),cal=np.stack(day))
    finish(nativepath,dict(count=len(rows),forward=0));print(verified(nativepath))
if __name__=='__main__':run()
