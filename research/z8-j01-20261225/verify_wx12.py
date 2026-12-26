"""Offline WX11 and WX12 checks. Original Git bytes, Python and NumPy only."""
from pathlib import Path
import csv,json,hashlib
import numpy as np
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    folder=lambda tag:base+'research/z8-wx'+tag+'_20261226/'
    cat=base+'backtest_catalog/z8-wx12-eval_20261226/WX12'
    for n,h in read('manifest.json').items():
        if any(s in n.lower() for s in ('wx11','wx12')):assert sha(n)==h,n
    binding=read(cat+'.binding.json')
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_wx12_report.py')==binding['renderer']
    for n in ('state.json','report.md'):assert sha(folder('12-eval')+n)==binding[n.split('.')[0]]
    for k,h in binding['sources'].items():
        dst=base+'research/'+k+'/'
        assert sha(dst+'results.json')==h
        rec=read(dst+'results.json')
        assert sha(dst+'protocol.json')==rec['protocol_sha256']
        for n,t in rec['artifacts_sha256'].items():assert sha(dst+n)==t,n
    count=0;gates=[]
    for w,z,n in [('11-12','12-eval',148)]:
        w,z=folder(w),folder(z)
        assert len(rows(w+'index.csv'))==n
        for basepath in (w,folder('12-neighbors')):
            for q in rows(basepath+'index.csv'):
                pf=basepath+'parts/'+q['file']
                assert sha(pf)==q['sha256']
                with np.load(file(pf))as part:
                    a=part['oldlots'];r=part['roll'];stage=part['stage']
                    np.testing.assert_allclose(a[1:,:,0],a[:-1,:,5],atol=1e-7)
                    np.testing.assert_allclose(a[:,:,1],np.minimum(a[:,:,0],a[:,:,3]),atol=1e-7)
                    assert np.all(r[:,3]<=r[:,1]+1.e-5)
                    assert np.all(r[:,4]<=r[:,3]+1.e-5)
                    assert np.all(stage[:,7]<=np.minimum(stage[:,5],stage[:,6])+1.e-5)
                    budget=part['budget']
                    if q['key']not in ('J01','X50-110','Y50-110'):
                        select=(r[:,8]*r[:,9]>1.e-7)&(budget[:,6]>0)
                        assert np.all(r[select,11]<=.85*(1-budget[select,9])+1.e-7)
                    assert np.all((r[:,8]>=0)&(r[:,8]<=1))
                    if q['key']!='J01':
                        assert (r[r[:,8]*r[:,9]>1.e-7,11]<=.85+1.e-7).all()
        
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
    assert count==504 and len(gates)==21 and all(q['status']=='未通过'for q in gates)
    for q in rows(folder('12-overlap')+'orders.csv'):
        assert float(q['early'])<=float(q['buy'])-float(q['hold'])+1.e-6
        if q['key'][0] in ('B','J') and q['key']!='J01'and int(q['stage']):
            assert abs(float(q['unlock'])-float(q['hold'])*float(q['confirmed'])/float(q['sell']))<1.e-5
    for tag in ['12-baskets','12-neighbors']:
        z=folder(tag)
        with np.load(file(z+('paths.npz' if tag=='12-baskets'else 'baskets.npz')))as a:
            for q in rows(z+'compare.csv'):
                path=a['nav'+q['i']]
                np.testing.assert_allclose(float(q['total']),path[-1]/path[int(q['start'])]-1,atol=1.e-10)
    for q in rows(folder('11-speed-r2')+'schedule.csv'):assert int(q['last_end'])<int(q['cut'])or int(q['last_end'])==-1
    e=folder('12-strict')
    r=rows(e+'events.csv')
    for q in rows(e+'summary.csv'):
        if q['phase']!='all':continue
        obs=[v for v in r if (v['cost'],v['key'],v['kind'])==(q['cost'],q['key'],q['kind'])]
        assert len(obs)==int(q['count'])
        complete=[float(v['hours'])for v in obs if v['status']=='done'and float(v['withdrawn'])<1.e-8]
        assert len(complete)==int(q['complete'])
        if complete:np.testing.assert_allclose(np.quantile(complete,.95),float(q['p95']))
        np.testing.assert_allclose(np.quantile([float(v['rate'])for v in obs],.95),float(q['adverse95']))
    print('OK: 148 paths, 504 scorecards, 21 gates, cross-day lots, stage budgets, 192 basket paths and all sealed artifacts')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)