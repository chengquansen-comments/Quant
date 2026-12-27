import hashlib,csv,json,numpy as np
from pathlib import Path
def verify(file):
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    for n,h in read('manifest.json').items():
        if 'wx24' in n.lower():assert sha(n)==h,n
    base='data/local/soxs_template/'
    run=lambda key:base+'research/z8-wx24-'+key+'_20261227/'
    cat=base+'backtest_catalog/z8-wx24-confirm_20261227/WX24'
    rec=read(cat+'.binding.json')
    assert rec['html']==sha(cat+'.html')and rec['report']==sha(run('confirm')+'report.md')
    for key,h in rec['seals'].items():
        n=base+'research/'+key+'/'
        assert sha(n+'results.json')==h
        r=read(n+'results.json')
        assert r['protocol_sha256']==sha(n+'protocol.json')
        for k,x in r['artifacts_sha256'].items():assert x==sha(n+k)
    a=list(csv.DictReader(file(run('check')+'metrics.csv').open(encoding='utf-8-sig')))
    for q in a:
        if q['phase']!='all':continue
        z=np.load(file(run('factorial')+'-'.join([q[k]for k in ['cost','case','key']])+'.npz'))
        x=z['cal'];d=1-x/np.maximum.accumulate(x)
        np.testing.assert_allclose([max(d),(x[-1]/x[0])**(365.25/(len(x)-1))-1],[float(q['dd']),float(q['cagr'])])
        np.testing.assert_allclose(z['nav'][1:]/z['nav'][:-1]-1,z['book'][:,1:4].sum(1)/75000,atol=1.e-9)
        for m in (10,15,20):
            assert (np.maximum.reduceat(d,np.flatnonzero(d<1.e-13))>m/100).sum()==int(q['n'+str(m)])
    print('Verified WX24 paths and hashes')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)