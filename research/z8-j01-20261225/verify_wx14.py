"""Offline WX13 and WX14 checks. Original Git bytes, Python and NumPy only."""
from pathlib import Path
import csv,json,hashlib
import numpy as np
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    folder=lambda tag:base+'research/z8-wx'+tag+'_20261226/'
    cat=base+'backtest_catalog/z8-wx14-eval_20261226/WX14'
    for n,h in read('manifest.json').items():
        if any(s in n.lower() for s in ('wx13','wx14')):assert sha(n)==h,n
    binding=read(cat+'.binding.json')
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_wx14_report.py')==binding['renderer']
    for n in ('state.json','report.md'):assert sha(folder('14-eval')+n)==binding[n.split('.')[0]]
    for k,h in binding['sources'].items():
        dst=base+'research/'+k+'/'
        assert sha(dst+'results.json')==h
        rec=read(dst+'results.json')
        assert sha(dst+'protocol.json')==rec['protocol_sha256']
        for n,t in rec['artifacts_sha256'].items():assert sha(dst+n)==t,n
    count=0;gates=[]
    for w,z,n in [('13-14','14-eval',176),('14-add-r2','14-add-eval',80)]:
        w,z=folder(w),folder(z)
        assert len(rows(w+'index.csv'))==n
        for basepath in [w]:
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
                    if q['key'][0] in 'GN':
                        assert np.all(budget[select,9]-budget[select,8]<=int(q['key'][1:])/100.+1.e-7)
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
    assert count==768 and len(gates)==30 and all(q['status']=='未通过'for q in gates)
    for tag in ['14-baskets','14-add-baskets']:
        z=folder(tag)
        with np.load(file(z+'paths.npz'))as a:
            for q in rows(z+'compare.csv'):
                path=a['nav'+q['i']]
                np.testing.assert_allclose(float(q['total']),path[-1]/path[int(q['start'])]-1,atol=1.e-10)
    with np.load(file(folder('13-market')+'matrix.npz'))as a:
        assert np.all(a['days'][a['at']]<=a['ds'])
        assert not np.any(a['loss'][:982,:,3])
        assert np.all(np.linalg.eigvalsh(a['down'])>=-1.e-7)
        for row in rows(folder('13-market')+'events.csv'):
            n,t=int(row['n']),int(row['i']);v=a['r'][:,:n]
            for name,l,r in [('before',-21,0),('incl',-20,1),('after',1,22)]:
                np.testing.assert_allclose(np.corrcoef(v[t+l:t+r].T)[np.triu_indices(n,1)].mean(),float(row[name+'_rho']))
    for q in rows(folder('14-lead-r2')+'folds.csv'):assert q['last']<q['test']
    for q in rows(folder('14-synthesis')+'exit_days.csv'):
        assert float(q['adverse'])<=float(q['sum_low'])+1.e-6
        assert abs(sum(float(q[n]or 0)for n in ('BTC','ETH','SOL','HYPE'))+float(q['adverse']))<1.e-6
    for q in rows(folder('14-synthesis')+'significant_days.csv'):
        assert abs(sum(float(q[n])for n in ('BTC','ETH','SOL','HYPE'))-float(q['net']))<1.e-6
        assert float(q['worst'])>=float(q['loss'])-1.e-7
    print('OK: 256 paths, 768 scorecards, 30 gates, 288 alternate paths, chronological labels and synchronized losses')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)