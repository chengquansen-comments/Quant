"""JY17–22. NumPy offline validation. Run from the original Git bytes."""
from pathlib import Path
import hashlib,json,csv
import numpy as np
def verify(file):
    base='data/local/soxs_template/'
    def read(n):return json.loads(file(n).read_bytes())
    def sha(n):return hashlib.sha256(file(n).read_bytes()).hexdigest()
    def folder(n):return base+'research/z8-jy17-'+n+'_20261227/'
    def rows(n,f):return list(csv.DictReader(file(folder(n)+f+'.csv').open(encoding='utf-8-sig')))
    def get(n,f):return dict(np.load(file(folder(n)+f+'.npz')))
    for n,h in read('manifest.json').items():
        if 'jy17' in n.lower() or n.startswith('tools/soxs_template/z8_jy_') and any(t in n for t in ['_bridge','_pool','_stability','_filltiming','_withdraw','_transfer_check','_validation_report']):assert sha(n)==h,n
    f=base+'backtest_catalog/z8-jy17-review_20261227/JY17-22'
    b=read(f+'.binding.json')
    assert sha(f+'.html')==b['html']
    for n,ext in [('report','md'),('state','json')]:assert sha(folder('review')+n+'.'+ext)==b[n]
    count=0
    for name,h in b['seals'].items():
        r=base+'research/'+name+'/'
        assert sha(r+'results.json')==h
        rec=read(r+'results.json')
        assert sha(r+'protocol.json')==rec['protocol_sha256']
        for n,v in rec['artifacts_sha256'].items():
            assert sha(r+n)==v,n
            if not n.endswith('.npz'):continue
            with np.load(file(r+n))as x:
                nav=x['nav'];cal=x['cal'];ret=np.diff(nav)/nav[:-1]
                legs=x['raw'] if 'raw'in x else x['book'][:,1:4]
                assert len(ret)in [94,1300]
                np.testing.assert_allclose(ret,legs.sum(1)/75000,atol=1.e-10)
                np.testing.assert_allclose(nav[[0,-1]],cal[[0,-1]],rtol=1.e-10)
                trace=x['t']if 't'in x else x['trace']
                assert min(trace[:,0]-trace[:,1])>=-1.e-9
                if 'orders'in x and 'raw'in x:
                    q=x['orders']
                    np.testing.assert_allclose(q[:,:,:,0],q[:,:,:,2]+q[:,:,:,4],atol=1.e-6)
                    assert np.max(q[:,:,:,1]-q[:,:,:,2])<1.e-6
                count+=1
    P='bridge-r3';A='audit'
    tape=rows(P,'tape');assert len(tape)==94 and all(v[k]=='1' for v in tape for k in ['same','sameFunding','opening','close'])
    for row in rows(A,'bridge'):
        c=row['cost'];k=row['key'];v=lambda a:float(row[a])
        assert abs((1+v('early'))*(1+v('continued'))-1-v('full'))<1e-9
        assert abs(np.log1p(v('continued'))+v('resetLog')+v('semiLog')+v('thirdLog')-np.log1p(v('native')))<1e-9
        for s in ['native','proxy']:
            a=get(P,f'{s}-{k}-{c}');ref=get(P,f'{s}-J01-{c}')
            assert abs(a['nav'][-1]/ref['nav'][-1]-1-v(s))<1.e-9
    for row in rows('withdraw','controls'):
        c=row['cost'];k=row['key'];s=row['case'];m=row['omit']
        a=get(P,f'{s}-{k}-{c}');ref=get('withdraw',f'{s}-{k}-{c}-{m}')
        assert abs(a['nav'][-1]/ref['nav'][-1]-1-float(row['relative']))<1.e-9
    for r in rows('history-r1','paths'):
        if r['case'] in ['trulyNoBNO','trulyNoLLY','exOilLag']:
            assert not (get('history-r1',r['file'][:-4])['asset']==('LLY' if r['case']=='trulyNoLLY'else'BNO')).any()
    for r in rows(A,'short'):
        assert abs(sum(float(r[k]) for k in ['crypto','semi','third'])-float(r['cash']))<1e-6
    print('Verified',count,'paths, 94 tape intervals, all bridges, sleeve attribution and withdrawal paths.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)