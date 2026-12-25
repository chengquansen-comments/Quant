"""Historical tape smoke test only. Artificial targets, no ledger writes or performance evidence."""
from .z8_jf_forward import *
from copy import deepcopy
def test():
    new=START;day='2026-12-23';d=clock.times(new)[-1]
    assert new=='2026-12-28' and clock.times(WARM)[-1]>clock.times(WARM)[0]
    plan=dict(registered='2026-12-25T00:00:00+00:00')
    at=datetime.fromtimestamp(d/1000,UTC)
    allowed(new,at,WARM,plan)
    for t,prev in [(at-timedelta(seconds=1),WARM),(at,day),(legacy.cutoff(new),WARM)]:
        try:allowed(new,t,prev,plan)
        except ValueError:continue
        raise AssertionError('accepted late or missing data')
    m=market_day(WARM);o=read_json(clock.HOME/(WARM+'.json'))['outputs']
    w={c:o[c]['target']for c in cost};cr=crypto(WARM)
    row=dict(day=WARM,close=clock.times(WARM)[0],six=m,quotes=marks(WARM),weights={c:cr[c][WARM]+w[c][4:]for c in cost},official=w,semi={c:0. for c in cost})
    row['paper']=paper([row],m)
    r=deepcopy(row);r.update(day=day,close=clock.times(day)[0]);row['bars']=pack_interval(day,WARM)
    f=locally(paper,series=lambda seq:series([m])*len(seq),votes=lambda c,ds:tuple(np.repeat(x,len(ds),axis=0)for x in votes(c,[WARM])))
    r['paper']=f([r],m)
    out=f([r,row],m)
    for c,k in product(cost,paths):
        x=out[c][k]
        assert abs(x['equity']-SEED-sum(x['components']))<1.e-6
        assert r['paper'][c][k]['equity']==SEED and not any(r['paper'][c][k]['inventory'])
    r['paper']['main'][j1]['reserve']+=.01
    try:f([r,row],m)
    except AssertionError:pass
    else:raise AssertionError('accepted changed reserve')
    print('OK: clocks, no backfill, eight flat starts, eight reconciliations, altered reserve rejected')
if __name__=='__main__':test()
