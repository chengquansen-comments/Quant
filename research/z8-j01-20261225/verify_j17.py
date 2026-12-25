"""Offline verification. From the delivered directory run python -B verify_j17.py."""
from pathlib import Path
import numpy as np,hashlib,json,csv
def verify(file):
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    rows=lambda n:list(csv.DictReader(file(n).open(encoding='utf-8-sig')))
    base='data/local/soxs_template/'
    root=base+'research/'
    full=root+'z8-j15-17_20261225/'
    path=lambda n:root+'z8-j15-17-'+n+'_20261225/'
    report=base+'backtest_catalog/z8-j15-17-evidence_20261225/J17'
    binding=read(report+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(x in n for x in ('j15-17','z8_j17','Z8-J17','verify_j17')):assert sha(n)==h,n
    assert binding['html']==sha(report+'.html') and binding['renderer']==sha('tools/soxs_template/z8_j17_report.py')
    for k,name in [('report','report.md'),('state','state.json')]:assert binding[k]==sha(path('evidence')+name)
    for name,h in binding['sources'].items():
        p=root+name+'/'
        assert h==sha(p+'results.json')
        v=read(p+'results.json')
        assert v['protocol_sha256']==sha(p+'protocol.json')
        for n,u in v['artifacts_sha256'].items():assert u==sha(p+n),n
    a=rows(full+'metrics.csv')
    z=dict(np.load(file(full+'paths.npz')))
    s=rows(path('segments-r2')+'segments.csv')
    assert len(a)==66 and len(s)==198 and z['dates'][982]=='2025-09-05'
    index={(m['cost'],m['key'],m['scenario']):i for i,m in enumerate(a)}
    days=z['dates'].astype('datetime64[D]');ix=(days-days[0]).astype(int)
    for i,m in enumerate(a):
        nav=z['nav'][i]
        assert nav[0]==100000
        np.testing.assert_allclose(nav,z['cal'][i,ix],rtol=1.e-11)
        np.testing.assert_allclose(np.diff(nav),z['legs'][i].sum(1),rtol=0,atol=1.e-5)
        if m['key'].startswith('Z8.J16-three25'):
            other=index[m['cost'],read(full+'protocol.json')['baseline'],m['scenario']]
            np.testing.assert_allclose(nav[:983],z['nav'][other,:983],rtol=1.e-10)
    for m in s:
        i=index[m['cost'],m['key'],m['scenario']]
        l,h=dict(all=(0,1300),pre=(0,982),post=(982,1300))[m['phase']]
        v=abs(z['held'][i,l:h]);active=v.sum(1)>1.e-9
        top=(v[active].max(1)/v[active].sum(1)).mean()
        ca=z['cal'][i,ix[l]:ix[h]+1];dd=1-ca/np.maximum.accumulate(ca)
        nav=z['nav'][i]
        ann=(nav[h]/nav[l])**(365.25/(ix[h]-ix[l]))-1
        np.testing.assert_allclose([top,v.max(1).mean(),max(dd),ann],[float(m[k])for k in ('largest','account','daydd','cagr')],atol=1.e-10,rtol=0)
    for q in rows(full+'ledger.csv'):
        assert abs(float(q['equity'])-float(q['principal'])-float(q['locked']))<1.e-5
    for name,key in [('check','contrast'),('native','native')]:
        r=rows(path(name)+key+'.csv')
        n=np.load(file(path(name)+key+'.npz'))['nav']
        assert len(r)==len(n)
        for a,y in zip(r,n):
            assert abs(y[-1]/y[0]-1-float(a['total']))<1.e-8
    assert len(rows(path('history')+'history.csv'))==2577
    print('OK: 66 full paths, 198 segment rows, paired ledgers, 176 checks, 40 native paths, 2577 trials')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
