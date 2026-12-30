"""Regenerate the decisions before consuming their frozen, verified execution inputs."""
from .z8_msz_design import *
from . import z8_msz_capital as cap
from .z8_msv_ledger_r1 import source
from itertools import permutations

def recheck_crypto():
    records=[]
    weights={c:{} for c in COST}
    for tag in ['02','03B','04B','05B']:
        ds,opening,state,btc,features,opts=levels.conditions(tag)
        def calc(seq=ds,f=features,o=opening):
            return np.stack([v for d,v in coins.decisions(seq,state,btc,f,o,**opts)])
        x=calc()
        np.testing.assert_array_equal(x,np.stack(list(levels.generate(tag).values())))
        err=0.
        for p in permutations(range(len(features))):
            y=calc(f=[features[k]for k in p],o=[opening[k]for k in p])
            err=max(err,float(abs(y[:,np.r_[0,1+np.argsort(p)]]-x).max()))
        assert err<1.e-10
        for end in ('2025-09-05','2026-05-17','2026-08-01'):
            i=ds.index(end);np.testing.assert_array_equal(x[:i],calc(seq=ds[:i]))
        ix=ds.index('2025-09-05')
        np.testing.assert_allclose(calc(f=features[:-1],o=opening[:-1])[:ix],x[:ix,:3],atol=1.e-11)
        for n in (0,1,2):
            assert np.isfinite(calc(f=features[:n],o=opening[:n])).all()
        late=calc(f=[*features,{}],o=[*opening,ds[0]])
        np.testing.assert_allclose(late[:,:-1],x,atol=1.e-10)
        for c in COST:
            w=j.t.make(c,dict(zip(ds,[(r,)for r in x])),982)
            np.testing.assert_array_equal(w,book.vectors(c,tag)[0])
            weights[c][tag]=w
            u=weights[c]['02']
            records.append(dict(key=tag,cost=c,days=len(ds),permutationError=err,
              before=int(sum(np.any(abs(w[:982]-u[:982])>1.e-10,axis=1))),
              after=int(sum(np.any(abs(w[982:-1]-u[982:-1])>1.e-10,axis=1)))))
    tab(I/'crypto.csv',records)
    for c in COST:
        nav=h.market(c)['x'][:,0]
        for mode in ['original','step','off']:
            q=semi.brake(nav)if mode=='original'else levels.slim.brake(nav,mode)
            np.testing.assert_array_equal(q,book.input0(c)['v'+mode])
            weights[c]['v'+mode]=q
        h.store(I/f'{c}.npz',**weights[c])
    print('crypto ok',flush=True)
def recheck_semi():
    r=source();r.setup()
    stats=[]
    for start in r.paths:
        warm=r.paths[start][1]
        a0=r.direction(r.signal,warm,lambda d:'SV44-live',start)
        z0=semi.direction(r.signal,warm,start)
        assert z0==a0
        mode='early'if start=='2017-01-03'else'normal'
        # Only use the simplified direction engine for the targeted SV44-live handoff.
        def direct(sig,past,k,first):return semi.direction(sig,past,first)
        for c in COST:
            with patch.object(r,'direction',direct):
                v=r.runone(c,'SV44-live',mode)
            path=eng.SV/('check'if mode=='early'else 'inside2')/(c+'-SV44-live'+('_early'if mode=='early'else '')+'.npz')
            y=eng.load(path)
            for n in ['x','e','turn','dates']:np.testing.assert_array_equal(v[n],y[n])
            if mode=='normal':
                for n in y:np.testing.assert_array_equal(v[n],y[n])
            stats.append(dict(start=start,cost=c,days=len(a0),evalDays=109 if mode=='early'else 1300,fields=len(y) if mode=='normal'else 4,error=0))
            print('V7',c,mode,flush=True)
    tab(I/'semi.csv',stats)
def capital():
    px,off=rt.panel()
    months=[]
    for omit in (False,True):
        prior=-1
        for i,day in enumerate(rt.ds):
            if not i or day[:7]!=rt.ds[i-1][:7]:
                prior=cap.winner(px[off+i-105],px[off+i],omit)
                months.append(dict(day=day,excludeOil=int(omit),winner=rt.assets[prior]if prior>=0 else 'CASH'))
            assert prior==eng.monthly('price',omit)[i]
    tab(I/'month.csv',months)
    rng=np.random.default_rng(6901)
    rows=[]
    for k in ['69L','69J']:
        cfg=models[k];before=after=None;ok=bad=0
        for i in range(750):
            u,p,v,q=[rng.uniform(-.45,.45,7)for _ in range(4)]
            pend=np.r_[rng.random(4)*.1,np.zeros(3)]
            if i%4==0:p[:4]=0.
            if i%6==0:u[:]=0.
            if i%7==0:v[4]=-.6;p[4]=.4;q[4]=.5
            before,f=core.advance(before,u,p,pend)
            after,cash=cap.demand(after,u,p,pend)
            slot=i%5-1;held=rng.uniform(0,.3,6);limit=.5*rng.random()
            a0,b0,_=core.release(f,rt.proposal(slot,6,limit),held)
            a1,b1=cap.request(slot,limit,held,cash)
            np.testing.assert_array_equal(a0,a1);assert b0==b1
            params=(cfg,v,pend,p,q,rng.random()*.2,np.ones(2),[0,0],guard.stress)
            try:original=parent.admit(*params)
            except AssertionError as e:
                assert len(e.args)==1 and len(e.args[0])==3
                try:cap.permit(*params)
                except AssertionError as ex:
                    np.testing.assert_array_equal(ex.args[0],e.args[0]);bad+=1;continue
                raise ValueError('risk refusal lost')
            for v1,v2 in zip(original,cap.permit(*params)):np.testing.assert_array_equal(v1,v2)
            ok+=1
        assert ok and bad
        rows.append(dict(key=k,accepted=ok,refused=bad))
    tab(I/'boundaries.csv',rows)
def main():
    valid(D)
    lock(I,'MS69-signals',[D,levels.D,seed.B,eng.SV/'inside2'],dict(scope='覆盖原始日时钟、开关关闭等价、6种标签置换、空篮与单币、成分进入前缀、V7原两套预热和月初排名。三仓回测区间以外只为复核原预热和父版信号。'),names)
    recheck_crypto();capital();recheck_semi();done(I,equivalent=True)
if __name__=='__main__':
    try:main()
    except Exception as e:fail(I,e);raise
