"""MS185EM signal substitutions through both the shadow allocation and actual order loop."""
from .z8_jms108_space import *
from . import z8_jms108_space as space
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
import contextlib
@lru_cache(2)
def pack(c):return load(I/f'{c}.npz')
@lru_cache(2)
def inner(c):return a.officialM(c)
def baseline(c,sc='normal'):
    if sc=='normal':return host(c),load(M/f'{c}-{B}-raw-minutes.npz')
    return load(a.pressureN/f'{c}-{B}-{sc}.npz'),load(a.pressureN/f'{c}-{B}-{sc}-minutes.npz')
def replay(c,w,sc='normal',scale=1.075,minute=True):
    old=a.a.pack(c);proxy=a.a.eng.inp(c)
    np.testing.assert_array_equal(proxy['base'][:982],old['no03B'][:982])
    raw=proxy['base'].copy();raw[:982]=w[:982]
    seen=[0,0]
    def mainfn(cc):
        assert c==cc
        seen[0]+=1
        return dict(old,no03B=w)
    def earlyfn(cc):
        assert c==cc
        seen[1]+=1
        return dict(proxy,base=raw)
    with patch.object(a.a,'pack',mainfn),patch.object(a.a.eng,'inp',earlyfn),contextlib.redirect_stdout(io.StringIO()):
        x,qs,mm=a.replayN(c,B,a.spec(B),inner(c),scale=scale,sc=sc,minute=minute)
    assert min(seen)>0,seen
    if minute:assert mm is not None and sum(mm['minutes'])==2723100
    assert not x['goal'][:982,3].any()
    np.testing.assert_allclose(x['nav'],x['cal'][days],atol=1.e-8,rtol=1.e-10)
    np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],x['rows'][:,:3].sum(1),rtol=0.,atol=1.e-10)
    np.testing.assert_array_equal(x['nav'][:cut+1],host(c)['nav'][:cut+1])
    return x,mm
def pathfile(p,c,k):
    return p/f'{c}-{k}.npz'
def store(p,c,k,x,mm):
    z.store(pathfile(p,c,k),**x)
    if mm is not None:z.store(pathfile(p,c,k+'-minutes'),**mm)
def saved(p,c,k):
    return load(pathfile(p,c,k)),load(pathfile(p,c,k+'-minutes'))
def ensure(p,c,k,w,sc='normal',scale=1.075,minute=True):
    if pathfile(p,c,k).exists()and (not minute or pathfile(p,c,k+'-minutes').exists()):
        return saved(p,c,k) if minute else (load(pathfile(p,c,k)),None)
    x,mm=replay(c,w,sc,scale,minute)
    store(p,c,k,x,mm)
    return x,mm
def score(x,b,m):
    t=a.metric(x,b,0,train);r=a.metric(b,b,0,train)
    h=a.downside(x,m)[1][:train-cut]
    return dict(cagr=t['cagr'],dd=t['dd'],turn=t['turn'],cm=t['calmar'],diff=t['calmar']-r['calmar'],ref=r['calmar'],hits=int(sum(h>=1.)),maxRisk=max(h))
def fit(case):
    c,k=case
    w=pack(c)[k]
    q=time.time()
    ref,mm=baseline(c);x,m0=ensure(P,c,k,w)
    diff=np.max(abs(x['rights'][:,7:11]-ref['rights'][:,7:11]),axis=1)
    if k!=C:
        assert np.max(diff[:982])>1.e-9,(k,'dual override lost')
        assert np.max(diff[982:])>1.e-9,(k,'trio override lost')
    high=k if a.vol(x)>=a.vol(ref)else B
    target=min(a.vol(x),a.vol(ref));s=1.075;gap=max(a.vol(x),a.vol(ref))/target-1
    trace=[[s,gap]];best=(gap,s,None)
    for j in range(4):
        if best[0]<=.005:break
        slope=(1.+gap)/s
        if j:
            past,old=trace[-2]
            slope=float(np.clip((gap-old)/(s-past),.15,2.))
        s=float(np.clip(s-gap/slope,.8,1.075))
        if min(abs(s-w0[0])for w0 in trace)<1.e-9:break
        test=replay(c,pack(c)[high],scale=s)
        gap=a.vol(test[0])/target-1
        trace.append([s,gap])
        if abs(gap)<best[0]:best=abs(gap),s,test
    err,alpha,test=best
    y=x;u=ref;my=m0;mu=mm
    if test is not None:
        store(P,c,k+'-fit',*test)
        if high==k:y,my=test
        else:u,mu=test
    gain=score(y,u,my);raw=score(x,ref,m0)
    out=dict(cost=c,key=k,high=high,scale=alpha if high==k else 1.075,base=alpha if high==B else 1.075,matched=int(err<=.005),err=err,
             steps=str(trace),early=sum(diff[:982]>1e-9),late=sum(diff[982:]>1e-9),**gain,**{'raw'+j:v for j,v in raw.items()})
    csvout(P,'fit-'+c+'-'+k,[out])
    print(c,k,'dev',round(gain['cm'],4),'delta',round(gain['diff'],4),'err',round(err,5),'time',round(time.time()-q,1),flush=True)
    return out
