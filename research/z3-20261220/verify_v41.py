"""Verify signal cutoffs, base and reversal ledgers from the published evidence."""
from pathlib import Path
import hashlib,json
def verify(resolve):
    def read(n):return json.loads(resolve(n).read_bytes())
    def sha(n):return hashlib.sha256(resolve(n).read_bytes()).hexdigest()
    for n,h in read('manifest.json').items():
        if any(v in n.lower() for v in ('z3-v41','z3-v50','z3_v41','z3_v50','verify_v41')):assert sha(n)==h,n
    base='data/local/soxs_template/'
    html=base+'backtest_catalog/z3-v41-overnight_20261223'
    bind=read(html+'.binding.json')
    assert sha(html+'.html')==bind['html']
    for folder,items in bind['sources'].items():
        for n,h in items.items():assert sha(base+'research/'+folder+'/'+n)==h
    def data(s,n):return read(base+'research/z3-'+s+'_20261223/'+n+'.json')
    all0=data('v41-all-r2','results')['results'];rev=data('v41-all-r2','ledger')['paths']
    def cash(nav,l,r):return 75000*sum(y/x-1 for x,y in zip(nav[l:r],nav[l+1:r+1]))
    for folder in ['v41-overnight','v50-sell']:
        a=data(folder,'results');ledger=data(folder,'ledger')
        b=data(folder,'protocol')['baseline']
        m=data(folder,'signals')
        assert sha(base+'research/z3-'+folder+'_20261223/signals.json')==a['features']
        assert ledger['dates']==m['dates'] and len(m['clock'])==1308
        assert all(t<cut<sub and cut==sub-1 and (sub*60000+m['origin'])%86400000==0 for t,cut,sub in m['clock'])
        for k,paths in ledger['paths'].items():
            for c,row in paths.items():
                v=a['results'][k][c]['fixed']
                for tag,i,j in [('full',0,1308),('pre',0,982),('post',982,1308)]:
                    assert abs(cash(row['nav'],i,j)-v['phase'][tag]['pnl'])<1e-5
                if k!=b:
                    nav=rev[k+'/'+c]
                    assert abs(cash(nav,0,1308)-a['results'][b][c]['fixed']['pnl']-all0[k][c]['ex3'])<1e-5
    assert len(all0)==48 and len(rev)==96
    print('verified 48 variants and 96 reversal ledgers')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
