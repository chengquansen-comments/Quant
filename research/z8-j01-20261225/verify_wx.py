"""Verify WX01 from the delivered daily paths, no API or trading permissions."""
from pathlib import Path
import csv,hashlib,json
import numpy as np
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    root=base+'research/'
    folder=lambda n:root+'z8-wx'+n+'_20261226/'
    cat=base+'backtest_catalog/z8-wx04-frontiers_20261226/WX01'
    binding=read(cat+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(s in n.lower()for s in ('z8-wx','z8_wx','five-elements-cycle','verify_wx')):assert sha(n)==h,n
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_wx05_report.py')==binding['renderer']
    for k,h in binding['sources'].items():

        p=root+k+'/'
        assert sha(p+'results.json')==h
        r=read(p+'results.json')
        assert sha(p+'protocol.json')==r['protocol_sha256']
        for n,v in r['artifacts_sha256'].items():assert sha(p+n)==v
    assert sha('reports/z3/five-elements-cycle-potential-v1.0.md')==binding['framework']
    assert sha(folder("04-frontiers")+"report.md")==binding['report']
    assert sha(folder("04-frontiers")+"state.json")==binding['state']
    for n in ('03-review','05-links'):
        assert sha(folder(n)+'protocol.json')==read(folder(n)+'failed_run.json')['protocol']
    data=dict(np.load(file(folder('01-ledger')+'detail.npz')))
    clock=dict(np.load(file(folder('02-cycle')+'clock.npz')))
    dates=clock['dates'].tolist()
    assert len(dates)==1301 and dates==data['dates'].tolist() and dates[982]=='2025-09-05'
    index=rows(folder('01-ledger')+'index.csv')
    assert len(index)==118
    from datetime import date
    ordinals=np.array([date.fromisoformat(t).toordinal()for t in dates])
    days=ordinals-ordinals[0]
    scores=rows(folder('04-frontiers')+'all.csv')
    metrics={(r['key'],r['cost'],r['phase']):r for r in scores}
    assert len(metrics)==354
    for meta in index:
        i=int(meta['i']);key=meta['key'];cost=meta['cost']
        n=data['nav'][i];b=data['book'][i];cal=data['cal'][i];o=data['order'][i];f=data['flow'][i]
        np.testing.assert_allclose(n,cal[days],rtol=1.e-10)
        np.testing.assert_allclose(np.diff(n)/n[:-1]*75000,b[:,0],atol=1.e-7)
        np.testing.assert_allclose(o[:,:,0],o[:,:,1]+o[:,:,3],atol=1.e-6)
        np.testing.assert_allclose(o[:,:,1],f[:,:,2],atol=1.e-6)
        assert np.all(f[:,:,0]<=o[:,:,1]+1.e-6)
        t=data['trace'][i];passive=t[:,1]-np.maximum(t[:,2],t[:,3])
        assert min(passive)>-1.e-9
        for ph,l,h in [('all',0,1300),('pre',0,982),('post',982,1300)]:
            r=metrics[key,cost,ph];v=cal[days[l]:days[h]+1];dd=1-v/np.maximum.accumulate(v)
            peaks=np.flatnonzero(dd==0)
            depth=np.maximum.reduceat(dd,peaks)
            assert max(np.diff(np.r_[peaks,len(dd)]))-1==int(r['under_days'])
            for th in [5,10,15,20]:assert sum(depth>th/100)==int(r['n'+str(th)])
            for name,value in [('dd',dd.max()),('ulcer',np.sqrt(np.mean(dd**2))),('passive',passive[l:h].mean()),('cagr',(n[h]/n[l])**(365.25/(days[h]-days[l]))-1),('reduce_timely',f[l:h,1:,0].sum()/o[l:h,1:,0].sum())]:
                assert abs(float(r[name])-value)<1.e-9,(key,ph,name)
    potential=rows(folder('02-cycle')+'potential.csv')
    log=clock['price'][2]
    for q,r in zip(rows(folder('02-cycle')+'analogs.csv'),potential):
        assert q['day']==r['day'] and q['through']<q['day']
        import ast
        idx=np.array([dates.index(t) for t in ast.literal_eval(q['analogs'])])
        assert len(idx)==int(q['k']) and np.diff(np.sort(idx)).min()>=21 and idx.max()+21<int(r['i'])
        path=np.expm1(log[idx[:,None]+np.arange(22)]-log[idx,None])
        assert abs(path.max(1).mean()-float(r['upside']))<1.e-10
        assert abs(-path.min(1).mean()-float(r['downside']))<1.e-10
    front=rows(folder('04-frontiers')+'frontiers.csv')
    for r in front:
        if r['role']!='火金' or r['phase']!='all':continue
        count=sum(float(q['x'])>=float(r['x'])-1.e-10 and float(q['y'])<=float(r['y']) and (float(q['x'])>float(r['x'])+1.e-10 or float(q['y'])<float(r['y'])) for q in front if q['role']==r['role'] and q['phase']==r['phase'])
        assert int(r['front'])==(count==0)
    print('OK: 118 ledgers, 354 scorecards, drawdowns, reserve accounting, fills, analog dates and frontier')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)