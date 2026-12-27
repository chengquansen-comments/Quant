"""WX42-44: offline checks. Python + NumPy, original Git bytes."""
from pathlib import Path
import json,hashlib,csv,itertools,numpy as np
def verify(file):
    base='data/local/soxs_template/'
    folder=lambda k:base+'research/z8-wx'+k+'_20261227/'
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    def rows(d,k):return list(csv.DictReader(file(folder(d)+k+'.csv').open(encoding='utf-8-sig')))
    for n,h in read('manifest.json').items():
        if any(x in n.lower() for x in ['wx42','wx43','wx44']):assert sha(n)==h,n
    dest=base+'backtest_catalog/z8-wx44-review_20261227/WX42-44'
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html']
    for name,h in bind['seals'].items():
        n=base+'research/'+name+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json');assert sha(n+'protocol.json')==rec['protocol_sha256']
        for k,x in rec['artifacts_sha256'].items():assert sha(n+k)==x
    def get(d,n):return dict(np.load(file(folder(d)+n)))
    for k,s in [('state','json'),('report','md')]:assert sha(folder('44-review')+k+'.'+s)==bind[k]
    P,Q,S,F,C,K='42-forecast','43-transfer','44-action','44-validation','44-veto','44-bounded'
    z=get(P,'paths.npz');ds=z['ds'].tolist()
    assert len(ds)==1301
    for r in rows(P,'training'):
        assert r['last']<r['mature']<r['cut'] and ds.index(r['last'])+int(r['h'])==ds.index(r['mature'])
    v=get(K,'bounded.npz')
    for a in v.values():
        x=a[504:];assert (x[:,:2]>=0).all() and (x[:,2]>=-x[:,0]-1e-10).all() and (x[:,2]<=x[:,1]+1e-10).all()
    spans={'history':(0,1300),'all':(504,1300),'pre':(504,982),'post':(982,1300)}
    seen=0;ref={}
    for folder0 in [S,C,K]:
        tab=rows(folder0,'metrics')
        for row in tab:
            if row['phase']!='all':continue
            c,s,k=[row[t]for t in ['cost','case','key']]
            book=get(folder0,f'{c}-{s}-{k}.npz')
            if (c,s)not in ref:ref[c,s]=get(S,f'{c}-{s}-J.npz')['nav']
            n=book['nav'];b=ref[c,s]
            np.testing.assert_allclose(n[:505],b[:505],rtol=1.e-9)
            np.testing.assert_allclose(np.diff(n)/n[:-1],book['book'][:,1:4].sum(1)/75000,atol=1e-10)
            if not k.startswith('flat'):assert abs(np.diff(book['cut'])).max()<=.02500001
            for r in tab:
                if (r['cost'],r['case'],r['key'])!=(c,s,k):continue
                i,j=spans[r['phase']]
                assert abs(float(r['relative'])-(n[j]/n[i])/(b[j]/b[i])+1)<1.e-8
            seen+=1
    for c in ['main','stress']:
        n=np.log(ref[c,'normal'])
        for h in [5,21,63]:
            r=np.lib.stride_tricks.sliding_window_view(n,h+1);r=r-r[:,0,None]
            np.testing.assert_allclose(z[c+str(h)],np.c_[-r.min(1),r.max(1),r[:,-1]],atol=1e-10)
    for r in rows(F,'attribution'):
        f=lambda k:float(r[k])
        assert abs(f('net')-f('up')-f('down'))<1e-9 and abs(f('net')-f('crypto')-f('v7')-f('third'))<1e-9
    assert len(rows(Q,'tests'))==42 and len(rows(K,'audit'))==38
    print('Verified all seven bundles, training clocks, targets, accounting, attribution and ledger paths:',seen)
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)