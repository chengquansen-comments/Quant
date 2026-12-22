"""Standard-library reproduction of the cash and attribution checks."""
from pathlib import Path
import hashlib,json,math
def verify(resolve):
    def read(n):return json.loads(resolve(n).read_bytes())
    def sha(n):return hashlib.sha256(resolve(n).read_bytes()).hexdigest()
    m=read('manifest.json')
    for name,h in m.items():
        if 'z3-v18-' in name.lower() or 'z3_v18_' in name or name in ['Z3-V18.md','verify_v18.py']:
            assert sha(name)==h,name
    base='data/local/soxs_template/'
    report=base+'backtest_catalog/z3-v18-origins_20261223'
    b=read(report+'.binding.json')
    assert sha(report+'.html')==b['html']
    for name,hashes in b['sources'].items():
        for k,h in hashes.items():assert sha(base+'research/'+name+'/'+k)==h
    def data(s,n):return read(base+'research/z3-v18-'+s+'_20261223/'+n+'.json')
    for s in ('origins','retry'):
        results=data(s,'results')
        led=data(s,'ledger')
        assert len(led['dates'])==1309 and led['dates'][982]=='2025-09-05'
        for k,paths in led['paths'].items():
            for c,p in paths.items():
                nav=p['nav']
                cash=[75000*(y/x-1) for x,y in zip(nav,nav[1:])]
                for phase,l,r in [('pre',0,982),('post',982,1308),('full',0,1308)]:
                    assert abs(sum(cash[l:r])-results['results'][k][c]['fixed']['phase'][phase]['pnl'])<1e-5
        print(s,len(led['paths']),'variants checked')
    first=data('origins','results')
    second=data('overlap','results')
    original=data('overlap','ledger')['paths']
    for c in ('main','stress'):
        for idx,(phase,l,r) in enumerate([('pre',0,982),('post',982,1308),('full',0,1308)]):
            def val(m):
                nav=original[f'Z3.V18-cash-first-{m:02d}@0.1.0'][c][l:r+1]
                return 75000*sum(y/x-1 for x,y in zip(nav,nav[1:]))
            cash=[val(i) for i in range(32)]
            for bit,n in enumerate(('dip','break','reopen','btc','other')):
                q=1<<bit
                phi=sum((cash[i+q]-cash[i])/(5*math.comb(4,bin(i).count('1'))) for i in range(32) if not i&q)
                assert abs(phi-second['results'][c]['attribution'][n][idx])<1e-5
            assert abs(cash[31]-cash[0]-first['attribution'][c][phase]['wait'])<1e-5
    print('matched cash & Shapley values verified')
if __name__=='__main__':verify(lambda p:Path(__file__).resolve().parent/p)
