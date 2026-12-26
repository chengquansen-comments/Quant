"""Verify JD05 from the delivered daily paths, no API or trading permissions."""
from pathlib import Path
import csv,hashlib,json
import numpy as np
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    root=base+'research/'
    folder=lambda n:root+'z8-jd'+n+'_20261226/'
    cat=base+'backtest_catalog/z8-jd05-summary_20261226/JD05'
    binding=read(cat+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(s in n.lower()for s in ('jd0',)):assert sha(n)==h,n
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_jd05_report.py')==binding['renderer']
    for k,h in binding['sources'].items():

        p=root+k+'/'
        assert sha(p+'results.json')==h
        r=read(p+'results.json')
        assert sha(p+'protocol.json')==r['protocol_sha256']
        for n,v in r['artifacts_sha256'].items():assert sha(p+n)==v
    z=dict(np.load(file(folder('01-05')+'paths.npz')))
    metrics=rows(folder('01-05')+'metrics.csv')
    assert len(metrics)==236 and len(rows(folder('05-audit')+'withdrawals.csv'))==584
    for i,q in enumerate(metrics):
        nav=z['nav'][i];cal=z['cal'][i]
        assert len(nav)==1301
        assert abs(max(1-cal/np.maximum.accumulate(cal))-float(q['dd']))<1.e-10
        assert abs(nav[-1]/nav[0]-1-float(q['total']))<1.e-8
        if q['scenario']!='compound':
            np.testing.assert_allclose(np.diff(nav)/nav[:-1]*75000,z['book'][i,:,0],atol=1.e-7)
    ix={(r['cost'],r['key']):i for i,r in enumerate(metrics)if r['scenario']=='normal'}
    for c in ['main','stress']:
        a=np.load(file(folder('01-input-r2')+c+'.npz'))
        np.testing.assert_allclose(a['share'].sum(2),1.)
        np.testing.assert_allclose(a['share'][:,0,0],.35)
        assert len(a['keys'])==46
        assert a['lim'].min()>=.85 and a['lim'].max()<=1.
        names=a['keys'].tolist()
        for k in names:
            if k.startswith('Z8.JH'):
                j=1 if 'JV01' in k else 0
                np.testing.assert_array_equal(z['nav'][ix[c,k],:983],z['nav'][ix[c,names[j]],:983])
        for row in rows(folder('05-summary')+'summary.csv'):
            if row['cost']!=c or row['scenario']!='normal':continue
            l,h={'all':(0,1300),'pre':(0,982),'post':(982,1300)}[row['phase']]
            def change(k):
                y=z['nav'][ix[c,k]]
                return y[h]/y[l]
            for j,col in [(0,'relative'),(1,'vs_up')]:
                assert abs(change(row['key'])/change(names[j])-1-float(row[col]))<1.e-10
    for r in rows(folder('00')+'daily.csv'):
        assert r['close']<=r['day']
        u,d=float(r['u']),float(r['d'])
        assert abs((u-d)/max(u+d,1.e-12)-float(r['x']))<1.e-10
    for q in rows(folder('05-effects-r2')+'pairs.csv'):
        assert abs(sum(float(q[x]) for x in ('BTC','ETH','SOL','HYPE'))-float(q['crypto']))<1.e-6
    for n in ('01-input','05-effects'):
        failed=read(folder(n)+'failed_run.json')
        assert sha(folder(n)+'protocol.json')==failed['protocol']
    print('OK: JD/JH hashes, 236 paths, pre-entry invariance, clocks and leg totals')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)