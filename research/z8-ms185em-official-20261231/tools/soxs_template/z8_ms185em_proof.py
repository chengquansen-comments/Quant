"""Replay the frozen, original MS185EM and check the independent authorization calculation."""
import sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from .z8_jlr96_official import REG, check, digest, write_frozen
from . import z8_ms185em_kernel as kernel
ID='Z8.MS185EM@0.1.0'
PROOF=REG/'ms185em-v0.1.0'/'parity.json'

def verify_cost(c):
    sys.setrecursionlimit(max(4500,sys.getrecursionlimit()))
    from . import z8_mts_core as a,z8_ms185em_proof as module
    from unittest.mock import patch
    k='185EM';folder=a.pathN(k)
    check(a.diag(k)==ID and a.spec(k)==kernel.MODEL and a.spec(k).scale==1.075,'源版本异常')
    old=a.z.engine9.hooked
    def monitor(fn,source,layer):
        body=old(fn,source,layer)
        if '        raw=bz.order(i,raw,old,recipe,cap)' in body:
            before="        desired=par['scale'][t0].copy() if t0>=0 else np.ones(2)"
            after="        fc,fv=actual"
            assert body.count(before)==body.count(after)==1
            body=body.replace(before,"        from tools.soxs_template.z8_ms185em_proof import observe\n        expected185=observe(i,common,carry/eq,gate,prior,deploy/eq,reserve,granted,prevnom,eq,par['scale'][t0])\n"+before)
            body=body.replace(after,"        np.testing.assert_allclose(expected185['boost'],actual,rtol=0.,atol=1.e-10,err_msg=str(i))\n"+after)
        return body
    dates=a.dates[a.cut:-1];panel=a.read(a.marks)[c]
    start=panel['sessions'].index(dates[0])
    assert panel['sessions'][start:start+len(dates)]==list(dates)
    prices=np.asarray(panel['marks'])[:,:,0]
    stress=a.risk_fn(a.S);tests=[];truth=a.votes(c)
    def audit(i,common,carry,gate,prior,deploy,reserve,granted,prevnom,eq,initial):
        if not i:tests.clear()
        assert i==len(tests),(i,len(tests),eq)
        ix=start+i-int(dates[i]==panel['dates'][0])
        votes,trend=kernel.signals(prices[ix-252:ix+1])
        np.testing.assert_allclose(votes,truth[i],rtol=0.,atol=1.e-12)
        if i:
            np.testing.assert_allclose(granted,tests[-1]['granted'],rtol=0.,atol=1.e-10)
            np.testing.assert_allclose(prevnom,tests[-1]['nominal'],rtol=0.,atol=1.e-10)
        result=kernel.grant(votes,trend,common,carry,gate.pos,gate.pending,getattr(gate,'net',np.zeros(3)),gate.owed,
                            prior,deploy,reserve,granted,prevnom,eq,stress,reserve<=1.e-10)
        tests.append(result)
        return result
    with patch.object(module,'observe',audit,create=True),patch.object(a.z.engine9,'hooked',monitor):
        x,_,mm=a.replayN(c,k,kernel.MODEL,a.officialM(c),scale=1.075,minute=True)
    paths=[folder/(c+'-185EM-raw'+tail+'.npz') for tail in ('','-minutes')]
    for actual,path in zip((x,mm),paths):
        expected=a.load(path)
        assert set(actual)==set(expected)
        for field,v in expected.items():np.testing.assert_array_equal(actual[field],v,err_msg=field)
    assert len(tests)==1300 and len(x['nav'])==1410 and sum(mm['minutes'])==2723100
    np.testing.assert_allclose([t['desired']for t in tests],x['conditional'][:,2:4],atol=1.e-10,rtol=0.)
    return dict(cost=c,n=1409,decisions=len(tests),scale=1.075,full=digest(paths[0]),minute=digest(paths[1]),
                fields=len(x),minute_fields=len(mm),minutes=int(sum(mm['minutes'])),max_boost=float(x['approval'][:,11:13].max()))
def replay():
    check(__debug__,'禁止关闭断言')
    with ProcessPoolExecutor(2)as pool:tests=list(pool.map(verify_cost,['main','stress']))
    PROOF.parent.mkdir(exist_ok=True,parents=True)
    write_frozen(PROOF,dict(strategy=ID,through='2026-12-10',history_only=True,parity=tests))
if __name__=='__main__':replay()
