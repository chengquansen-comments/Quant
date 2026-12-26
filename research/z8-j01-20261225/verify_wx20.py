"""Offline recheck of the WX20 report. Original Git bytes, Python and NumPy only."""
from pathlib import Path
import csv, hashlib, json
import numpy as np
def verify(file):
    read=lambda n:json.loads(file(n).read_bytes())
    rows=lambda n:list(csv.DictReader(file(n).open(encoding='utf-8-sig')))
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    folder=lambda tag:base+'research/z8-wx'+tag+'_20261226/'
    src,test,ph,br,order=[folder('20-'+t)for t in ('opportunity','forecast','phases','breaks','research')]
    dest=base+'backtest_catalog/z8-wx20-research_20261226/WX20'
    for path,h in read('manifest.json').items():
        if 'wx20' in path.lower():assert sha(path)==h,path
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html']
    assert sha(order+'report.md')==bind['report'] and sha(order+'state.json')==bind['state']
    assert sha('tools/soxs_template/z8_wx20_report.py')==bind['renderer']
    for d,h in bind['sources'].items():
        n=base+'research/'+d+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json')
        assert sha(n+'protocol.json')==rec['protocol_sha256']
        for k,t in rec['artifacts_sha256'].items():assert sha(n+k)==t
    proof=dict(np.load(file(src+'features.npz')))
    ds=proof['dates'];x=proof['px'];y=proof['y1']
    a=np.load(file(test+'predicted.npz'))['markets_exp']
    idx=np.flatnonzero(np.isfinite(a[0,:,0,0]))
    assert len(idx)==754 and (idx<982).sum()==457 and len(ds)==1301
    assert np.isnan(x[:982,8]).all() and np.isfinite(y[idx,8,0]).sum()==45
    assert not np.any((idx<982)&(idx+22>982))
    assert np.all(proof['asof']<=proof['cut'])
    for t in idx:
        # Independent re-derivation of first barrier and terminal condition.
        band=np.std(np.diff(x[t-63:t+1,:3],axis=0),axis=0,ddof=1)*np.sqrt(21)
        path=(x[t+2:t+23,:3]-x[t+1,:3])/band
        np.testing.assert_allclose(path[-1],y[t,:3,5],atol=1e-10)
        for j in range(3):
            hit=np.flatnonzero(abs(path[:,j])>=1)
            side=np.sign(path[hit[0],j])if len(hit)else 0
            assert y[t,j,0]==int(side==1 and path[-1,j]>0) and y[t,j,1]==int(side==-1)
    for r in rows(test+'folds.csv'):
        assert int(r['label_end'])<int(r['cut'])<=int(r['first'])
    # Independently refit main models. Per-day market weights are constant here.
    for t in range(504,len(y),126):
        h=np.flatnonzero((np.arange(len(y))+22<t)&np.isfinite(y[:,0,0]))
        b=idx[(idx>=t)&(idx<t+126)]
        X=proof['x'][h,:3].reshape(-1,20);T=proof['x'][b,:3].reshape(-1,20)
        Y=y[h,:3,:2].reshape(-1,2)
        for k,m in [(4,1),(20,7)]:
            u=X[:,:k].mean(0);s=X[:,:k].std(0)
            z=np.clip((X[:,:k]-u)/s,-4,4);q=np.clip((T[:,:k]-u)/s,-4,4)
            q=q-z.mean(0);z=z-z.mean(0)
            beta=np.linalg.solve(z.T@z+.2*len(z)*np.eye(k),z.T@(Y-Y.mean(0)))
            np.testing.assert_allclose(np.clip(Y.mean(0)+q@beta,0,1),a[m,b,:,:2].reshape(-1,2),atol=1e-10)
    for m,r in enumerate([r for r in rows(test+'scores.csv') if [r[k]for k in ['q','part','mode','target','phase','apart']]==['1','markets','exp','pool','all','0']]):
        score=((a[m,idx,:,:2]-y[idx,:3,:2])**2).mean((0,1))
        np.testing.assert_allclose(score,[float(r['brier']),float(r['lower'])])
    diff=y[idx,:3,0]-y[idx,:3,1]
    def pick(m):
        j=(a[m,idx,:,0]-a[m,idx,:,1]).argmax(1)
        return diff[np.arange(len(idx)),j]
    delta=pick(7)-pick(1)
    assert delta.sum()==-8 and delta[idx<982].sum()==46 and delta[idx>=982].sum()==-54
    day=rows(ph+'days.csv');st={int(q['i']):q['cycle']for q in day if q['asset']=='crypto'}
    active=[q for q in rows(br+'events.csv')if q['asset']=='crypto' and q['k']=='2.0']
    assert len(active)==15 and sum(int(q['non'])for q in active)==9
    assert sum(q['first']=='repair'for q in active)==9 and sum(q['first']=='spread'for q in active)==5
    assert sum(y[int(q['i']),0,1] for q in active)==7
    for q in active:
        t=int(q['i']);assert st[t]=='DUU'
        if t-1 in st:assert st[t-1][0]=='U'
        np.testing.assert_allclose(np.expm1(x[t+22,0]-x[t+1,0]),float(q['ret']))
    for c in ['main','stress']:
        amt=folder('18-functions')+c+'.npz'
        assert sha(amt)==read('manifest.json')[amt]
        a=dict(np.load(file(amt)))
        rec=[r for r in rows(order+'timing.csv') if r['asset']=='crypto' and r['cost']==c and r['k']=='2.0']
        i=np.array([int(q['i']) for q in rec])
        assert (a['gross'][i,0]<=1e-9).sum()==3
        assert ((a['net'][i+5,0]-a['net'][i,0])<-1e-4).sum()==10
        np.testing.assert_allclose([float(q['leg']) for q in rec],a['power'][i+22,0]-a['power'][i+1,0])
    print('WX20 verified: five sealed stages, 754 dates, 3 markets, historical refits, paths, 15 crypto notices, main and stress J01 ledgers.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)