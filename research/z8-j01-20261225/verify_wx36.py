"""Recompute WX36-37 structural, forecasting and counterfactual metrics offline."""
import numpy as np,csv,json,hashlib
from pathlib import Path
def verify(file):
    base='data/local/soxs_template/'
    def run(k):return base+'research/z8-wx'+k+'_20261227/'
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    def rows(k,n,**kw):
        return [r for r in csv.DictReader(file(run(k)+n+'.csv').open(encoding='utf-8-sig')) if all(r[t]==str(v)for t,v in kw.items())]
    for n,h in read('manifest.json').items():
        if 'wx36' in n.lower()or 'wx37' in n.lower():assert sha(n)==h,n
    dest=base+'backtest_catalog/z8-wx37-review_20261227/WX36-37'
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html'] and sha(run('37-review')+'standard.md')==bind['standard']
    for name,h in bind['seals'].items():
        root=base+'research/'+name+'/'
        assert sha(root+'results.json')==h
        r=read(root+'results.json')
        assert sha(root+'protocol.json')==r['protocol_sha256']
        for k,f in r['artifacts_sha256'].items():assert sha(root+k)==f
    def weights(g):
        _,i,n=np.unique(g,return_inverse=True,return_counts=True)
        return 1/n[i]/len(n)
    def rank(x):
        xx=x[:,None]-x[None,:];return ((xx>0)+.5*(xx==0)).mean(1)
    for c in ('main','stress'):
        for ph in ('all','pre','post'):
            data=rows('36-structure','panel',cost=c,phase=ph,band=21)
            assert len(data)==50
            w=weights([r['family']for r in data])
            x=np.stack([rank(np.array([float(q[t])for q in data]))for t in ['water','wood','fire','earth','metal','crypto','v7','third','turn']],1)
            x-=w@x
            res=x[:,:5]-x[:,5:]@np.linalg.lstsq(x[:,5:]*np.sqrt(w[:,None]),x[:,:5]*np.sqrt(w[:,None]),rcond=None)[0]
            for mode,y in [('rank',x[:,:5]),('partial',res)]:
                y=y/(w@(y*y))**.5;corr=y.T@(y*w[:,None])
                a=rows('36-structure','correlation',cost=c,phase=ph,band=21,span=0,mode=mode)
                np.testing.assert_allclose(corr[np.triu_indices(5,1)],[float(r['rho'])for r in a],atol=1e-9)
    T='37-transfer'
    preds=rows(T,'predictions');assert len(preds)==2450
    for r in rows(T,'folds'):
        t=int(r['t']);assert int(r['lastLabel'])<=t and not t<982<t+int(r['width'])
    for q in rows(T,'blocks',width=126,align='head',family='leave',cost='dual',band=21):
        a=[r for r in preds if r['role']==q['role']and r['start']==q['start']]
        assert len(a)==50
        w=weights([r['team']for r in a])
        for m in ['control','full','omit_water','omit_wood','omit_fire','omit_earth','omit_metal']:
            np.testing.assert_allclose(sum(u*(float(r[m])-float(r['actual']))**2 for r,u in zip(a,w)),float(q[m]))
    count=0
    for c in ['main','stress']:
        J=np.load(file(run('37-repair')+c+'-normal-J.npz'));D=np.load(file(run('37-repair')+c+'-normal-D.npz'))
        for q in rows('37-ablation','metrics',phase='all',cost=c):
            k=q['key'];s=q['scenario']
            z=np.load(file(run('37-repair')+c+'-'+s+'-'+k+'.npz')if k!='dose'else file(run('37-ablation')+c+'-dose.npz'))
            nav=z['nav'];cal=z['cal']
            np.testing.assert_allclose(np.diff(nav)/nav[:-1],z['book'][:,0]/75000,atol=1e-9)
            assert abs(float(q['dd'])-max(1-cal/np.maximum.accumulate(cal)))<1e-9
            if s=='normal':np.testing.assert_allclose(nav[-1]/D['nav'][-1]-1,float(q['vsD']),atol=1e-10)
            count+=1
        for r in rows('37-ablation','omit',cost=c):
            nav=np.load(file(run('37-ablation')+c+'-'+r['what']+'.npz'))['nav']
            np.testing.assert_allclose(nav[-1]/D['nav'][-1]-1,float(r['vsD']),atol=1e-10);count+=1
        z=np.load(file(run('37-coverage')+'paths.npz'))
        for r in rows('37-coverage','summary',phase='all',cost=c):
            i=int(r['index']);nav=z['nav'][i];lim=z['limits'][i]
            assert np.all(lim>=D['limits']-1.e-10) and lim.max()<=1
            np.testing.assert_allclose(np.diff(nav)/nav[:-1],z['book'][i,:,0]/75000,atol=1e-9)
            np.testing.assert_allclose(nav[-1]/D['nav'][-1]-1,float(r['vsD']),atol=1e-10);count+=1
    print('Verified 6 sealed stages, 120 correlations, 2450 predictions and',count,'archived paths.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)