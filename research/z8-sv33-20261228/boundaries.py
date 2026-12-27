"""Deterministic boundary regressions against the unchanged, active mother policies."""
from pathlib import Path
import sys,random,datetime,inspect,csv,io
from collections import Counter
H=Path(__file__).resolve().parent
sys.path.insert(0,str(Path.cwd()))
sys.setrecursionlimit(5000)
import core33 as core
from tools.soxs_template import weather_v3_limit_long as prior,alpha_controls,ml_policy,breadth_controls
def run():
    rng=random.Random(3301)
    ds=[(datetime.date(2010,1,4)+datetime.timedelta(days=i//5*7+i%5)).isoformat()for i in range(5000)]
    weeks=set(ds[4::5])
    bit=lambda:bool(rng.getrandbits(1))
    signals={}
    for d in ds:
        q={k:bit()for k in ('bull','top','flip','above200','above50','above20','rising20','bubble')}
        q.update(dd=rng.choice([0,.1499,.15,.199,.2,.399,.40,.65]),dd252=rng.choice([.299,.30,.31]),
           sahm=rng.choice([None,.49,.5,.51]),relative=rng.choice([-.01,0,.01]))
        signals[d]={'SMH':q}
    old=prior.decisions('SMH',signals);new=core.decisions('SMH',signals,lambda d:())
    assert old==new
    print('direction',len(new),Counter(q[0]for q in new.values()))
    price={d:dict(relative_weak=rng.choice([None,False,False,False,True]),base_restore_allowed=bit())for d in ds}
    cfg=dict(foundation='relative70')
    af=alpha_controls.controller(cfg,price,{},weeks);bf=core.relative_gate(cfg,price,weeks,lambda d:())
    forecasts={d:dict(week=d,cut_gain=rng.choice([-.01,0,.02,.03]),gate_gain=rng.random(),threshold=rng.choice([None,.02,.02]),tail_loss=rng.choice([.099,.1,.11]))for d in ds if d in weeks}
    ar=ml_policy.controller('cut25',forecasts,price,weeks,ds)
    br=core.risk_adapter(breadth_controls.controller,'cut25',forecasts,price,weeks,ds,lambda d:(),[])
    shares=10.;entry=10.;flag=False;feedback=0.
    stats=Counter()
    for d in ds:
        risk=rng.random()<.15
        if risk and not flag:entry=shares
        flag=risk
        st=dict(risk=risk,entry_shares=entry,restore_pending=rng.random()<.1)
        amt=rng.choice([0.,0.,1.,.2,-.2,-1.])
        intent=dict(quantity=max(amt,-shares),reason=rng.choice(['RESTORE','REFILL'])if amt>0 else 'RISK_CUT',signal_close=10.,signal_date=d)if amt and (amt>0 or shares>0)else None
        a=af(d,10.,shares,1000.,intent,st);b=bf(d,10.,shares,1000.,intent,st)
        assert a==b,(d,a,b)
        for r in (ar,br):
            base=inspect.getclosurevars(r).nonlocals['base']
            inspect.getclosurevars(base).nonlocals['state']['last_order']=feedback
        a=ar(d,10.,shares,1000.,a,st);b=br(d,10.,shares,1000.,b,st)
        assert a==b,(d,a,b)
        if a:stats[a['reason']]+=1
        feedback=(a['quantity'] if a else 0.)*rng.choice([0.,.5,1.])
        shares=max(0.,shares+feedback)
    assert ar.events==br.events
    print('short',len(ds),stats,'events',Counter(e['event']for e in ar.events))
    raw=Counter()
    for owner,items in [('direction',Counter(q[0]for q in new.values())),('short',stats),('model',Counter(e['event']for e in ar.events))]:
        for key,n in sorted(items.items()):raw[owner,key]=n
    b=io.StringIO();w=csv.writer(b,lineterminator='\n')
    w.writerow(['layer','decision_or_event','count','sessions','seed','mismatches'])
    for (q,k),n in raw.items():w.writerow([q,k,n,len(ds),3301,0])
    p=H/'boundaries.csv'
    if not p.exists():
        with p.open('xb')as z:z.write(b.getvalue().encode())
    assert p.read_bytes()==b.getvalue().encode()
if __name__=='__main__':run()
