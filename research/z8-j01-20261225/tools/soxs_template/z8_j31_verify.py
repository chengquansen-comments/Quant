"""Out-of-model diagnostics: verify the original compound ledger, no-HYPE continuation and native tape."""
from .z8_j30_run import *
from . import z8_j30_run as j30
def prepare_native():
    nt.prepare_native()
    for c in cost:
        with np.load(prev29.root/(c+'_targets.npz'))as z:
            assert z['dates'].tolist()==du.dates
            du.control[c]=dict(zip(z['keys'].tolist(),z['targets']))
def run():
    extra.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J31-verification',variants={f'Z8.J31-{name}-{k[3:6]}@0.1.0':k for name in ('compound','two','native')for k in mains},
       scoring='固定模拟器关闭外部流量后必须复现上轮10万复利主压。J31另做75000双币及原生94期，记录分腿成交覆盖。长窗V7非订单回报，不能代替原生验证。历史诊断。',data_visibility=dict(parent=digest(root/'protocol.json'),base=verified(prev29.root),panel=verified(du.panel.out),basket=verified(basket),code=digest(Path(__file__))))
    freeze(extra,p)
    meta=data(prev29.root,'metrics')
    boot(prepare())
    out=[];paths=[];cal=[];checks=[]
    with np.load(prev29.root/'paths.npz')as z:
        for c,k in product(cost,mains):
            idx=next(i for i,q in enumerate(meta)if(q['cost'],q['key'],q['scenario'])==(c,k,'normal'))
            y=run_engine(c,k,100000,fixed=False)
            np.testing.assert_array_equal(y.nav,z['nav'][idx]);np.testing.assert_array_equal(y.calendar,z['cal'][idx])
            np.testing.assert_allclose(y.source['coinp'],z['coinp'][idx],atol=1.e-8)
            a=y.source
            for ph,l,r in [('all',0,1300),('pre',0,982),('post',982,1300)]:
                arr=[t for t in a['requests']if l<=t[0]<r and t[2]<4]
                req=sum(abs(t[6])*t[7]for t in arr)
                checks.append(dict(key=k,cost=c,phase=ph,seed=100000,opening=y.nav[l],relative=y.nav[r]/y.nav[l]-1,
                  fill=sum(t[8]*t[7]for t in arr)/req,limit_days=sum(v[2]<1 for v in a['bounds'][l:r]),tier_days=sum(v[3]for v in a['bounds'][l:r]),max_error=a['error']))
            print('compound',c,k,flush=True)
    rowsave(extra,'compound.csv',checks)
    boot(prepare(two=True))
    for c,k in product(cost,mains):
        y=run_engine(c,k,75000);a=y.source
        assert np.max(abs(a['coinp'][:,3]))==0 and not any(t[2]==3 for t in a['requests'])
        paths.append(y.nav);cal.append(y.calendar)
        out.append(dict(cost=c,key=k,seed=75000,post_end=y.nav[-1]/y.nav[982]-1,cash=sum(a['raw'][982:].sum(1)),post_dd=max(1.-y.calendar[1430:]/np.maximum.accumulate(y.calendar[1430:]))))
        print('two',c,k,flush=True)
    assert du.ctx['main','funded'].ix[982]==1430
    rowsave(extra,'two.csv',out);store(extra/'two.npz',dates=du.dates,nav=np.stack(paths),cal=np.stack(cal))
    prepare_native()
    out=[];paths=[];cal=[]
    for c,k in product(cost,mains):
        fn,fees=nt.exec_fn('liquid');fees[0]=nt.ctx[c].fee
        a,t=run_engine(c,k,75000,native=(nt.sl,nt.dates,nt.tape,nt.ctx[c],fn,75000))
        nav=a['nav'];d=a['calendar'];paths.append(nav);cal.append(d)
        assert len(nav)==95
        np.testing.assert_allclose(np.diff(nav)/nav[:-1]*75000,a['raw'].sum(1),atol=1.e-6)
        item=dict(cost=c,key=k,start=nt.dates[0],end=nt.dates[-1],total=nav[-1]/75000-1,cash=a['raw'].sum(),dd=max(1-d/np.maximum.accumulate(d)))
        for start,stop,name in [(0,4,'crypto'),(4,7,'V7')]:
            entries=[v for v in a['requests'] if start<=v[2]<stop]
            req=sum(abs(v[6])*v[7] for v in entries)
            item[name+'_requested']=req
            item[name+'_fill']=sum(v[8]*v[7]for v in entries)/req if req else None
        req=sum(q['request']for q in t)
        out.append(dict(**item,third_requested=req,third_fill=sum(q['matched'] for q in t)/req if req else None))
    rowsave(extra,'native.csv',out);store(extra/'native.npz',dates=nt.dates,nav=np.stack(paths),cal=np.stack(cal))
    finish(extra,dict(compound=8,two=8,native=8,forward=0));print(verified(extra))
if __name__=='__main__':run()
