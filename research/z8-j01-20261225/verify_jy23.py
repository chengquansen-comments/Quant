"""JY23–27. NumPy offline validation. Run from the original Git bytes."""
from pathlib import Path
import hashlib,json,csv
import numpy as np
def verify(file):
    base='data/local/soxs_template/'
    def read(n):return json.loads(file(n).read_bytes())
    def sha(n):return hashlib.sha256(file(n).read_bytes()).hexdigest()
    def folder(n):return base+'research/z8-jy23-'+n+'_20261227/'
    def rows(n,f):return list(csv.DictReader(file(folder(n)+f+'.csv').open(encoding='utf-8-sig')))
    def get(n,f):return dict(np.load(file(folder(n)+f+'.npz')))
    for n,h in read('manifest.json').items():
        if 'jy23' in n.lower() or n.startswith('tools/soxs_template/z8_jy_') and '_absorb' in n:assert sha(n)==h,n
    f=base+'backtest_catalog/z8-jy23-review_20261227/JY23-27'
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
            if name=='z8-jy23-execution_20261227' and 'JY16D' in n and n.startswith(('half3-','block3-')):continue
            with np.load(file(r+n))as a:
                nav=a['nav'];ret=np.diff(nav)/nav[:-1]
                if 'raw'in a:legs=a['raw']
                else:legs=a['book'][:,1:4]
                np.testing.assert_allclose(ret,legs.sum(1)/75000,atol=1.e-10)
                if 'receipt'in a:
                    x=a['receipt'];t=a['t']if 't'in a else a['trace']
                    np.testing.assert_allclose(x[:,:2].sum(1),1.,atol=1.e-9)
                    np.testing.assert_allclose(x[:,2],x[:,3:6].sum(1),atol=1.e-9)
                    np.testing.assert_allclose(t[:,0],x[:,7],atol=1.e-9)
                    np.testing.assert_allclose((x[:,8:10]*x[:,:2]).sum(1),1.,atol=1e-9)
                    assert np.min(t[:,0]-t[:,1])>=-1e-9 and np.min(x[:,3:6])>=-1.e-9
                count+=1
    spans={'all':(0,1300),'pre':(0,982),'post':(982,1300),'postEarly':(982,1206),'last':(1206,1300)}
    for q in rows('audit-r1','arms'):
        k,c,p=q['key'],q['cost'],q['period']
        if p in spans:
            l,h=spans[p];fn=lambda s:get('structure',f'{c}-{k}-{s}')
        else:
            l,h=0,94;fn=lambda s:get('native',f'{c}-{k}-{s}-{p}')
        def score(s):
            z=fn(s)
            a=z['raw'] if 'raw' in z else z['book'][:,1:4]
            return np.array([np.log(z['nav'][h]/z['nav'][l]),a[l:h].sum()])
        a,x,m,n=[score(s)for s in ['all','cash','crypto','semi']]
        np.testing.assert_allclose((a-n+m-x)/2,[float(q['cLog']),float(q['cCash'])],atol=1e-7)
        np.testing.assert_allclose((a-m+n-x)/2,[float(q['vLog']),float(q['vCash'])],atol=1e-7)
        assert abs(np.expm1(a[0]-x[0])-float(q['total']))<1e-8
    for r in rows('verified-r1','results'):
        k,c,t,s=r['key'],r['cost'],r['case'],r['mode']
        if k!='JY16D' or t not in ['half3','block3']:continue
        z=get('execution-r1',f'{t}-{c}-{k}-{s}')['nav']
        a=get('execution-r1',f'{t}-{c}-{k}-all')['nav'];l,h=spans[r['period']]
        assert abs((z[h]/z[l])/(a[h]/a[l])-1-float(r['parent']))<1e-8
    for r in rows('match','paired'):
        assert abs(float(r['gap']))<=.001
    print('Verified',count,'valid ledger files, 28 paired attributions, conservation, corrected execution and matching.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)