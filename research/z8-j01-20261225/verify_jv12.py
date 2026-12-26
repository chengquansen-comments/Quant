"""Verify JV12 from the delivered daily paths, no API or trading permissions."""
from pathlib import Path
import csv,hashlib,json
import numpy as np
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    root=base+'research/'
    folder=lambda n:root+'z8-jv'+n+'_20261226/'
    cat=base+'backtest_catalog/z8-jv12-summary_20261226/JV12'
    binding=read(cat+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(s in n.lower()for s in ('jv05','jv12')):assert sha(n)==h,n
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_jv05_report.py')==binding['renderer']
    for k,h in binding['sources'].items():

        p=root+k+'/'
        assert sha(p+'results.json')==h
        r=read(p+'results.json')
        assert sha(p+'protocol.json')==r['protocol_sha256']
        for n,v in r['artifacts_sha256'].items():assert sha(p+n)==v
    z=dict(np.load(file(folder('05-12')+'paths.npz')))
    metrics=rows(folder('05-12')+'metrics.csv')
    assert len(metrics)==176 and len(rows(folder('12-audit')+'withdrawals.csv'))>=400
    for i,q in enumerate(metrics):
        nav=z['nav'][i];cal=z['cal'][i]
        assert len(nav)==1301
        assert abs(max(1-cal/np.maximum.accumulate(cal))-float(q['dd']))<1.e-10
        assert abs(nav[-1]/nav[0]-1-float(q['total']))<1.e-8
        if q['scenario']!='compound':
            np.testing.assert_allclose(np.diff(nav)/nav[:-1]*75000,z['book'][i,:,0],atol=1.e-7)
    ix={(r['cost'],r['key']):i for i,r in enumerate(metrics)if r['scenario']=='normal'}
    for c in ['main','stress']:
        a=np.load(file(folder('05-input')+c+'.npz'))
        np.testing.assert_allclose(a['share'].sum(2),1.)
        np.testing.assert_allclose(a['share'][:,0,0],.35)
        assert len(a['keys'])==28
        assert np.max(np.abs(np.diff(a['crypto'],axis=1)))<.05000001
        assert np.max(np.abs(np.diff(a['v7'],axis=1)))<.05000001
        names=a['keys'].tolist();dates=a['dates'].tolist()
        for r in rows(folder('05-input')+'transfers.csv'):
            if r['cost']!=c or not int(r['executed']):continue
            i=dates.index(r['day'])
            assert dates[i-1]==r['confirm']
            assert abs(float(r['actual'])-a['share'][names.index(r['key']),i,0])<1.e-10
            if r['gap']!='0':
                frac=[.25,.5,1.][int(r['step'])-1]
                assert abs(float(r['actual'])-float(r['prior'])*(1-frac)-frac*float(r['goal']))<1.e-10
        for r in rows(folder('12-summary')+'summary.csv'):
            if r['cost']!=c or r['scenario']!='normal':continue
            l,h={'all':(0,1300),'pre':(0,982),'post':(982,1300)}[r['phase']]
            def change(k):
                y=z['nav'][ix[c,k]]
                return y[h]/y[l]
            for j,col in [(0,'relative'),(1,'vs_up')]:
                assert abs(change(r['key'])/change(names[j])-1-float(r[col]))<1.e-10
    print('OK: JV05-12 hashes, 176 paths, exposure limits, transfer dates and both references')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)