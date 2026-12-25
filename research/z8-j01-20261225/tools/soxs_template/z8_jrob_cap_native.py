from .z8_jrob_cap_run import *
from . import z8_jrob_cap_run as source
testdir=root.with_name('z8-jrob12-14-native_20261225')
short=probe
def native():
    nt.prepare_native()
    for c in cost:
        with np.load(home/f'{c}_targets.npz')as z:
            assert z['dates'].tolist()==du.dates
            du.control[c]=dict(zip(z['keys'].tolist(),z['targets']))
    older=data(original_audit.testdir,'native')
    rr=[];paths=[]
    for c,k in product(cost,short):
        for mode,amounts in [('liquid',nt.sizes),('thin',[100000])]:
            for amt in amounts:
                fn,fees=nt.exec_fn(mode);fees[0]=nt.ctx[c].fee
                a,t=engine(c,k,native=(nt.sl,nt.dates,nt.tape,nt.ctx[c],fn,amt))
                nav=a['nav'];v=a['calendar']
                days=np.array([(date.fromisoformat(d)-date.fromisoformat(nt.dates[0])).days for d in nt.dates])
                np.testing.assert_allclose(v[days],nav,rtol=1e-11)
                ret=nav[-1]/amt-1;dd=max(1-v/np.maximum.accumulate(v))
                if k in refs:
                    p=next(b for b in older if b['key']==k and b['cost']==c and int(b['seed'])==amt and b['mode']==mode and b.get('book','funded')=='funded')
                    np.testing.assert_allclose([ret,dd],[float(p['total']),float(p['dd'])],rtol=1e-9)
                req=sum(b['request'] for b in t)
                rr.append(dict(key=k,cost=c,mode=mode,seed=amt,total=ret,dd=dd,final=nav[-1],coverage=sum(b['matched']for b in t)/req if req else None,unfilled=max(b['over']/nav[i+1]for i,b in enumerate(t))))
                paths.append(nav)
        print('native',c,k,flush=True)
    rowsave(testdir,'native.csv',rr);store(testdir/'native.npz',dates=nt.dates,nav=np.stack(paths))

def run():
    testdir.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J12-14-native',capital=nt.sizes,windows=['2026-07-29','2026-12-10'],data_visibility=dict(parent=digest(root/'protocol.json'),code=digest(Path(__file__)),source=verified(original_audit.testdir),tape=verified(du.panel.out)))
    freeze(testdir,p);native()
    finish(testdir,dict(controls=refs,forward=0));print(verified(testdir))
if __name__=='__main__':run()
