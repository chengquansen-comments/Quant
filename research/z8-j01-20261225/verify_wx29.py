"""Standalone audit, Python + numpy only."""
from pathlib import Path
import hashlib,csv,json,numpy as np
def verify(file):
    base='data/local/soxs_template/'
    folder=lambda s:base+'research/z8-wx29-'+s+'_20261227/'
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    def rows(k,n):return list(csv.DictReader(file(folder(k)+n+'.csv').open(encoding='utf-8-sig')))
    for n,h in read('manifest.json').items():
        if 'wx29' in n.lower():assert sha(n)==h,n
    dest=base+'backtest_catalog/z8-wx29-review-r2_20261227/WX29-32'
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html']and sha(folder('review-r2')+'report.md')==bind['report']
    for name,h in bind['seals'].items():
        n=base+'research/'+name+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json')
        assert sha(n+'protocol.json')==rec['protocol_sha256']
        for k,x in rec['artifacts_sha256'].items():assert sha(n+k)==x
    z=dict(np.load(file(folder('replay')+'signals.npz')))
    y=dict(np.load(file(folder('bottom')+'signals.npz')))
    np.testing.assert_array_equal(z['E'][:,:,1],z['gate']&(z['vol'][:,:,1]<0))
    np.testing.assert_array_equal(z['M'][:,:,1],(z['E'][:,:,1]>0)&((z['vol'][:,:,0]<0)|(z['vol'][:,:,2]<0)))
    np.testing.assert_allclose(y['U'][:,:,0],np.minimum(z['M'][:,:,0],y['B'][:,:,0]))
    assert np.all(z['R'][:,:,0]<=z['M'][:,:,0]+1e-9)
    for i in [0,1]:
        for t in np.flatnonzero(y['B'][:,i,1]):
            assert any(z['bottom'][u,i]and z['price'][t,i]<z['price'][u-4:u+1,i].min() for u in range(t-5,t))
    z.update(y)
    def path(c,k,s):
        r='bottom'if k in y else 'replay'
        return dict(np.load(file(folder(r)+c+'-'+s+'-'+k+'.npz')))
    count=0
    for row in rows('combined','metrics'):
        if row['phase']!='all':continue
        c,k,s=[row[n]for n in ['cost','key','case']]
        a=path(c,k,s);b=path(c,'J',s if not s.startswith('v')else 'normal')
        np.testing.assert_allclose(a['nav'][1:]/a['nav'][:-1]-1,a['book'][:,1:4].sum(1)/75000,atol=1.e-10)
        v=a['cal'];dd=1-v/np.maximum.accumulate(v)
        np.testing.assert_allclose([max(dd),(v[-1]/v[0])**(365.25/(len(v)-1))-1,a['nav'][-1]/b['nav'][-1]-1],[float(row[key])for key in ['dd','cagr','relative']],atol=1e-10)
        peaks=np.maximum.reduceat(dd,np.flatnonzero(dd<1e-13))
        for m in [5,10,15,20]:assert int(row['n'+str(m)])==int((peaks>m/100).sum())
        if s=='normal':
            np.testing.assert_allclose(a['limit'],z[k][:,0,0])
            np.testing.assert_allclose(a['v7'],z[k][:,1,0])
        count+=1
    print('Verified sealed evidence, signals, combinations and',count,'two-cost replays.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)