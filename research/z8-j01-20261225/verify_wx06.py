"""Read-only, offline verification of WX06 delivery. Install NumPy, use original Git bytes."""
from pathlib import Path
import csv,json,hashlib
import numpy as np
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    folder=lambda tag:base+'research/z8-wx06-'+tag+'_20261226/'
    cat=base+'backtest_catalog/z8-wx06-eval_20261226/WX06'
    w,s,z,t,x=[folder(n)for n in ('water','native-r2','eval','dates','isolation')]
    for n,h in read('manifest.json').items():
        if 'wx06'in n.lower():assert sha(n)==h,n
    binding=read(cat+'.binding.json')
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_wx06_report.py')==binding['renderer']
    assert sha(z+'report.md')==binding['report'] and sha(z+'state.json')==binding['state']
    for k,h in binding['sources'].items():
        p=base+'research/'+k+'/'
        assert sha(p+'results.json')==h
        r=read(p+'results.json')
        assert sha(p+'protocol.json')==r['protocol_sha256']
        for name,d in r['artifacts_sha256'].items():assert sha(p+name)==d
    assert len(rows(w+'index.csv'))==94
    for q in rows(w+'index.csv'):assert sha(w+'parts/'+q['file'])==q['sha256']
    data=dict(np.load(file(z+'summary.npz')))
    ix={(r['key'],r['cost'],r['case']):int(r['i'])for r in rows(z+'index.csv')}
    spans={n:(l,r)for n,l,r in read(w+'protocol.json')['parameters']['spans']}
    D=np.array(data['dates'],dtype='datetime64[D]').astype(int);D-=D[0]
    np.testing.assert_allclose(data['cal'][:,D],data['nav'],rtol=1.e-11)
    b=data['book']
    np.testing.assert_allclose(b[:,:,1:4].sum(2),b[:,:,0],atol=1e-6)
    np.testing.assert_allclose(b[:,:,0],np.diff(data['nav'])/data['nav'][:,:-1]*75000,atol=1e-6)
    tr=data['trace']
    assert np.all(tr[:,:,1]+1.e-9>=np.maximum(tr[:,:,2],tr[:,:,3]))
    for r in rows(z+'metrics.csv'):
        k,c,a=r['key'],r['cost'],r['case']
        l,h=spans[r['phase']];i=ix[k,c,a];j=ix['J01',c,a]
        v=data['nav'][i];u=data['nav'][j];e=data['cal'][i,D[l]:D[h]+1]
        o=data['sales'][i,l:h];flow=o.sum((0,1,2))
        expect=[v[h]/v[l]/(u[h]/u[l])-1,(v[h]/v[l])**(365.25/(D[h]-D[l]))-1,max(1-e/np.maximum.accumulate(e)),flow[1]/flow[0],data['peaks'][i,l:h,2].max()]
        np.testing.assert_allclose(expect,[float(r[n])for n in ('relative','cagr','dd','reduce_timely','uplift')],atol=1.e-9)
        assert int(r['overlap'])==int(np.sum(((o[:,:,:,0]-o[:,:,:,1]).sum((1,2))>1.e-6)&(data['bought'][i,l:h]>1.e-6)))
    for r in rows(x+'orders.csv'):
        assert abs(sum(float(r[t])for t in ('price','extra','saved_fee'))-float(r['net']))<1.e-6
    nt=np.load(file(s+'native.npz'))['nav']
    for i,r in enumerate(rows(s+'native.csv')):
        assert abs(nt[i,-1]/nt[i,0]-1-float(r['total']))<1e-9
        assert float(r['need'])>=float(r['backend'])-1.e-6
    omit=np.load(file(t+'paths.npz'))['nav']
    for i,r in enumerate(rows(t+'days.csv')):
        ref=data['nav'][ix['J01',r['cost'],'normal']]
        assert abs(omit[i,-1]/ref[-1]-1-float(r['rel']))<1.e-10
        if r['key']=='D25'and r['count']=='3':assert float(r['rel'])<0
    assert len(rows(z+'gates.csv'))==16 and all(r['status']=='未通过'for r in rows(z+'gates.csv'))
    print('OK: WX06 artifact hashes, 94 ledgers, 282 scorecards, isolated orders, 144 native paths and date omissions')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)