def rank(arr,k):
    u=[row for row in arr if row['key']==k]
    assert len(u)==2
    return (int(all(r['hits']==0 and r['rawhits']==0 and r['matched'] for r in u)),min(r['cm']for r in u),min(r['diff']for r in u),min(r['rawcm']for r in u),-max(r['turn']for r in u))
def validate(c):
    # Do not regenerate old control runs. Check source receipts, clock and ledger fields.
    x,mm=baseline(c);proof=read(R.parent/'research_champions/ms185em-v0.1.0/parity.json')
    test=next(r for r in proof['parity']if r['cost']==c)
    assert digest(M/f'{c}-185EM-raw.npz')==test['full'] and digest(M/f'{c}-185EM-raw-minutes.npz')==test['minute']
    assert sum(mm['minutes'])==2723100
    np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-10)
    np.testing.assert_array_equal(pack(c)[B],a.a.pack(c)['no03B'])
    np.testing.assert_array_equal(pack(c)[C],load(JI/f'{c}.npz')[J])
    np.testing.assert_array_equal(pack(c)[B][:982],a.a.eng.inp(c)['base'][:982])
def run():
    if (P/'results.json').exists():return check(P)
    check(I)
    for c in costs:validate(c)
    if not(P/'protocol.json').exists():
        freeze(P,'runs',[D,I,M,JI],dict(engine='对实际需求和双币底稿同时修改相同的加密授权输入，其余引擎按原审批和资产占用运算。正式两成本原账及分钟凭证按摘要复用。每轮同时跑F和I。risk为每对各自的训练段波动配平。',script=digest(Path(__file__))),__file__)
    else:assert read(P/'protocol.json')['data_visibility']['source'][Path(__file__).name]==digest(Path(__file__))
    out=[];progress=[]
    with ProcessPoolExecutor(2)as pool:
        for i in range(1,12):
            keys=[f'{q}{i:02}' for q in 'FI'] if i<=10 else [C]
            todo=[(c,k)for k in keys for c in costs]
            out+=list(pool.map(fit,todo))
            csvout(P,'fit',out)
            if i<=10:
                seen=[k for k in config if int(k[1:])<=i]
                best=max(seen,key=lambda k:rank(out,k))
                progress.append(dict(loop=i,method=m.loops[i-1],fixed=rank(out,keys[0])[1],idle=rank(out,keys[1])[1],leader=best,leaderScore=rank(out,best)[1]))
                csvout(P,'loops',progress)
                print('LOOP',i,best,time.strftime('%H:%M:%S'),flush=True)
    done(P,measured=len(out))
def lock():
    if (V/'results.json').exists():return check(V)
    check(P)
    freeze(V,'lock',[P],dict(choose='按开发时段安全和匹配、等风险较低Calmar、双成本较差增量、原低CM和换手锁定。各模式选一，落后母版也保留反证。'),__file__)
    r=table(P,'fit')
    for u in r:
        for n in ['cm','rawcm','diff','hits','rawhits','matched','turn']:u[n]=float(u[n])
    reps=[max([k for k in config if k.startswith(pre)],key=lambda k:rank(r,k)) for pre in 'FI']
    leader=max(reps,key=lambda k:rank(r,k))
    csvout(V,'ranking',[dict(key=k,rank=i+1,eligible=rank(r,k)[0],lowCM=rank(r,k)[1],weakDelta=rank(r,k)[2],rawCM=rank(r,k)[3])for i,k in enumerate(sorted(config,key=lambda k:rank(r,k),reverse=True))])
    done(V,reps=reps,leader=leader)
    print(reps,leader,flush=True)
if __name__=='__main__':
    try:run();lock()
    except Exception:fail(P if not(P/'results.json').exists()else V);raise
