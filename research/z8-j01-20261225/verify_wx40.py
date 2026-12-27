"""WX40-41: offline checks. Python + NumPy, original Git bytes."""
from pathlib import Path
import json,hashlib,csv,itertools,numpy as np
def verify(file):
    base='data/local/soxs_template/'
    folder=lambda k:base+'research/z8-wx'+k+'_20261227/'
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    def rows(d,k):return list(csv.DictReader(file(folder(d)+k+'.csv').open(encoding='utf-8-sig')))
    for n,h in read('manifest.json').items():
        if 'wx40'in n.lower() or 'wx41'in n.lower():assert sha(n)==h,n
    dest=base+'backtest_catalog/z8-wx41-release_20261227/WX40-41'
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html'] and sha(folder('41-release')+'standard.md')==bind['standard']
    for name,h in bind['seals'].items():
        n=base+'research/'+name+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json');assert sha(n+'protocol.json')==rec['protocol_sha256']
        for k,x in rec['artifacts_sha256'].items():assert sha(n+k)==x
    def get(d,n):return dict(np.load(file(folder(d)+n)))
    for k,s in [('state','json'),('report','md')]:assert sha(folder('41-release')+k+'.'+s)==bind[k]
    a='40-mandates';b='40-value-r2';y='41-cards';z='41-assets'
    raw=rows(a,'orders');summ=rows(a,'summary')
    for r in raw:
        assert float(r['after'])>=float(r['before'])-1.e-5
        assert abs(float(r['net'])-sum(float(r[k])for k in ['price','extra','funding']))<1.e-6
    def match(r,t,keys):return all(r[k]==t[k]for k in keys.split())
    for r in summ:
        s=[v for v in raw if match(r,v,'base cost step')and(r['phase']=='all'or v['phase']==r['phase'])]
        for k in ['request','net','price','extra','before','after','funding']:
            assert abs(sum(float(v[k])for v in s)-float(r[k]))<1.e-5
    def basepath(c,k,case='normal'):return get('38-factorial',f'{c}-{case}-{k}.npz')['nav']
    def check(r,nav,ref,i,j):
        assert abs((nav[j]/nav[i])/(ref[j]/ref[i])-1-float(r['relative']))<1.e-8
    spans={'all':(0,1300),'pre':(0,982),'post':(982,1300)}
    for key,name in [(y,'replay'),(z,'omission')]:
        for r in rows(key,name):
            c=r['cost'];k=0 if r['base']=='J'else 4
            n=r.get('test',r.get('omit'));v=get(key,f'{c}-{k}-{n}.npz')
            l,h=spans[r['phase']]
            check(r,v['nav'],basepath(c,k),max(l,504 if n=='cycle3'else 0),h)
    sig=rows(b,'signals')
    for r in rows(b,'summary'):
        if r['mode']=='never':continue
        root,c,case,mode=[r[k]for k in ['base','cost','case','mode']]
        nav=get(b,f'{root}-{c}-{case}-{mode}.npz')['nav']
        ref=basepath(c,0 if root=='J'else 4,case)
        np.testing.assert_allclose(nav[:505],ref[:505],atol=1.e-8)
        i,j=int(r['l']),int(r['h']);check(r,nav,ref,i,j)
        if mode!='always':assert sum(float(x[mode])>0 for x in sig if x['base']==root and i<=int(x['i'])<j)==int(r['enabled'])
    print('Verified research hashes, original order attribution, 32 chronological paths and 32 withdrawal paths.',len(raw))
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)