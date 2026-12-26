"""Offline WX07 and WX08 checks. Original Git bytes, Python and NumPy only."""
from pathlib import Path
import csv,json,hashlib
import numpy as np
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    folder=lambda tag:base+'research/z8-wx'+tag+'_20261226/'
    cat=base+'backtest_catalog/z8-wx08-eval-r2_20261226/WX08'
    for n,h in read('manifest.json').items():
        if any(s in n.lower() for s in ('wx07','wx08')):assert sha(n)==h,n
    binding=read(cat+'.binding.json')
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_wx08_report.py')==binding['renderer']
    for n in ('state.json','report.md','transitions.csv'):assert sha(folder('08-eval-r2')+n)==binding[n.split('.')[0]]
    for k,h in binding['sources'].items():
        dst=base+'research/'+k+'/'
        assert sha(dst+'results.json')==h
        rec=read(dst+'results.json')
        assert sha(dst+'protocol.json')==rec['protocol_sha256']
        for n,t in rec['artifacts_sha256'].items():assert sha(dst+n)==t,n
    for q in rows(folder('07-08-r2')+'feature.csv'):
        assert q['asof']<=q['day'] and (q['asset']!='HYPE' or int(q['t'])>=982)
    count=0;gates=[]
    for w,z,n in [('07-08-r2','08-eval-r2',96),('07-monotone','08-monotone-eval',48)]:
        w,z=folder(w),folder(z)
        assert len(rows(w+'index.csv'))==n
        for q in rows(w+'index.csv'):assert sha(w+'parts/'+q['file'])==q['sha256']
        data=dict(np.load(file(z+'summary.npz')))
        ix={(r['key'],r['cost'],r['case']):int(r['i'])for r in rows(z+'index.csv')}
        spans={n:(l,r)for n,l,r in read(w+'protocol.json')['parameters']['spans']}
        D=np.array(data['dates'],dtype='datetime64[D]').astype(int);D-=D[0]
        np.testing.assert_allclose(data['cal'][:,D],data['nav'],rtol=1.e-11)
        b=data['book'];st=data['stage'];tr=data['trace']
        np.testing.assert_allclose(b[:,:,1:4].sum(2),b[:,:,0],atol=1.e-6)
        np.testing.assert_allclose(b[:,:,0],np.diff(data['nav'])/data['nav'][:,:-1]*75000,atol=1.e-6)
        assert np.all(tr[:,:,1]+1.e-9>=np.maximum(tr[:,:,2],tr[:,:,3]))
        assert np.all(st[:,:,7]<=st[:,:,5]+1.e-6)
        assert np.all(st[:,:,11]<=st[:,:,5]-st[:,:,10]+1.e-6)
        np.testing.assert_allclose(st[:,:,7],st[:,:,9]+st[:,:,10],atol=1.e-6)
        for r in rows(z+'metrics.csv'):
            i=ix[r['key'],r['cost'],r['case']];j=ix['J01',r['cost'],r['case']]
            l,h=spans[r['phase']]
            v=data['nav'][i];u=data['nav'][j];e=data['cal'][i,D[l]:D[h]+1]
            p=data['peaks'][i,l:h,2];s=data['severe'][i,l:h,0]
            expect=[v[h]/v[l]/(u[h]/u[l])-1,(v[h]/v[l])**(365.25/(D[h]-D[l]))-1,max(1-e/np.maximum.accumulate(e)),p.max(),sum(p>.85),s.max(),sum(s>=1)]
            np.testing.assert_allclose(expect,[float(r[q])for q in ('relative','cagr','dd','uplift','hot','breach','fail')],atol=1.e-9)
            count+=1
        gates+=rows(z+'gates.csv')
    assert count==432 and len(gates)==25 and all(q['status']=='未通过'for q in gates)
    for q in rows(folder('08-overlap')+'orders.csv'):
        assert float(q['early'])<=float(q['buy'])-float(q['hold'])+1.e-6
        if q['key'][0] in ('B','J') and q['key']!='J01'and int(q['stage']):
            assert abs(float(q['unlock'])-float(q['hold'])*float(q['confirmed'])/float(q['sell']))<1.e-5
    for tag in ['08-baskets-r2','08-monotone-baskets']:
        z=folder(tag)
        with np.load(file(z+'paths.npz'))as a:
            for q in rows(z+'compare.csv'):
                path=a['nav'+q['i']]
                np.testing.assert_allclose(float(q['total']),path[-1]/path[int(q['start'])]-1,atol=1.e-10)
    print('OK: 144 paths, 432 scorecards, 25 gates, stage budgets, 144 basket paths and all sealed artifacts')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)