"""JY34–37. NumPy offline validation. Run from the original Git bytes."""
from pathlib import Path
import hashlib,json,csv
import numpy as np
def verify(file):
    base='data/local/soxs_template/'
    def read(n):return json.loads(file(n).read_bytes())
    def sha(n):return hashlib.sha256(file(n).read_bytes()).hexdigest()
    def folder(n):return base+'research/z8-jy34-'+n+'_20261227/'
    def rows(n,f):return list(csv.DictReader(file(folder(n)+f+'.csv').open(encoding='utf-8-sig')))
    def get(n,f):return dict(np.load(file(folder(n)+f+'.npz')))
    for n,h in read('manifest.json').items():
        if 'jy34' in n.lower() or n.startswith('tools/soxs_template/z8_jy_') and '_cyclefund' in n:assert sha(n)==h,n
    f=base+'backtest_catalog/z8-jy34-review_20261227/JY34-37'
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
    assert count==318,count
    for r in rows('equal','index'):
        assert int(r['ok']) and abs(float(r['gap']))<=.001
    for r in rows('omit','index'):
        c,k=r['cost'],r['key']
        x=get('omit',r['file'][:-4]);p=get('cycle',f'{c}-{k}');b=get('cycle',f'{c}-JY33L')
        n=int(r['start'])+1
        np.testing.assert_allclose(x['nav'][:n],p['nav'][:n],rtol=1e-10)
        assert abs(x['nav'][-1]/b['nav'][-1]-1-float(r['vs33']))<1e-9
    assert len(rows('omit','index'))==130
    checked=0
    for r in rows('review','comparison'):
        k,c,t,p=r['key'],r['cost'],r['case'],r['phase']
        if k in ['J01','JY31D']:continue
        x=get('cycle',f'{c}-{k}') if t=='normal' else get('stress',f'{t}-{c}-{k}')
        v=x['nav'];y=x['cal']
        i,j={'pre':(0,982),'post':(982,1300),'all':(0,1300)}[p]
        assert abs(v[j]/v[i]-float(r['multiple']))<1e-8
        if p=='all':
            assert abs(float(r['dd'])-max(1-y/np.maximum.accumulate(y)))<1e-9
            assert int(r['auth'])==sum(x['limits'][:,4]>=1.)
            if k!='JY33L':assert int(r['auth'])==int(r['closeN'])==0
        checked+=1
    assert checked==216
    assert len(rows('review','gates'))==15 and all(x['status']=='未通过'for x in rows('review','gates'))
    print('Verified',count,'ledger files, 130 withdrawals, 216 comparisons, reserve, exposure and decision constraints.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)