"""Rebuild the frozen daily plans and extend the public one-minute tape to the latest paired close."""
import os,json,inspect,pickle
from pathlib import Path
from types import SimpleNamespace,FunctionType
import numpy as np
from . import z3_80_feed as feed,z3_official as off,z3_budget79 as prev,z3_calendar as cal
from .z3_budget79 import ROOT,s,x,g,d,z,qa,tape,f,read_json,digest,engine
from tools.data_center.storage import atomic_write,canonical
CACHE=Path(os.environ['TEMP'])/'z380-mm-20261220'
RUN=ROOT/'z3-size-80_20261220'
DUAL=ROOT/'z3-dual-inputs_20261220'
SIZES=[50000,75000,100000,200000,500000,1000000]
CAPS=[-1,0,5,10,15,20,30,40,50,60]
def make():
    CACHE.mkdir(exist_ok=True)
    RUN.mkdir(exist_ok=True)
    receipts=read_json(feed.R/'receipts.json')
    for name,h in receipts.items():assert digest(feed.R/name)==h
    previous=read_json(prev.OUT/'plans.json')
    olddates=previous['dates']
    extra=read_json(DUAL/'complete.json')
    dates=olddates+[r['frame']['day'] for r in extra['main']]
    clock=x.PH.F.schedule(dates[0],dates[-1])
    assert sorted(clock)==dates and clock[olddates[-1]][1]==feed.START and clock[dates[-1]][1]==feed.END
    a,funding,terms,tick,lot,minimum=tape.history(olddates)
    hourly=read_json(DUAL/'main.json')['market']
    n=(feed.END-feed.START)//60000
    tail=np.zeros((n,7,6));tail[:,:,:4]=1.
    rates=np.zeros((n,7))
    for j,sym in enumerate(s.CRYPTO):
        rows=np.array([r for name in sorted(receipts) if name.startswith(sym) for r in read_json(feed.R/name)],float)
        assert np.all(rows[:,0]==np.arange(feed.START,feed.END,60000))
        tail[:,j]=rows[:,[1,2,3,4,5,9]]
        for t,_,_,_,_,_,rate,mark in hourly[sym]:
            if t>=feed.START:rates[(t-feed.START)//60000,j]=rate*mark
    origin=clock[dates[0]][1]
    for name,left,right in [('price',a,tail),('fund',funding,rates)]:
        m=np.lib.format.open_memmap(CACHE/(name+'.npy'),mode='w+',dtype=float,shape=(len(left)+n,*left.shape[1:]))
        m[:len(left)]=left;m[len(left):]=right;m.flush()
    del a,funding,m
    a=np.load(CACHE/'price.npy',mmap_mode='r');funds=np.load(CACHE/'fund.npy',mmap_mode='r')
    for day,nxt in zip(dates[len(olddates)-1:],dates[len(olddates):]):
        t=clock[day][1];m=(t//86400000+1)*86400000;op,e=clock[nxt]
        i=(t-origin)//60000
        block=a[i-4320:i].reshape(3,1440,7,6)
        vol=np.sqrt(np.mean(np.log(block[:,:,:,1].max(axis=1)/block[:,:,:,2].min(axis=1))**2,axis=0)/(4*np.log(2)))
        terms.append((*[(v-origin)//60000 for v in (t,m,op,e)],np.clip(.18*vol,.001,.006)))
    def market(*args):return None,dates,(a,funds,terms,tick,lot,minimum,np.flatnonzero(np.any(funds,axis=1)))
    builder=FunctionType(cal.calendar.__code__,dict(vars(cal),u=SimpleNamespace(market=market)))
    data=builder('continuous',dict(dates=dates))[2]
    assert terms[-1][3]==len(a) and len(terms)==len(dates)-1
    with open(CACHE/'params.pkl','wb') as fp:pickle.dump(data[2:],fp)
    print('tape ready',len(a),flush=True)
    old=read_json(s.OLD);ext=read_json(s.TAIL)['scenario']
    raw=read_json(s.shared.SOURCE/'ledger.json')
    marks=read_json(d.inp.PANEL);signals=read_json(qa.src.align.SIGNAL)
    table=g.tiers()
    source=inspect.getsource(off.advance).replace('min(mult,1.2)','min(mult,CAP)').replace('min(next_mult,1.2)','min(next_mult,CAP)')
    plans={}
    for c,b in read_json(s.RUN/'ledger.json').items():
        plan=g.p.intentions(b,c,old[c],ext[c])
        init,frames=off.build_frames(c,b,raw[c],plan,marks,signals[c],clock)
        frames.extend(r['frame'] for r in extra[c])
        out=plans[c]={}
        for cap in CAPS:
            hist,y=previous['plans'][c][prev.idof(True,cap)]
            if cap==-1:w=hist+[r['z2'] for r in extra[c]]
            else:
                env=dict(vars(off),CAP=1+cap/100)
                exec(source,env)
                state=json.loads(json.dumps(init))
                w=[env['advance'](state,frame,table,x.Z1.FEES[c])['target'] for frame in frames]
                np.testing.assert_allclose(w[:len(hist)],hist,atol=1e-10,rtol=0)
                w[:len(hist)]=hist
                if cap==20:np.testing.assert_allclose(w[-1],read_json(off.HOME/'checkpoint.json')['outputs'][c]['target'],atol=1e-10)
            y=y+[frame['sleeve_returns'][1]*frames[i-1]['share'][1]*(1 if cap==-1 else 1.05) for i,frame in enumerate(frames) if i>=len(hist)]
            assert len(w)==len(dates)==len(y)+1
            out[cap]=[w,y]
        print('weights verified',c,flush=True)
    atomic_write(RUN/'plans.json',canonical(dict(dates=dates,plans=plans)))
    seal()
def seal():
    inputs=[Path(__file__),Path(off.__file__),Path(engine.__file__),Path(tape.__file__),g.TIERS,DUAL/'complete.json',DUAL/'main.json',feed.R/'receipts.json',prev.OUT/'plans.json',RUN/'plans.json']
    atomic_write(RUN/'sources.json',canonical(dict(inputs={p.resolve().relative_to(x.Z1.REPO).as_posix():digest(p) for p in inputs},cache={k:digest(CACHE/k) for k in ('params.pkl','price.npy','fund.npy')})))
if __name__=='__main__':make()
