"""Offline verification for exit execution, without account or exchange calls."""
from pathlib import Path
import hashlib,json
def verify(resolve):
    def read(n):return json.loads(resolve(n).read_bytes())
    def sha(n):return hashlib.sha256(resolve(n).read_bytes()).hexdigest()
    for n,h in read('manifest.json').items():
        if 'z3-v57' in n.lower() or 'z3_v57_' in n or n=='verify_v57.py':assert sha(n)==h,n
    base='data/local/soxs_template/'
    html=base+'backtest_catalog/z3-v57-exit_20261223'
    b=read(html+'.binding.json');assert sha(html+'.html')==b['html']
    for name,hashes in b['sources'].items():
        for k,h in hashes.items():assert sha(base+'research/'+name+'/'+k)==h
    def data(s,n):return read(base+'research/z3-v57-'+s+'_20261223/'+n+'.json')
    a=data('exit','results')['results'];led=data('exit','ledger')
    ds=led['dates'];i=ds.index('2025-09-05');assert len(ds)==1309 and i==982
    def cash(nav,l,r):return 75000*sum(y/x-1 for x,y in zip(nav[l:r],nav[l+1:r+1]))
    for k,s in led['paths'].items():
        for c,m in s.items():
            t=a[k][c]['fixed'];e=t['exits']
            assert all(0<=q['left']<=q['first_hour_left']+1e-6<=q['requested']+2e-6 for q in e)
            assert abs(1-sum(q['left'] for q in e)/sum(q['requested'] for q in e)-t['profile']['full/both']['coverage'])<1e-8
            for tag,l,r in [('pre',0,i),('post',i,len(ds)-1),('full',0,len(ds)-1)]:
                assert abs(t['phase'][tag]['pnl']-cash(m['nav'],l,r))<1e-5
    v=data('risk','results');paths=data('risk','ledger')['paths']
    for k,q in v['results'].items():
        for c in ('main','stress'):
            ref=led['paths']['Z3.V18-u50-mark08@0.1.0'][c]['nav']
            for tag in ('revert1','revert3','aug'):
                nav=paths[k+'/'+c+'/'+tag]
                for j,(l,r) in enumerate(((0,len(ds)-1),(0,i),(i,len(ds)-1))):
                    assert abs(q[c][tag][j]-cash(nav,l,r)+cash(ref,l,r))<1e-5
            for point in v['risk'][k][c].values():
                x,y,z=point['usage']
                assert x+1e-9>=y>=z-1e-9
    print('verified',len(led['paths']),len(paths))
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
