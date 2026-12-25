"""Verify J54 from the delivered daily paths, no API or trading permissions."""
from pathlib import Path
import csv,hashlib,json
import numpy as np
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    root=base+'research/'
    folder=lambda n:root+'z8-j'+n+'_20261225/'
    cat=base+'backtest_catalog/z8-j54-summary_20261225/J54'
    binding=read(cat+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(s in n.lower()for s in ('j48','j54')):assert sha(n)==h,n
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_j54_report.py')==binding['renderer']
    for k,h in binding['sources'].items():

        p=root+k+'/'
        assert sha(p+'results.json')==h
        r=read(p+'results.json')
        assert sha(p+'protocol.json')==r['protocol_sha256']
        for n,v in r['artifacts_sha256'].items():assert sha(p+n)==v
    z=dict(np.load(file(folder('48-54')+'paths.npz')))
    metrics=rows(folder('48-54')+'metrics.csv')
    assert len(metrics)==140 and len(rows(folder('54-robust')+'withdrawals.csv'))==366
    for i,q in enumerate(metrics):
        nav=z['nav'][i];cal=z['cal'][i]
        assert len(nav)==1301
        assert abs(max(1-cal/np.maximum.accumulate(cal))-float(q['dd']))<1.e-10
        assert abs(nav[-1]/nav[0]-1-float(q['total']))<1.e-8
        if q['scenario']=='compound':continue
        a=z['stages'][i]
        np.testing.assert_allclose(a[:,3],a[:,4]+a[:,2]-a[:,5],atol=1.e-10)
        np.testing.assert_allclose(np.diff(nav)/nav[:-1]*75000,z['book'][i,:,0],atol=1.e-7)
        np.testing.assert_allclose(a[1:,1]*a[1:,8],z['hold'][i,:-1].sum(1),atol=1.e-6)
        if q['key'].startswith('Z8.J49'):assert max(a[:,4])<1.e-10
    ix={(r['cost'],r['key']):i for i,r in enumerate(metrics)if r['scenario']=='normal'}
    path=folder('54-locked')
    base=metrics[0]['key']
    locked=dict(np.load(file(path+'paired.npz')))
    for i,r in enumerate(rows(path+'summary.csv')[::3]):
        j=ix[r['cost'],base];b=z['book'][j]
        np.testing.assert_allclose(locked['book'][i][:,[2,3,4,23,24]],b[:,[2,3,4,23,24]],rtol=0,atol=1.e-7)
        assert abs(float(r['locked'])-(locked['nav'][i,-1]/z['nav'][j,-1]-1))<1.e-10
    for r in rows(folder('54-dose')+'summary.csv'):assert abs(float(r['gap']))<.001
    for r in rows(folder('54-breakdown')+'parts.csv'):
        assert abs(float(r['cash'])-sum(float(r[k])for k in ('crypto','third','v7')))<1.e-6
    print('OK: evidence hashes, 140 paths, positions, funding locks, dose and attribution')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)