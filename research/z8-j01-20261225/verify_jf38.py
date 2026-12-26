"""Verify JF38 from the delivered daily paths, no API or trading permissions."""
from pathlib import Path
import csv,hashlib,json
import numpy as np
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    root=base+'research/'
    folder=lambda n:root+'z8-jf'+n+'_20261226/'
    cat=base+'backtest_catalog/z8-jf38-summary_20261226/JF38'
    binding=read(cat+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(s in n.lower()for s in ('jf33','jf34','jf38')):assert sha(n)==h,n
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_jf38_report.py')==binding['renderer']
    for k,h in binding['sources'].items():

        p=root+k+'/'
        assert sha(p+'results.json')==h
        r=read(p+'results.json')
        assert sha(p+'protocol.json')==r['protocol_sha256']
        for n,v in r['artifacts_sha256'].items():assert sha(p+n)==v
    for location,infile,totals,summary in [('34-38','34-plans',188,'38-summary'),('34p','34p-signals-r2',54,'34p-summary')]:
        z=dict(np.load(file(folder(location)+'paths.npz')))
        metrics=rows(folder(location)+'metrics.csv')
        assert len(metrics)==totals
        for i,q in enumerate(metrics):
            nav=z['nav'][i];cal=z['cal'][i]
            assert len(nav)==1301
            assert abs(max(1-cal/np.maximum.accumulate(cal))-float(q['dd']))<1.e-10
            assert abs(nav[-1]/nav[0]-1-float(q['total']))<1.e-8
            if q['scenario']!='compound':
                np.testing.assert_allclose(np.diff(nav)/nav[:-1]*75000,z['book'][i,:,0],atol=1.e-7)
                v=z['actions'][i]
                np.testing.assert_allclose(v[1:,:,1],z['hold'][i,:-1],atol=1.e-6)
                np.testing.assert_allclose(v[:,:,0]-v[:,:,2],v[:,:,3]-v[:,:,4]+v[:,:,5],atol=1.e-7)
                assert (v[:,:,2]<=v[:,:,0]+1.e-9).all()
                assert np.max(abs(v[:982,3]))<1.e-7
        ix={(r['cost'],r['key']):i for i,r in enumerate(metrics)if r['scenario']=='normal'}
        for c in ['main','stress']:
            a=np.load(file(folder(infile)+c+'.npz'))
            assert a['lim'].min()>=.925-1.e-9 and a['lim'].max()<=1
            assert a['pending'].min()>=-1.e-9 and a['pending'].max()<=.5+1.e-9
            for r in rows(folder(summary)+'summary.csv'):
                if r['cost']!=c or r['scenario']!='normal':continue
                l,h={'all':(0,1300),'pre':(0,982),'post':(982,1300)}[r['phase']]
                def change(k):
                    y=z['nav'][ix[c,k]]
                    return y[h]/y[l]
                for j,col in [(0,'relative'),(1,'vs_up')]:
                    assert abs(change(r['key'])/change(a['keys'][j])-1-float(r[col]))<1.e-9
    p=rows(folder('34p-signals-r2')+'signals.csv')
    saved={(q['asset'],q['day']):float(q['predicted']) for q in p}
    for r in rows(folder('33-eligible')+'predictions.csv'):
        assert abs(saved[r['asset'],r['day']]-float(r['flow']))<1.e-10
    for r in rows(folder('34p-signals-r2')+'folds.csv'):assert r['fit']<r['start']
    for r in rows(folder('38-effects')+'events.csv'):
        assert abs((1+float(r['base']))/(1+float(r['removed']))-1-float(r['impact']))<1.e-10
    for r in rows(folder('34-plans')+'features.csv'):
        assert r['cut']<=r['date']
        assert r['asset']!='HYPE' or r['date']>='2025-09-05'
    for n in ('33-lift','34p-signals'):
        assert sha(folder(n)+'protocol.json')==read(folder(n)+'failed_run.json')['protocol']
    print('OK: 242 paths, actual inventory, BTC/ETH/SOL/HYPE permissions, two baselines and forecast alignment')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)