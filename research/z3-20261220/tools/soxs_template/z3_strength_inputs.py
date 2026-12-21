"""Sealed inputs for the Z3.H family, using only completed common closes for decisions."""
from .z3_unfilled82 import *
from . import z3_strength_feed as new, z3_calendar as calendar
from .z3_factorial77 import p,d,gate,HYPE
from datetime import date,timedelta
from types import FunctionType,SimpleNamespace
from statistics import stdev
from collections import Counter
from tools.market import jm8_v11
RP=ROOT/'z3-strength_20261222'
SYMS=tuple(x0+"USDT" for x0 in SYMS)
ALT=SYMS[1:]
def paths():
    orig=read_json(SOURCE/'plans.json')
    close=read_json(new.LAST)
    dates=orig['dates']+['2026-12-21']
    plans={}
    for c,t in orig['plans'].items():
        a,semi=t['20']
        inp=close['inputs'][c]
        prev=read_json(base.DUAL/'complete.json')[c][-1]['frame']
        assert inp['day']==dates[-1] and inp['previous']==prev['day']==dates[-2] and inp['close']==new.END
        a=a+[close['outputs'][c]['target']]
        semi=semi+[inp['sleeve_returns'][1]*prev['share'][1]*1.05]
        plans[c]=np.array(a),np.array(semi)
    return dates,plans
