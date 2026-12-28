"""JYP05–10. NumPy offline validation. Run from the original Git bytes."""
from pathlib import Path
import hashlib,json,csv
import numpy as np
def verify(file):
    base='data/local/soxs_template/'
    def read(n):return json.loads(file(n).read_bytes())
    def sha(n):return hashlib.sha256(file(n).read_bytes()).hexdigest()
    def folder(n):return base+'research/z8-jyp-lock-'+n+'_20261228/'
    def rows(n,f):return list(csv.DictReader(file(folder(n)+f+'.csv').open(encoding='utf-8-sig')))
    def get(n,f):return dict(np.load(file(folder(n)+f+'.npz')))
    for n,h in read('manifest.json').items():
        if 'jyp-lock' in n.lower() or 'jyp_lock' in n.lower() or 'verify_lock' in n:assert sha(n)==h,n
    f=base+'backtest_catalog/z8-jyp-lock-review_20261228/JYP05-08'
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
                if 'atClose' in a:
                    assert a['atClose'].shape==a['atOrder'].shape==(1300,29)
                    continue
                if 'decision'in a:
                    z=a['decision']
                    assert np.all(z[:,2]<=z[:,1]+1e-8)
                    np.testing.assert_allclose(z[:,13:16],z[:,10:13]*z[:,5,None],atol=1e-9)
                    if name.startswith(('z8-jyp-lock-main_','z8-jyp-lock-cases_')):assert np.all(z[:,5]>=z[:,3]-1e-9)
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
    assert count==236,count
    for name in ['check','follow-jyp09','follow-jyp10']:
        assert all(abs(float(r['gap']))<=.001 for r in rows(name,'equal'))
    for kind,filename,tag in [('episodes','events','stuck'),('withdraw','index','normal')]:
        t=rows(kind,filename);assert len(t)==(16 if kind=='episodes'else 52)
        for r in t:
            a=get('main',tag+'-'+r['cost']+'-'+r['key'])
            b=get(kind,r['file'][:-4])
            n=int(r['i'if kind=='episodes'else'start'])
            np.testing.assert_allclose(a['nav'][:n+1],b['nav'][:n+1],rtol=1.e-9)
            if kind=='episodes' and n==1143 and r['cost']=='stress':
                assert b['limits'][n,4]>=1 and a['limits'][n,4]<.91
    nr=0
    for r in rows('review','comparison'):
        k,c,t=r['key'],r['cost'],r['case']
        if k not in ['JYP05','JYP06','JYP07','JYP08']:continue
        a=get('main'if t in ('normal','stuck') else 'cases',f'{t}-{c}-{k}')
        v=a['nav'];y=a['cal'];i,j={'all':(0,1300),'pre':(0,982),'post':(982,1300)}[r['phase']]
        assert abs(v[j]/v[i]-float(r['multiple']))<1e-8
        if r['phase']=='all':
            assert abs(max(1-y/np.maximum.accumulate(y))-float(r['dd']))<1.e-8
            assert int(r['auth'])==sum(a['limits'][:,4]>=1.)
            if k in ['JYP05','JYP06']:assert int(r['auth'])==int(r['closeN'])==0
        nr+=1
    assert nr==144
    assert all(r['status']=='未通过' for r in rows('review','gates'))
    print('Verified',count,'ledgers, 3 source traces, 144 comparison rows, 52 segment and 16 individual withdrawals.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)