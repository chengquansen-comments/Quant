"""Reconcile JM8 states with Z3 target births before measuring performance."""
from .z3_two_coin_inputs import *
from . import z3_priorityflip as study
from collections import Counter
import inspect
FROZEN=ROOT/'z3-v18-entry-inputs_20261223'
def run():
    FROZEN.mkdir(exist_ok=True)
    env=next(bind(jm.source_tool().old.load_jm8,SNAP=SNAP,STOP=x.r.closes(STOP))())[0]
    states=env['states'];ds,plans=feed.paths()
    clocks=x.PH.F.schedule(ds[0],ds[-1]);prices=read_json(feed.DUAL/'prices.json')
    cuts=[d if x.r.closes(d)<=clocks[d][1] else (date.fromisoformat(d)-__import__('datetime').timedelta(days=1)).isoformat() for d in ds]
    assert all(x.r.closes(cut)<=clocks[day][1] for cut,day in zip(cuts,ds))
    seq=sorted(prices['BTCUSDT'])
    print(Counter(states[d] for d in cuts),env['integrated'].__name__)
    arr=[]
    for day,cut in zip(ds,cuts):
        j=seq.index(cut);assert j>=30
        data={}
        for sym in s.CRYPTO:
            if sym not in prices or cut not in prices[sym]:continue
            prior=[prices[sym][t][0] for t in seq[j-30:j] if t in prices[sym]]
            if len(prior)<30:continue
            now=prices[sym][cut][0]
            data[sym]={str(n):float(now/max(prior[-n:])-1) for n in (5,10,20,30)}
        arr.append(dict(day=day,cut=cut,regime=states[cut],high=data))
    for c,(w,y) in plans.items():
        events=[]
        for i,d in enumerate(ds[:-1]):
            if i<1:continue
            new=[n for n in range(4) if w[i,n]>1e-12 and w[i-1,n]<=1e-12]
            if not new:continue
            row=arr[i]
            assert all(s.CRYPTO[n] in row['high'] for n in new)
            events.append([d,row['regime'],''.join('BESH'[n] for n in new),''.join('BESH'[j] for j in range(4) if w[i-1,j]>1e-12) or '-', ''.join('BESH'[j] for j in new if row['high'][s.CRYPTO[j]]['20']>0) or '-'])
        if c=='main':
            for t in events:print(*t)
        print(c,len(events))
    jm.write_frozen(FROZEN/'states.json',dict(rows=arr,hashes={p.relative_to(x.Z1.REPO).as_posix():digest(p) for p in [SNAP/'state.json',SNAP/'replay_diagnostic.py',feed.DUAL/'prices.json',Path(__file__),Path(env['integrated'].__file__)]}))
if __name__=='__main__':run()
