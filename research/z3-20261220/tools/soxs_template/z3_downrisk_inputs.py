"""Extend the preceding frozen four-leg minute replay by one completed common close."""
from . import z3_strength as prev,z3_strength_inputs as seg,z3_strength_feed as prior
from .z3_strength import *
from . import z3_hype_isolation as second
from concurrent.futures import ThreadPoolExecutor
from .z3_80_feed import fetch
from types import FunctionType
import os,yaml
RUN=ROOT/'z3-downrisk-inputs_20261223'
DUAL=ROOT/'z3-dual-inputs_20261223'
LAST=off.HOME/'closes/2026-12-22.json'
START=prior.END
END=read_json(LAST)['inputs']['main']['close']
def paths():
    dates,plan=seg.paths()
    value=read_json(LAST)
    for c,(w,y) in plan.items():
        assert dates[-1]==value['inputs'][c]['previous']
        prev_share=read_json(prior.LAST)['inputs'][c]['share'][1]
        plan[c]=(np.vstack([w,value['outputs'][c]['target']]),np.r_[y,value['inputs'][c]['sleeve_returns'][1]*prev_share*1.05])
    return dates+[value['inputs']['main']['day']],plan
def tapes():
    prices,funds,terms,tick,lot,minimum,idx,groups,origin=seg.tape()
    cap=np.load(RUN/'price.npy',mmap_mode='r')
    funding=np.load(RUN/'fund.npy',mmap_mode='r')
    t,m=START,(START//86400000+1)*86400000
    dates,plan=paths()
    op,e=x.PH.F.schedule(dates[-2],dates[-1])[dates[-1]]
    assert e==END and len(prices)==(t-origin)//60000
    block=prices[-4320:].reshape(3,1440,7,6)
    vol=np.sqrt(np.mean(np.log(block[:,:,:,1].max(axis=1)/block[:,:,:,2].min(axis=1))**2,axis=0)/(4*np.log(2)))
    terms.append((*[(v-origin)//60000 for v in (t,m,op,e)],np.clip(.18*vol,.001,.006)))
    def market(*a):return None,dates,(cap,funding,terms,tick,lot,minimum,np.r_[idx,len(prices)+np.flatnonzero(np.any(funding[len(prices):]!=0,axis=1))])
    return FunctionType(seg.calendar.calendar.__code__,dict(vars(seg.calendar),u=SimpleNamespace(market=market)))('continuous',dict(dates=dates))[2]
def run():
    RUN.mkdir(exist_ok=True)
    os.environ['HTTPS_PROXY']=yaml.safe_load(Path('config.agent.yaml').read_bytes())['data_center']['proxy']
    verify()
    assert off.review()['outputs']==read_json(LAST)['outputs']
    market=read_json(DUAL/'main.json')['market']
    assert list(sorted(market))==sorted(SYMS) and END-START==86400000
    fn=FunctionType(fetch.__code__,dict(vars(prior.feed),START=START,END=END,R=RUN))
    with ThreadPoolExecutor(4) as pool:
        files=dict(pool.map(fn,[(s,i) for s in SYMS for i in (0,1000)]))
    first=seg.tape()
    extra=np.zeros((1440,7,6));extra[:,:,:4]=1.
    rates=np.zeros((1440,7))
    for j,sym in enumerate(SYMS):
        rows=np.array([a for filename in sorted(files) if filename.startswith(sym) for a in read_json(RUN/filename)],float)
        assert np.all(rows[:,0]==np.arange(START,END,60000))
        v=np.array([u for u in market[sym] if u[0]>=START])
        np.testing.assert_allclose(rows[::60,1],v[:,1],rtol=1e-8)
        np.testing.assert_allclose(rows[:,5].reshape(-1,60).sum(1),v[:,2],atol=.01,rtol=1e-6)
        extra[:,j]=rows[:,[1,2,3,4,5,9]]
        for t,_,_,_,_,_,rate,mark in v:rates[int((t-START)//60000),j]=rate*mark
        print(sym,len(rows))
    for name,b,m in [('price',first[0],extra),('fund',first[1],rates)]:
        arr=np.lib.format.open_memmap(RUN/(name+'.npy'),mode='w+',dtype=float,shape=(len(b)+len(m),*b.shape[1:]))
        arr[:len(b)]=b;arr[len(b):]=m;arr.flush();del arr
        files[name+'.npy']=sha(RUN/(name+'.npy'))
    jm.write_frozen(RUN/'receipts.json',files)
    t=tapes();assert t[2][-1][3]==len(t[0])
if __name__=='__main__':run()
