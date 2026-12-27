"""WX45-46: offline checks. Python + NumPy, original Git bytes."""
from pathlib import Path
import json,hashlib,csv,itertools,numpy as np
def verify(file):
    base='data/local/soxs_template/'
    folder=lambda k:base+'research/z8-wx'+k+'_20261227/'
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    def rows(d,k):return list(csv.DictReader(file(folder(d)+k+'.csv').open(encoding='utf-8-sig')))
    for n,h in read('manifest.json').items():
        if any(x in n.lower() for x in ['wx45','wx46']):assert sha(n)==h,n
    dest=base+'backtest_catalog/z8-wx46-release_20261227/WX45-46'
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html']
    for name,h in bind['seals'].items():
        n=base+'research/'+name+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json');assert sha(n+'protocol.json')==rec['protocol_sha256']
        for k,x in rec['artifacts_sha256'].items():assert sha(n+k)==x
    def get(d,n):return dict(np.load(file(folder(d)+n)))
    for k,s in [('state','json'),('report','md')]:assert sha(folder('46-release')+k+'.'+s)==bind[k]
    A,B,C,L,D,H,G,E='45-capacity','46-action','46-match','46-era','46-audit','46-boost','46-gross','46-release'
    spans={'all':(0,1300),'pre':(0,982),'post':(982,1300)}
    paths={}
    for name in bind['seals']:
        fn=base+'research/'+name+'/'
        for key in read(fn+'results.json')['artifacts_sha256']:
            if not key.endswith('.npz'):continue
            a=dict(np.load(file(fn+key)))
            r=np.diff(a['nav'])/a['nav'][:-1]
            np.testing.assert_allclose(r,a['book'][:,1:4].sum(1)/75000,atol=1e-10)
            np.testing.assert_allclose(r,a['book'][:,0]/75000,atol=1e-10)
            tr=a['trace45']
            np.testing.assert_allclose(tr[:,:2]*(1-tr[:,6:8]),tr[:,8:10],atol=1.e-10)
            np.testing.assert_allclose(a['book'][:,7]/75000,tr[:,15]*(1-tr[:,7]),atol=1.e-9)
            paths[fn+key]=1
    tab=rows(E,'comparison')
    refs={}
    for c in ['main','stress']:
        a=get(A,c+'.npz')
        np.testing.assert_allclose(a['nav'],get(B,c+'-normal-J.npz')['nav'])
        np.testing.assert_allclose(a['nav'],get(D,c+'-walk.npz')['nav'])
        for s in ['normal','delay','half','stuck']:refs[c,s]=get(B,c+'-'+s+'-J.npz')['nav']
    for row in tab:
        c,s,k=row['cost'],row['case'],row['key'];l,h=spans[row['phase']]
        if k in ['boost','buffer']:x=get(H,f'{c}-{s}-{k}.npz')
        elif s in ['flat','era']:
            f=C if s=='flat'else G if (c=='main' and k in ['earth','pool'])else L
            x=get(f,f'{c}-{k}.npz')
        else:x=get(B,f'{c}-{s}-{k}.npz')
        ref=refs[c,s if (c,s)in refs else 'normal'];nav=x['nav']
        assert abs((nav[h]/nav[l])/(ref[h]/ref[l])-1-float(row['relative']))<1.e-8
        assert abs(np.min(np.diff(nav[l:h+1])/nav[l:h])-float(row['worst']))<1.e-9
        np.testing.assert_allclose(x['book'][l:h,6:9].mean(0)/75000,[float(row[t])for t in ['cr','v','gross']],atol=1.e-10)
    for q in rows(E,'paired'):
        a,b,t=[float(q[k])for k in ['errC','errV','errSum']]
        assert max(abs(a),abs(b),abs(a+b),abs(t))<=.001 and float(q['vsFixed'])<0
    assert len(rows(E,'paired'))==54
    for q in rows(D,'ceiling'):
        x=refs[q['cost'],'normal'];l,h=spans[q['phase']];r=np.diff(x[l:h+1])/x[l:h]
        assert abs(np.log1p(np.maximum(r,-float(q['strike']))-float(q['premium'])).sum()-np.log1p(r).sum())<1e-8
    print('Verified all eight bundles,',len(paths),'ledger files,',len(tab),'score rows, 54 matching checks and breakeven calculations.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)