"""Offline JY06-12 audit. Run with NumPy in the original Git checkout."""
import json,csv,hashlib
from pathlib import Path
import numpy as np
def verify(file):
    base='data/local/soxs_template/'
    folder=lambda n:base+'research/z8-jy'+n+'_20261227/'
    read=lambda n:json.loads(file(n).read_bytes())
    digest=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    def rows(n,k):return list(csv.DictReader(file(folder(n)+k+'.csv').open(encoding='utf-8-sig')))
    for n,h in read('manifest.json').items():
        if any(z in n.lower()for z in ['jy06','jy11','jy_structure','jy6']):assert digest(n)==h,n
    f=base+'backtest_catalog/z8-jy06-review_20261227/JY06-12'
    b=read(f+'.binding.json')
    assert digest(f+'.html')==b['html']
    for name,ext in [('report','md'),('state','json')]:assert digest(folder('06-review')+name+'.'+ext)==b[name]
    count=0
    for k,h in b['seals'].items():
        root=base+'research/'+k+'/'
        assert digest(root+'results.json')==h
        rec=read(root+'results.json');assert digest(root+'protocol.json')==rec['protocol_sha256']
        for n,h in rec['artifacts_sha256'].items():
            assert digest(root+n)==h
            if n.endswith('.npz'):
                with np.load(file(root+n)) as a:
                    r=np.diff(a['nav'])/a['nav'][:-1]
                    pnl=a['book'][:,1:4]if 'book'in a else a['raw']
                    np.testing.assert_allclose(r,pnl.sum(1)/75000,atol=1.e-9)
                    if 'trace'in a:
                        v=a['trace'];cap=a['capital']
                        floor=np.maximum(v[:,1],np.minimum(v[:,2],v[:,3]))
                        assert np.min(v[:,0]-floor)>-1.e-8 and np.min(cap[:,6]-cap[:,8])>-1.e-8
                        np.testing.assert_allclose(v[:,0],floor+cap[:,6]-cap[:,8],atol=1.e-8)
                        np.testing.assert_allclose(a['book'][:,4],v[:,0]*75000,atol=1.e-6)
                count+=1
    for q in rows('06-cash','paths'):
        fn=q['file']
        assert digest(folder('06-10')+fn)==q['parent']
        a=np.load(file(folder('06-10')+fn));c=np.load(file(folder('06-cash')+fn))
        np.testing.assert_allclose(a['book'][:,1:3],c['raw'][:,:2],atol=1.e-6)
        np.testing.assert_allclose(a['book'][:,0]-c['raw'].sum(1),a['book'][:,3]+a['book'][:,16],atol=1.e-6)
    parts=rows('06-audit','decomposition')
    for q in parts:
        assert abs(float(q['net'])-float(q['allocation'])-float(q['trade']))<1.e-8
        assert abs(float(q['cash'])-sum(float(q[t])for t in ['crypto','v7','third']))<1.e-5
    for c in ['main','stress']:
        for root in ['J01','JV04']:
            get=lambda k:np.load(file(folder('06-10')+f'{root}-{k}-{c}.npz'))['nav']
            x=get('J01')/get('JY06')
            for ph,l,h in [('all',0,1300),('pre',0,982),('post',982,1300)]:
                for group in ['all','mix5','mix21','mix42','align']:
                    val=sum(float(q['net'])for q in parts if q['base']==root and q['cost']==c and q['key']=='J01' and q['phase']==ph and q['group']==group)
                    assert abs(np.log(x[h]/x[l])-val)<1.e-8
    print('Verified six bundles,',count,'ledger paths, all capital floors, cash controls and cycle attribution.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)