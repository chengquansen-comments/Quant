"""Verify JV04 from the delivered daily paths, no API or trading permissions."""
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
    cat=base+'backtest_catalog/z8-jv-summary_20261226/JV04'
    binding=read(cat+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(s in n.lower()for s in ('jv',)):assert sha(n)==h,n
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_jv_report.py')==binding['renderer']
    for k,h in binding['sources'].items():

        p=root+k+'/'
        assert sha(p+'results.json')==h
        r=read(p+'results.json')
        assert sha(p+'protocol.json')==r['protocol_sha256']
        for n,v in r['artifacts_sha256'].items():assert sha(p+n)==v
    z=dict(np.load(file(folder('01-04')+'paths.npz')))
    metrics=rows(folder('01-04')+'metrics.csv')
    assert len(metrics)==158 and len(rows(folder('-audit')+'withdrawals.csv'))==420
    for i,q in enumerate(metrics):
        nav=z['nav'][i];cal=z['cal'][i]
        assert len(nav)==1301
        assert abs(max(1-cal/np.maximum.accumulate(cal))-float(q['dd']))<1.e-10
        assert abs(nav[-1]/nav[0]-1-float(q['total']))<1.e-8
        if q['scenario']!='compound':
            np.testing.assert_allclose(np.diff(nav)/nav[:-1]*75000,z['book'][i,:,0],atol=1.e-7)
    ix={(r['cost'],r['key']):i for i,r in enumerate(metrics)if r['scenario']=='normal'}
    for c in ['main','stress']:
        a=np.load(file(folder('-signals')+c+'.npz'))
        np.testing.assert_allclose(a['share'].sum(2),1.)
        for j,k in enumerate(a['keys']):
            b=ix[c,a['keys'][0]]
            if 'JV02' in k:np.testing.assert_array_equal(z['nav'][ix[c,k],:983],z['nav'][b,:983])
            if 'JV01' in k:np.testing.assert_array_equal(a['votes'][j],a['votes'][0])
            if 'JV03' in k:np.testing.assert_array_equal(a['dyn25'][j],a['dyn25'][0])
    old=np.load(file(folder('-transfer')+'interval.npz'))
    new=np.load(file(folder('-transfer-r2')+'interval.npz'))
    np.testing.assert_array_equal(old['nav'],new['nav'])
    for i,r in enumerate(rows(folder('-transfer-r2')+'interval.csv')):
        c=r['cost']
        tr=next(q for q in rows(folder('-signals')+'transfers.csv') if q['cost']==c and q['side']=='up'and q['mix']=='100' and q['day']==r['first'])
        assert abs(float(r['share'])-float(tr['actual']))<1.e-10
        assert abs(new['nav'][i,-1]/z['nav'][ix[c,metrics[0]['key']],-1]-1-float(r['after']))<1.e-10
    print('OK: evidence hashes, 158 curves, channel isolation and 10 withdrawals')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)