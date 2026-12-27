"""JY28–33. NumPy offline validation. Run from the original Git bytes."""
from pathlib import Path
import hashlib,json,csv
import numpy as np
def verify(file):
    base='data/local/soxs_template/'
    def read(n):return json.loads(file(n).read_bytes())
    def sha(n):return hashlib.sha256(file(n).read_bytes()).hexdigest()
    def folder(n):return base+'research/z8-jy28-'+n+'_20261227/'
    def rows(n,f):return list(csv.DictReader(file(folder(n)+f+'.csv').open(encoding='utf-8-sig')))
    def get(n,f):return dict(np.load(file(folder(n)+f+'.npz')))
    for n,h in read('manifest.json').items():
        if 'jy28' in n.lower() or n.startswith('tools/soxs_template/z8_jy_') and '_recombine' in n:assert sha(n)==h,n
    f=base+'backtest_catalog/z8-jy28-review_20261227/JY28-33'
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
            with np.load(file(r+n))as a:
                nav=a['nav'];ret=np.diff(nav)/nav[:-1]
                assert len(nav) in (95,1301) and abs(nav[0]-75000)<1e-6 and np.all(nav>0),n
                legs=a['raw'] if 'raw'in a else a['book'][:,1:4]
                np.testing.assert_allclose(ret,legs.sum(1)/75000,atol=1.e-9,err_msg=n)
                if 'core'in a:
                    np.testing.assert_allclose(abs(a['core']).sum(1)*75000,a['book'][:,6:8].sum(1),atol=1.e-5)
                    assert np.all(a['book'][:,4]/75000+1.e-8>=a['prior']),n
                if 'limits'in a:
                    z=a['limits']
                    assert np.all((z[:,2]>=0)&(z[:,2]<=z[:,1])),n
                count+=1
    assert sha(folder('review')+'candidates.json')==b['config']
    err=[float(r['ref_error'])for r in rows('bundle-r3','index') if r['ref_error']]
    assert len(err)==28 and max(err)<1.e-8
    for tag,f,z in [('equal','matched','err'),('entry-controls','equal','gap')]:
        assert max(abs(float(r[z])) for r in rows(tag,f)if r['phase']=='all')<=.001
    nr=0
    for r in rows('review','comparison'):
        if r['case']!='normal' or r['phase']!='all':continue
        k,c=r['key'],r['cost']
        if k.startswith('JY33'):x=get('entry',f'{c}-normal-{k}')
        elif '-'in k:
            k,arm=k.split('-')
            x=get('challenge',f'{arm}-{c}-{k}')
        else:x=get('bundle-r3',f'{c}-{k}')
        v=x['cal'];basev=get('bundle-r3',f'{c}-J01')['nav']
        assert abs(float(r['multiple'])-x['nav'][-1]/75000)<1.e-8
        assert abs(float(r['dd'])-max(1-v/np.maximum.accumulate(v)))<1.e-8
        assert abs(float(r['relative'])-x['nav'][-1]/basev[-1]+1)<1.e-8
        nr+=1
    assert nr==80
    l=[r for r in rows('review','risk')if r['key']=='JY33L']
    assert len(l)==12 and not any(int(r['hit']) for r in l)
    for r in rows('review','native'):
        k,c=r['key'],r['cost']
        x=get('verified',f'{c}-{k}-native') if k.startswith('JY33') else get('native',f'{c}-{k}')
        assert abs(x['nav'][-1]/get('native',f'{c}-J01')['nav'][-1]-1-float(r['relative']))<1.e-9
    print('Verified',count,'ledger files, 28 parent paths, 80 cost and strategy pairs, native returns and matched controls.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)