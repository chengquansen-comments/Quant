"""Standalone verification, NumPy and Python only."""
from pathlib import Path
import hashlib,csv,json,numpy as np
def verify(file):
    base='data/local/soxs_template/'
    folder=lambda s:base+'research/z8-wx'+s+'_20261227/'
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    rows=lambda k,n:list(csv.DictReader(file(folder(k)+n+'.csv').open(encoding='utf-8-sig')))
    for n,h in read('manifest.json').items():
        if 'wx33' in n.lower()or 'wx34' in n.lower():assert sha(n)==h,n
    dest=base+'backtest_catalog/z8-wx34-review_20261227/WX33-34'
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html']and sha(folder('34-review')+'report.md')==bind['report']
    for name,h in bind['seals'].items():
        n=base+'research/'+name+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json');assert sha(n+'protocol.json')==rec['protocol_sha256']
        for k,x in rec['artifacts_sha256'].items():assert sha(n+k)==x
    def tape(c,k,s='normal'):return dict(np.load(file(folder('34-budget')+c+'-'+s+'-'+k+'.npz')))
    for c in ['main','stress']:
        z=dict(np.load(file(folder('33-growth')+c+'.npz')))
        np.testing.assert_allclose(z['gross'],z['share']*z['free'][:,None]*z['lev'])
        assert (abs(z['active'][:,0])>1e-9).sum()==5
        for j,key in enumerate(['crypto','v7']):
            a=[r for r in rows('33-growth','daily')if r['market']==key and r['cost']==c]
            delta=np.array([sum(float(r[n])for n in ['wealth','drift','transfer','available','lever']) for r in a])
            np.testing.assert_allclose(delta[1:],np.diff(z['gross'][:,j]*z['nav'][:-1])/z['nav'][:-2],atol=1e-10)
    inv=read(folder('34-inventory')+'results.json')
    assert inv['protocol_sha256']==sha(folder('34-inventory')+'protocol.json')
    for k,x in inv['artifacts_sha256'].items():assert sha(folder('34-inventory')+k)==x
    count=0
    for r in rows('34-check','metrics'):
        if r['phase']!='all':continue
        count+=1;c,k,s=r['cost'],r['key'],r['case'];z=tape(c,k,s)
        j=tape(c,'J','normal'if s.startswith('v')else s)
        v=z['nav']/75000;G=z['book'][:,1:4]/75000
        np.testing.assert_allclose(v[1:]/v[:-1]-1,G.sum(1),atol=1e-10)
        credited=np.cumsum(v[:-1,None]*G,0)
        np.testing.assert_allclose(credited,z['credit'][1:],atol=1e-9)
        x=z['cal'];dd=1-x/np.maximum.accumulate(x)
        np.testing.assert_allclose([max(dd),(v[-1]/v[0])**(365.25/(len(x)-1))-1,z['nav'][-1]/j['nav'][-1]-1],[float(r[key])for key in ['dd','cagr','relative']],atol=1e-10)
        depth=np.maximum.reduceat(dd,np.flatnonzero(dd<1.e-13))
        for m in [5,10,15,20]:assert int(r['n'+str(m)])==int(sum(depth>m/100))
        tr=z['trace'];L=63 if k.endswith('63')else 5 if k.endswith('5')else 21
        t=np.maximum(0,np.arange(len(tr))-int(s=='delay'));i=t>=L
        u=t[i];credit=z['credit']
        gains=(credit[u,:2]-credit[u-L,:2]).clip(min=0)
        available=np.minimum(gains.sum(1),np.maximum(v[u]-v[u-L],0))/v[u]
        np.testing.assert_allclose(tr[i,:,0].sum(1),available,atol=1e-10)
        assert np.max(abs(np.diff(tr[:,:,1],axis=0)))<=.05000001 and tr[:,:,1].max()<=.20000001
        assert (tr[:,:,5]<=tr[:,:,3]+1e-9).all()
        if k!='J' and not k.startswith('T'):
            assert (tr[:,1,5]>=np.minimum(tr[:,1,3],tr[:,1,4])-1e-9).all()
            a=np.load(file(folder('34-inventory')+c+'-'+s+'-'+k+'.npz'))
            target,held,after=[a[x]for x in ('intent','prior','after')]
            assert (after>=np.minimum(target,held)-1e-6).all()
            np.testing.assert_allclose(after,np.minimum(target,np.maximum(held,target*(1-tr[:,0,1,None]))),atol=1e-6)
            np.testing.assert_allclose(after.sum(1)/75000,tr[:,0,5],atol=1e-10)
            np.testing.assert_allclose(target.sum(1)/75000,tr[:,0,3],atol=1e-10)
            np.testing.assert_allclose(held.sum(1)/75000,tr[:,0,4],atol=1e-10)
        if s=='normal'and k in ('T','N','G'):
            control=np.load(file(folder('34-attribution')+c+'-'+k+'.npz'))
            np.testing.assert_allclose(control['book'][:,4:6],j['book'][:,4:6],atol=1e-7)
            match=np.load(file(folder('34-check')+c+'-match-'+k+'.npz'))
            assert max(abs((match['book'][:,6:8]-z['book'][:,6:8]).mean(0)))/75000<.0002
    assert count==68
    print('Verified 68 paths, 7 seals, allocation, positive profit cap, inventory floor, matched exposures, cash controls and drawdowns.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)