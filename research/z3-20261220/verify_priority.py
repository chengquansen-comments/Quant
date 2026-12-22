"""Verify priority research from the frozen evidence using the standard library."""
import hashlib,json
from pathlib import Path
def verify(root,resolve):
    def read(p):return json.loads(resolve(p).read_bytes())
    def sha(p):return hashlib.sha256(resolve(p).read_bytes()).hexdigest()
    m=read('manifest.json')
    for name,h in m.items():
        if 'priority' in name.lower():assert sha(name)==h,name
    folder='data/local/soxs_template/'
    r=folder+'research/'
    rep=folder+'backtest_catalog/z3-priority-check_20261223'
    bind=read(rep+'.binding.json')
    assert sha(rep+'.html')==bind['html']
    for name,hashes in bind['sources'].items():
        sub=r+name+'/'
        for f,h in hashes.items():assert sha(sub+f)==h
        led=read(sub+'ledger.json');v=read(sub+'results.json')
        ds=led['dates'];i=ds.index('2025-09-05')
        assert len(ds)==1309 and i==982
        if 'check' in name:
            for tag,t in v['results'].items():
                for c,rows in t.items():
                    for period in ('pre','post','full'):
                        row=rows[period]
                        assert abs(sum(row['parts'])-row['delta'])<1e-5
            continue
        parent=sub.replace('buypriority-r2','buypriority')
        assert sha(parent+'target.json')==v['targets']
        for k,j in led['paths'].items():
            for c,q in j.items():
                stats=v['results'][k][c]['fixed']
                nav=q['nav']
                assert len(nav)==len(ds)
                for l,e,window in [(0,len(nav)-1,None),(0,i,'pre'),(i,len(nav)-1,'post')]:
                    x=stats['phase'][window] if window else stats
                    cash=75000*sum(b/a-1 for a,b in zip(nav[l:e],nav[l+1:e+1]))
                    assert abs(cash-x['pnl'])<1e-5
        print(name,len(led['paths']),'verified')
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    verify(root,lambda name:root/name)
