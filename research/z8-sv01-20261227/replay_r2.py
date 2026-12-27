"""Portfolio replay adapter for SV01. Uses the sealed J01 callbacks and their actual inventory."""
from pathlib import Path
import sys, json, hashlib, io, csv
HOME=Path(__file__).resolve().parent
UP=HOME.with_name('z8-sw02-20261226')
sys.path[:0]=[str(Path.cwd()),str(UP)]
sys.setrecursionlimit(max(sys.getrecursionlimit(),5000))
import strategy_r2 as s
from signal_sv import *
from strategy_r2 import wx,du,jm,f,nt,R,groups,costs
from functools import lru_cache
from types import SimpleNamespace as NS
from concurrent.futures import ProcessPoolExecutor
from tools.market.jm8_v11 import write_frozen
import robust,measure
prior=R/'z8-sw04_20261227'
market=R/'z8-third34-35_20261223'
clock=R/'z8-wx02-cycle_20261226'
daily=R/'z8-wx22-daily_20261226'
feat=R/'z8-wx20-opportunity_20261226'
solo=R/'z8-marginal237_20261224'
failed=R/'z8-sv01_20261227'
out=R/'z8-sv01-r2_20261227'
shocks=['delay','lag1','vlag','vhalf','vstale','half','stuck','thin','cross5','overlap']
@lru_cache(None)
def sources():
    with np.load(feat/'features.npz') as z:
        ds=z['dates'];assert z['names'].tolist()[9:11]==['SOXX','SMH']
        px=z['px'][:,9:11]
    with np.load(market/'market.npz')as u:
        assert u['assets'][-1]=='SPY' and np.array_equal(ds,u['days'][-len(ds):])
        spy=np.log(u['cl'][-len(ds):,-1])
    with np.load(clock/'clock.npz')as z:
        assert np.array_equal(z['dates'],ds)
        phase=z['semi21'][:-1]
        np.testing.assert_allclose(np.diff(z['price'][1]),np.diff(px.mean(1)),atol=1e-10)
    entries=wx.data(clock,'repairs')
    events=np.array([int(q['index'])for q in entries if q['asset']=='semi'and int(q['fast'])==21])
    a=dict(dates=ds,prices=px,market=spy,phase=phase,repairs=events)
    with np.load(prior/'paths.npz')as u:
        np.testing.assert_array_equal(u['dates'],ds)
        for c in costs:a[c]=u[c]
    for c in costs:
        with np.load(daily/(c+'.npz'))as z,np.load(solo/(c+'.npz'))as u:
            assert np.array_equal(z['dates'],ds)and np.array_equal(u['dates'],ds)
            np.testing.assert_allclose(z['base'],a[c][:-1,4:],atol=1e-10)
            a[c+'_unit']=z['unit'];a[c+'_standalone']=z['standalone']
            a[c+'_ugross']=abs(z['reference']).sum(1)/(z['budget']*1.05*z['mult'])
            a[c+'_uturn']=u['turn'][:,1]/1.05
        bank=path_bank(px[:-1],spy[:-1],a[c][:-1,4:])
        for n in [350,982,1183]:
            np.testing.assert_array_equal(path_bank(px[:n],spy[:n],a[c][:n,4:]),bank[:,:n])
        assert (bank>0).all()and (bank<=1).all() and (bank[0]==1.).all()
        a[c+'_bank']=bank
    return a

# Within this simulation only, keep the unreduced allocation as an obligation
# to prevent the third sleeve or 351 using paper proceeds twice.
def wrap(original,scale,offset,native,trace):
    prev_keep=None;last=0.;cut=False
    def alloc(i,total,held,prev_core,common):
        nonlocal prev_keep,last,cut
        carry=held.copy()
        if cut and prev_keep is not None:
            hold=carry[4:]
            carry[4:]=np.where(abs(prev_keep)>abs(hold),prev_keep,hold)
        v=common[4:].copy()
        reserve,credit,marked=original(i,total,carry,prev_core,common)
        row=alloc.last=original.last
        j=offset+i
        prev_keep=common[4:].copy()*(total-reserve)
        m=scale[j];cut=m<1.-1.e-12
        before=row['vratio']
        old=row['resize']
        common[4:]*=m
        final=before*m
        debit=row['reserve'] if final==1. else 1-(1-row['reserve'])*final
        resize=0. if native else abs(debit-last)*sum(abs(v))
        last=debit
        # The original ledger assigns the entire V7 size change to the third leg.
        # Only the differential charge is attributed back to V7 after settlement.
        diff=(resize-old)*trace['fee']
        credit-=total*diff
        row.update(vratio=final,resize=resize,third=credit)
        trace['rows'].append([m,before,diff,old*trace['fee']])
        return reserve,credit,marked
    if hasattr(original,'observe'):alloc.observe=original.observe
    return alloc

@lru_cache(None)
def build_engine(clean):
    # No change to historical packages. The only hook is the portfolio allocation result.
    changes=[('        return alloc,tr','        return wrap(alloc,scale,offset,native,trace_sv),tr')]
    return s.private_fn(s.run,changes,wrap=wrap)

def replay(c,k,tag,plan=None,ratio=None):
    a=sources()
    tag=tag.split('_match')[0]
    mode='native' if tag=='native'else 'fixed' if tag=='fixed' else 'compound'
    scale=apply(a[c+'_bank'],k,plan,tag)
    if ratio is not None:scale=np.full_like(scale,ratio)
    normal=tag in ('normal','fixed','native')
    case=tag if tag in ('delay','half','stuck','thin','cross5','overlap') else 'delay' if tag=='lag1' else 'normal'
    trace={'fee':du.ctx[c,'funded'].fee,'rows':[]}
    binds=dict(trace_sv=trace,scale=scale)
    if tag=='lag1':
        binds['jm']=NS(**(vars(jm)|dict(engine=s.private_fn(jm.engine,[('delayed=late','delayed=False')]))))
    engine=jm.locally(build_engine(tag=='lag1'),**binds)
    p=engine(c,BASE,case,mode=mode)
    sv=np.asarray(trace['rows']);n=len(sv)
    assert n==len(p['nav'])-1
    np.testing.assert_allclose(sv[:,0],scale[-n:])
    p['sv']=sv
    p['legs'][:,1]-=sv[:,2]
    p['legs'][:,2]+=sv[:,2]
    np.testing.assert_allclose(p['legs'].sum(1),np.diff(p['nav'])/p['nav'][:-1],atol=1e-10)
    np.testing.assert_allclose(p['book'][:,10],sv[:,2]+sv[:,3],atol=1e-12)
    z=a[c][-n-1:-1].copy()
    if case=='delay':z=np.vstack((z[:1],z[:-1]))
    np.testing.assert_allclose(p['target'][:,4:],z[:,4:]*((1-p['book'][:,0])*sv[:,1]*sv[:,0])[:,None],atol=1e-10)
    if ratio is None and k==BASE and tag in ('normal','fixed','native','delay','half','stuck','lag1','overlap','thin','cross5'):
        idx=next(x['index'] for x in wx.read_json(prior/'index.json') if x['key']==BASE and x['cost']==c and x['scenario']==tag)
        with np.load(prior/'paths.npz')as ref:
            for name in ['nav','cal','gross','target','held','legs','book']:
                np.testing.assert_allclose(p[name],ref[str(idx)+'_'+name],atol=1e-7,rtol=1e-10,err_msg=tag+name)
    return p

