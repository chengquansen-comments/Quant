"""Validate the published V35 timing paths using only Python's standard library."""
from pathlib import Path
import hashlib,json
def verify(resolve):
    def read(n):return json.loads(resolve(n).read_bytes())
    def sha(n):return hashlib.sha256(resolve(n).read_bytes()).hexdigest()
    for n,h in read('manifest.json').items():
        if 'z3-v35' in n.lower() or 'z3_v35_' in n or n=='verify_v35.py':assert sha(n)==h,n
    base='data/local/soxs_template/'
    html=base+'backtest_catalog/z3-v35-close-r2_20261223'
    b=read(html+'.binding.json')
    assert sha(html+'.html')==b['html']
    folder=base+'research/z3-v35-close-r2_20261223/'
    for name,h in b['sources']['z3-v35-close-r2_20261223'].items():assert sha(folder+name)==h
    a=read(folder+'results.json')
    led=read(folder+'ledger.json')
    ds=led['dates'];i=ds.index('2025-09-05');assert len(ds)==1309 and i==982
    def cash(nav,l,r):return 75000*sum(y/x-1 for x,y in zip(nav[l:r],nav[l+1:r+1]))
    for k,s in led['paths'].items():
        for c,m in s.items():
            t=a['results'][k][c]['fixed']
            for tag,l,r in [('pre',0,i),('post',i,len(ds)-1),('full',0,len(ds)-1)]:
                assert abs(t['phase'][tag]['pnl']-cash(m['nav'],l,r))<1e-5
    for k,comp in a['audits'].items():
        for c in ['main','stress']:
            nav=led['stress_paths'][k+'/'+c+'/top']
            ref=led['paths'][comp['control']][c]['nav']
            assert abs(cash(nav,0,1308)-cash(ref,0,1308)-comp[c]['top']['delta'])<1e-5
    print(len(led['paths']),'paths and',len(a['audits']),'audits verified')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
