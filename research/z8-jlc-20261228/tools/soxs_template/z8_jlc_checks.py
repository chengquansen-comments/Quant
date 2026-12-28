"""Deterministic regression checks, not additional market observations."""
from datetime import date,timedelta
from itertools import product
from random import Random
from .z8_jlc_series import *
from .z8_jlc_crypto import compact,shrink
from .z8_jlc_semi import compact_vector
from . import z8_jmn_facts as upstream
E7=path7('checks')
def minimal_panel():
    # Calculate the same upstream features except the deactivated retreat dependencies.
    src=inspect.getsource(upstream.data0.__wrapped__)
    src=only(src,'        atr=jm5.jm4.drawdown.daily_features(bars)','')
    src=only(src,"'atr':atr[t].atr,'renew':atr[t].breakout,",'')
    src=only(src,",'rises':rises",'')
    ns=dict(vars(upstream));exec(compile(src,'<no retreat>','exec'),ns)
    return ns['data0']()[0]
def altrow(**kw):
    return dict(z=2.01,price=1.,atr=.01,renew=False,expand=True,div=False,weak=False,rises=False,logs=None)|{'break':False}|kw
def packet(j,q):
    return dict(state='normal',legs=q,warning=False,recovered=False,spot=False,logs=[[0.,.1],[0.,-.1]],btc10=0.)
def day(j):return (date(1990,1,1)+timedelta(days=j)).isoformat()
def test():
    seal7(E7,'states',{'JLC01':exact},dict(type='原规则和新规则逐项核对，固定种子和边界。构造反例区分同历史与同逻辑。测试不计收益支持。',seed=9657),[S7,C7,V7])
    vsource.schemes.update(vsource.bearspec)
    data=jm.data0()[0];raw=minimal_panel();assert raw==shrink(data)
    assert compact(raw)==csource.make_signal(data,'two')
    rng=Random(9657);panel={}
    for i in range(12000):
        q=[]
        for j in range(2):
            leg=altrow(z=rng.choice([0.,-1.,.01,2.,2.01,3.]),price=rng.choice([1.,1.03,1.05,1.1]),expand=rng.random()<.9,weak=rng.random()<.2,div=rng.random()<.4)
            leg['break']=rng.random()<.25;q.append(leg)
        state=rng.choice(['normal']*20+['spot_only','bear'])
        panel[day(i)]=packet(i,q)|dict(state=state,spot=state=='spot_only',warning=rng.random()<.08,recovered=rng.random()<.36,btc10=rng.uniform(-.35,.35))
    ref=csource.make_signal(panel,'two')
    for t,x in compact(shrink(panel)).items():assert ref[t]==x,t
    counter={day(j):packet(j,[altrow(div=True),altrow()]) for j in range(6)}
    regular=compact(shrink(counter));relax=compact(shrink(counter),'event')
    assert regular[day(5)]['parent'][0]==1.5 and relax[day(5)]['parent'][0]==0.
    signals={}
    for i,fields in enumerate(product([True,False],repeat=8)):
        for dd,rel in product([.14,.15,.20,.39,.40],[-.01,.01]):
            r=dict(zip(['above20','above50','above200','top','bubble','rising20','flip','bull'],fields))
            signals[day(len(signals))]={'SMH':r|dict(dd=dd,relative=rel)}
    cases=list(signals.values());rng.shuffle(cases)
    signals={day(i):v for i,v in enumerate(cases)}
    sv=vsource.sv
    old=sv.bind(vsource.vector,direction=vsource.rule)(lambda t:dict(mode='guarded'))('SMH',signals,lambda t:{})
    fresh=compact_vector(lambda t:dict(mode='exact'))('SMH',signals,lambda t:{})
    assert fresh==old
    rows=[dict(day=day(i),old=str(regular[day(i)]['target']),removed=str(relax[day(i)]['target']))for i in range(6)]
    rowsave(E7,'counterexample.csv',rows)
    changed=compact_vector(lambda t:dict(mode='no50'))('SMH',signals,lambda t:{})
    diffs=[dict(date=t,before=str(old[t]),after=str(changed[t]))for t in signals if old[t]!=changed[t]]
    assert diffs
    rowsave(E7,'above50.csv',diffs)
    finish(E7,dict(crypto=len(panel),smh=len(signals),history=len(raw),no50_diff=len(diffs),orders=False,forward=0));print(verified(E7))
if __name__=='__main__':
    try:test()
    except Exception as e:record_failure(E7,e);raise

