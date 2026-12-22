"""Verify primary ledgers and independent best / top-three replays."""
from pathlib import Path
import hashlib,json
def verify(resolve):
    def read(n):return json.loads(resolve(n).read_bytes())
    def sha(n):return hashlib.sha256(resolve(n).read_bytes()).hexdigest()
    for name,h in read('manifest.json').items():
        if 'z3-v25' in name.lower() or 'z3_v25_' in name or name=='verify_v25.py':assert sha(name)==h,name
    base='data/local/soxs_template/'
    html=base+'backtest_catalog/z3-v25-restore_20261223'
    b=read(html+'.binding.json')
    assert sha(html+'.html')==b['html']
    for name,hashes in b['sources'].items():
        for k,h in hashes.items():assert sha(base+'research/'+name+'/'+k)==h
    def data(s,n):return read(base+'research/z3-v25-'+s+'_20261223/'+n+'.json')
    a=data('restore','results');led=data('restore','ledger')
    d=led['dates'];i=d.index('2025-09-05');assert len(d)==1309 and i==982
    def cash(nav,l=0,r=1308):return 75000*sum(y/x-1 for x,y in zip(nav[l:r],nav[l+1:r+1]))
    for k,s in led['paths'].items():
        for c,m in s.items():
            t=a['results'][k][c]['fixed']
            for tag,l,r in [('pre',0,i),('post',i,len(d)-1),('full',0,len(d)-1)]:
                assert abs(t['phase'][tag]['pnl']-cash(m['nav'],l,r))<1e-5
    paths=data('recheck','ledger')['paths']
    for k,q in data('recheck','results')['tests'].items():
        for c in ('main','stress'):
            ref=led['paths'][q['reference']][c]['nav']
            for tag,l,r in [('pre',0,i),('post',i,len(d)-1),('full',0,len(d)-1)]:
                for j,n in enumerate(('1','3'),1):
                    path=paths['/'.join([k,c,tag,n])]
                    assert abs(q[c][tag][j]-cash(path,l,r)+cash(ref,l,r))<1e-5
    print('verified',len(led['paths']),len(paths))
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
