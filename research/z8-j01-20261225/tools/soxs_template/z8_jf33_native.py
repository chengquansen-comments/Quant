"""Native-window check with actual inventory retained under fixed-size settlement."""
import sys
sys.setrecursionlimit(max(5000,sys.getrecursionlimit()))
from .z8_jf33_run import *
def run():
    nativepath.mkdir(exist_ok=True)
    p=read_json(runpath/'protocol.json')
    p.update(strategy_id='Z8.JF33-38-native',windows=['2026-07-29','2026-12-10'],data_visibility=dict(parent=digest(runpath/'protocol.json'),baseline=verified(extra),panel=verified(du.panel.out),code=digest(Path(__file__)),masks={c:digest(inp/(c+'.npz'))for c in cost}))
    freeze(nativepath,p)
    nt.prepare_native();rows=[];curves=[];day=[]
    for c,k in product(cost,probe):
        fn,fees=nt.exec_fn('liquid');fees[0]=nt.ctx[c].fee
        a,t=engine(c,k,native=(nt.sl,nt.dates,nt.tape,nt.ctx[c],fn,size))
        nav=a['nav'];q=a['calendar'];curves.append(nav);day.append(q)
        if k==j1:
            j=next(i for i,v in enumerate(data(extra,'native'))if(v['cost'],v['key'])==(c,k))
            with np.load(extra/'native.npz')as z:
                np.testing.assert_array_equal(nav,z['nav'][j])
                np.testing.assert_array_equal(q,z['cal'][j])
        if k==up:
            j=next(i for i,v in enumerate(data(earlier.nativepath,'native'))if(v['cost'],v['key'])==(c,k))
            with np.load(earlier.nativepath/'native.npz')as z:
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