def tape():
    ds,_,data=setup()
    a,rates,terms,tick,lot,minimum,idx,blocks,origin=data
    manifests=read_json(new.R/'receipts.json')
    market=read_json(new.DUAL/'main.json')['market']
    n=(new.END-new.START)//60000
    extra=np.zeros((n,7,6));extra[:,:,:4]=1
    additional=np.zeros((n,7))
    for j,sym in enumerate(SYMS):
        rows=np.asarray([a0 for f0 in sorted(manifests) if f0.startswith(sym) for a0 in read_json(new.R/f0)],float)
        assert np.all(rows[:,0]==np.arange(new.START,new.END,60000))
        extra[:,j]=rows[:,[1,2,3,4,5,9]]
        for t,_,_,_,_,_,fee,mark in market[sym]:
            if t>=new.START:additional[(t-new.START)//60000,j]=fee*mark
    assert len(a)==(new.START-origin)//60000
    # Use separate memory maps, so workers share the frozen tape without changing it.
    cache=RP/'cache'
    prices=np.load(cache/'price.npy',mmap_mode='r')
    funds=np.load(cache/'fund.npy',mmap_mode='r')
    off0=len(a);t=new.START
    assert np.array_equal(prices[off0:],extra) and np.array_equal(funds[off0:],additional)
    m=(t//86400000+1)*86400000
    dates=ds+['2026-12-21'];op,end=x.PH.F.schedule(ds[-1],dates[-1])[dates[-1]]
    assert end==new.END
    agg=a[-4320:].reshape(3,1440,7,6)
    vol=np.sqrt(np.mean(np.log(agg[:,:,:,1].max(axis=1)/agg[:,:,:,2].min(axis=1))**2,axis=0)/(4*np.log(2)))
    terms.append((*[(v-origin)//60000 for v in (t,m,op,end)],np.clip(.18*vol,.001,.006)))
    def src(*args):return None,dates,(prices,funds,terms,tick,lot,minimum,np.r_[idx,off0+np.flatnonzero(np.any(additional!=0,axis=1))])
    func=FunctionType(calendar.calendar.__code__,dict(vars(calendar),u=SimpleNamespace(market=src)))
    return func('continuous',dict(dates=dates))[2]
def prepare():
    RP.mkdir(exist_ok=True)
    verify()
    active=off.review()
    dates,plans=paths()
    assert active['outputs']['main']['target']==plans['main'][0][-1].tolist()
    cache=RP/'cache';cache.mkdir(exist_ok=True)
    manifests=read_json(new.R/'receipts.json')
    for file,h in manifests.items():assert sha(new.R/file)==h
    market=read_json(new.DUAL/'main.json')['market']
    n=(new.END-new.START)//60000
    extra=np.zeros((n,7,6));extra[:,:,:4]=1
    additional=np.zeros((n,7))
    for j,sym in enumerate(SYMS):
        rows=np.asarray([a0 for f0 in sorted(manifests) if f0.startswith(sym) for a0 in read_json(new.R/f0)],float)
        extra[:,j]=rows[:,[1,2,3,4,5,9]]
        for t,_,_,_,_,_,fee,mark in market[sym]:
            if t>=new.START:additional[(t-new.START)//60000,j]=fee*mark
    for name,tail in [('price',extra),('fund',additional)]:
        a=np.load(cachedir()/(name+'.npy'),mmap_mode='r')
        m=np.lib.format.open_memmap(cache/(name+'.npy'),mode='w+',dtype=float,shape=(len(a)+n,*a.shape[1:]))
        m[:len(a)]=a;m[len(a):]=tail;m.flush()
        del a,m
    data=tape()
    assert len(data[2])==len(dates)-1
    print('ready',len(dates),flush=True)
def risk_weights(vol):
    inv=1/np.maximum(vol,1e-8)
    if len(inv)==2:return inv/inv.sum()
    lo,hi=0.,1/min(inv)
    for _ in range(52):
        m=(lo+hi)/2
        if np.clip(inv*m,.25,.38).sum()<1:lo=m
        else:hi=m
    return np.clip(inv*(lo+hi)/2,.25,.38)
def features(dates):
    panel=read_json(new.DUAL/'prices.json')
    clock=x.PH.F.schedule(dates[0],dates[-1])
    seq=sorted(panel[ALT[0]])
    raw=np.array([[panel[k][day][0] if day in panel[k] else np.nan for k in ALT] for day in seq])
    log=np.log(raw);r=np.diff(log,axis=0)
    result=[]
    for i,day in enumerate(dates):
        t=day if x.r.closes(day)<=clock[day][1] else (date.fromisoformat(day)-timedelta(days=1)).isoformat()
        j=seq.index(t)
        start=seq.index(t[:8]+'01')
        n=3 if day>=HYPE else 2
        if n==3 and not np.isfinite(r[start-60:start,:n]).all():start=seq.index(HYPE)
        a=r[start-60:start,:n];recent=r[j-60:j,:n]
        assert a.shape==(60,n) and np.isfinite(a).all() and np.isfinite(recent).all()
        simple=a.std(0,ddof=1);down=lambda v:np.sqrt((np.minimum(0,v)**2).mean(0))
        table=dict(day=day,cut=t,monthly=seq[start],vol=simple,down=down(a),current=recent.std(0,ddof=1),current_down=down(recent))
        for h in [14,21,30,60]:
            table[h]=log[j,:n]-log[j-h,:n]
        result.append(table)
    return result
def support(dates,plans,F):
    results={}
    for c,(w,_) in plans.items():
        counts={}
        for n in (2,3):
            for h in (14,21,30):
                for j in range(n):
                    obs={'yes':[],'no':[],'under':[]}
                    for i in range(1,len(dates)-1):
                        x0=F[i-1];part=w[i,1:1+n]
                        if len(x0[h])!=n or len(F[i][h])!=n or not min(part)>1e-9:continue
                        q=x0[h];strong=q[j]>0 and q[j]>np.delete(q,j).mean()
                        obs['yes' if strong else 'no'].append(i)
                        if strong and part[j]<part.mean():obs['under'].append(i)
                    def describe(ids):
                        return dict(n=len(ids),years=dict(Counter(dates[t][:4] for t in ids)),starts=[dates[t] for k,t in enumerate(ids) if not k or t-ids[k-1]>5])
                    counts[f'{n}-{h}-{ALT[j]}']={a:describe(b) for a,b in obs.items()}
        results[c]=counts
    return results
if __name__=='__main__':
    dates,plans=paths();F=features(dates)
    counts=support(dates,plans,F)
    for k,v in counts['main'].items():print(k,[(n,t['n'],len(t['starts'])) for n,t in v.items()])
    prepare()
