"""Offline JY01-05 audit. Run with NumPy in the original Git checkout."""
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
        if 'jy'in n.lower():assert digest(n)==h,n
    f=base+'backtest_catalog/z8-jy-review_20261227/JY01-05'
    b=read(f+'.binding.json')
    assert digest(f+'.html')==b['html']
    for name,ext in [('report','md'),('state','json')]:assert digest(folder('-review')+name+'.'+ext)==b[name]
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
                        v=a['trace']
                        np.testing.assert_allclose((v[:,6]+v[:,7])*75000,np.r_[0,v[:-1,13].cumsum()],atol=1.e-5)
                        assert (v[:,0]>=v[:,1]-1e-8).all()
                count+=1
    spans=dict(all=(0,1300),pre=(0,982),post=(982,1300))
    def load(n,c,k):return dict(np.load(file(folder(n)+c+'-'+k+'.npz')))
    for c in ['main','stress']:
        keys=[r['key']for r in rows('01-05-r1','index')if r['cost']==c]
        book={k:load('01-05-r1',c,k)for k in keys}
        for k,x in book.items():
            a=load('-cash',c,k)
            np.testing.assert_allclose(a['raw'][:,:2],x['book'][:,1:3],atol=1.e-6)
            np.testing.assert_allclose(a['raw'][:,2],-x['book'][:,16],atol=1.e-6)
        for r in rows('-review','summary'):
            if r['cost']!=c:continue
            l,h=spans[r['phase']]
            def g(k):
                z=book[k]['nav'];return z[h]/z[l]
            a=r['key'];core=r['core'];third=r['third']
            assert abs(g(a)*g('J01')/g(core)/g(third)-1-float(r['interaction']))<1.e-9
            net=lambda k:book[k]['book'][l:h,0].sum()
            assert abs(net(a)+net('J01')-net(core)-net(third)-float(r['cashInteraction']))<1.e-5
        for r in rows('-attribution','split'):
            assert abs(sum(float(r[k])for k in ['crypto','available','multiplier','resize','third'])-float(r['total']))<1e-6
    print('Verified',len(b['seals']),'bundles and',count,'ledgers, all cash controls and interactions.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)