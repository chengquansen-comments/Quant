"""Original Python controller and matcher, no native decisions or fills fed in."""
from .z8_may_full import *
from . import z8_msupr_intraday as audit
def runcheck(tag,c):
    folder=H/('03a-carry-'+c)
    p=H/(tag+'-python-'+c)
    freeze(p,dict(verification='原Python控制器和成交循环按同一扩窗数据独立重放。旧代理与原生对照均封存，核对目标、三仓占用、在途、逐笔成交、日历和共同收盘净值。',target=SPECS['carry'],tolerance='权重、数量1e-9，金额1e-5 U，收益与回撤1e-10，净值相对1e-9，逐笔时间及方向必须一致。'),[C,folder])
    try:
        f=install(c,False)
        orig=inspect.getsource;target=du.settled.replay;seed=np.zeros(7)
        seed[:4]=u.raw(c,'275E')['early'][0,31:35]
        calls=[]
        def prepare(fn):
            t=orig(fn)
            if fn is target:calls.append(1);return quote_source(t,False,seed,du.volumes)
            return t
        pre=b.load(A/'market.npz')['bars']
        for i,(t,submit,op,end,depth) in enumerate(du.market[2][:cut]):
            if t>=4320:break
            recent=pre[t:t+4320].reshape(3,1440,3,6)
            val=np.log(recent[:,:,:,1].max(1)/recent[:,:,:,2].min(1))/np.sqrt(4*np.log(2))
            du.volumes[i,0,:3]=val[-1];du.volumes[i,1,:3]=np.mean(val*val,axis=0)**.5
        sim=clone(u.sim,[("[:982,3]","[:1091,3]")],cut=0)
        captured=[];orders=[];capture0=audit.capture
        def capture(y):
            v=capture0(y);captured.append(v);orders.append(y.source['orders']);return v
        with patch.object(inspect,'getsource',prepare),patch.object(audit,'capture',capture):
            x,mm=sim(c,'275E')
        assert len(captured)==1 and calls and len(x['goal'])==n
        tape=captured[0]
        x.update(fills=tape['fills'],inventory=np.array([v for v in tape['holdings'].values()]))
        primary=b.load(folder/'portfolio.npz')
        nat=b.table(folder,'account')
        actual=np.array([float(r['Nav'])for r in nat])
        np.testing.assert_allclose(primary['cal'],actual,atol=1.e-12,rtol=1.e-9)
        primary['cal']=actual;primary['nav']=actual[b.days]
        reports=[]
        def test(field,values,tol):
            dx=abs(values)
            reports.append(dict(cost=c,field=field,n=len(dx),delta=float(dx.max(initial=0.)),failed=int(np.sum(dx.reshape(len(dx),-1).max(1)>tol)),tol=tol))
        common=['goal','core','book','order','prior','third','rights','conditional','fee','transfer','mix','sales','rows','turn','inventory']
        for key in common:test(key,x[key]-primary[key],1.e-5 if key in ('book','order','fee') else 1.e-9)
        for key in ['nav','cal']:
            test(key,x[key]/primary[key]-1,1.e-9)
            ret=lambda z:z[1:]/z[:-1]-1
            draw=lambda z:1.-z/np.maximum.accumulate(z)
            test(key+'Ret',ret(x[key])-ret(primary[key]),1.e-10)
            test(key+'DD',draw(x[key])-draw(primary[key]),1.e-10)
        assert np.array_equal(x['fills'][:,:2],primary['fills'][:,:2])
        test('qty',x['fills'][:,2]-primary['fills'][:,2],1.e-9)
        test('price',x['fills'][:,3]-primary['fills'][:,3],1.e-9)
        test('notional',x['fills'][:,2:].prod(1)-primary['fills'][:,2:].prod(1),1.e-5)
        assert json.loads(json.dumps(orders[0],default=pipe.tojson))==read(folder/'orders.json')
        csvout(p,'comparison',reports)
        z.store(p/'python.npz',**{key:x[key]for key in [*common,'nav','cal','fills']})
        mismatch=sum(t['failed'] for t in reports)
        print(c,'max relative',max(t['delta']for t in reports if t['field'] in ('nav','cal')),'failures',mismatch,flush=True)
        finish(p,checks=len(reports),mismatch=mismatch)
        assert mismatch==0
    except Exception:failed(p);raise
if __name__=='__main__':
    with reserve(maximum=1,startup_mib=1700,per_process_mib=1450)as slot:
        print(slot,flush=True);runcheck(sys.argv[1],sys.argv[2])
