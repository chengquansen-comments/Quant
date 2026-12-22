"""Offline verification. No credentials, private data or network needed."""
from pathlib import Path
import json,hashlib
def verify(resolve):
    def read(n):return json.loads(resolve(n).read_bytes())
    def sha(n):return hashlib.sha256(resolve(n).read_bytes()).hexdigest()
    for n,h in read('manifest.json').items():
        if 'z3-v29' in n.lower() or 'z3_v29_' in n or n=='verify_v29.py':assert sha(n)==h,n
    base='data/local/soxs_template/'
    html=base+'backtest_catalog/z3-v29-expiry_20261223'
    b=read(html+'.binding.json')
    assert sha(html+'.html')==b['html']
    for name,hashes in b['sources'].items():
        for k,h in hashes.items():assert sha(base+'research/'+name+'/'+k)==h
    def data(s,n):return read(base+'research/z3-v29-expiry'+s+'_20261223/'+n+'.json')
    results=data('','results')['results'];led=data('','ledger')
    ds=led['dates'];i=ds.index('2025-09-05');assert len(ds)==1309 and i==982
    def cash(nav,l,r):return 75000*sum(y/x-1 for x,y in zip(nav[l:r],nav[l+1:r+1]))
    for k,s in led['paths'].items():
        for c,m in s.items():
            t=results[k][c]['fixed']
            for tag,l,r in [('pre',0,i),('post',i,len(ds)-1),('full',0,len(ds)-1)]:
                assert abs(t['phase'][tag]['pnl']-cash(m['nav'],l,r))<1e-5
    paths=data('-events','ledger')['paths']
    for k,q in data('-events','results')['results'].items():
        for c in ('main','stress'):
            ref=led['paths']['Z3.V18-u50@0.1.0'][c]['nav']
            for tag in ['best1','best3','peak','low']:
                nav=paths['/'.join([k,c,tag])]
                for n,(l,r) in enumerate([(0,len(ds)-1),(0,i),(i,len(ds)-1)]):
                    assert abs(q[c][tag][n]-cash(nav,l,r)+cash(ref,l,r))<1e-5
    print('verified',len(led['paths']),len(paths))
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
