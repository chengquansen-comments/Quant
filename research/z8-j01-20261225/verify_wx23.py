"""Offline recheck of the WX22-23 report. Original Git bytes, Python and NumPy only."""
from pathlib import Path
import csv, hashlib, json
import numpy as np
def verify(file):
    read=lambda n:json.loads(file(n).read_bytes())
    rows=lambda n:list(csv.DictReader(file(n).open(encoding='utf-8-sig')))
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    folder=lambda tag:base+'research/z8-wx'+tag+'_20261226/'
    book,ep,feat,walk,pk,fx,order=map(folder,['22-daily','22-events','23-energy-r2','23-walk','23-peaks','23-fixed','23-review'])
    dest=base+'backtest_catalog/z8-wx23-review_20261226/WX22-23'
    for path,h in read('manifest.json').items():
        if 'wx23' in path.lower() or 'wx22' in path.lower():assert sha(path)==h,path
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html']
    assert sha(order+'report.md')==bind['report'] and sha(order+'state.json')==bind['state']
    assert sha('tools/soxs_template/z8_wx23_report.py')==bind['renderer']
    for d,h in bind['sources'].items():
        n=base+'research/'+d+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json')
        assert sha(n+'protocol.json')==rec['protocol_sha256']
        for k,t in rec['artifacts_sha256'].items():assert sha(n+k)==t
    def find(val,**kw):
        return [r for r in val if all(r[k]==str(v)for k,v in kw.items())]
    def fit(train,test,X,Y,cols):
        a=X[train][:,cols];b=X[test][:,cols]
        mu=a.mean(0);sd=np.maximum(1e-9,a.std(0))
        u=np.clip((a-mu)/sd,-4,4);v=np.clip((b-mu)/sd,-4,4);v-=u.mean(0);u-=u.mean(0)
        y=Y[train];m=y.mean()
        beta=np.linalg.solve(u.T@u+.20*len(u)*np.eye(len(cols)),u.T@(y-m))
        return np.maximum(m+v@beta,0)
    for c in ['main','stress']:
        b=dict(np.load(file(book+c+'.npz')))
        ds=b['dates'];assert len(ds)==1301 and ds[982]=='2025-09-05'
        w=b['actual'];assert np.all(w[:,0]<=1e-12) and np.all(w[:,1:]>=-1e-12)
        np.testing.assert_allclose(b['w'].sum(1),w,atol=1.e-10)
        np.testing.assert_allclose(b['sector'],3*(w[:,1]-w[:,0]))
        for tag in ['native','credit','add']:
            np.testing.assert_allclose(b[tag].sum(1),b['ret'][:,1],atol=1.e-11)
        np.testing.assert_allclose(b['ret'][:,1],b['unit']*b['budget']*1.05*b['mult'],atol=1.e-11)
        np.testing.assert_allclose(b['nav'][1:],(1+b['ret'].sum(1)).cumprod())
        np.testing.assert_allclose(np.load(file(folder('18-functions')+c+'.npz'))['power'][1:],b['log'].cumsum(0),atol=1e-10)
        assert int(b['mismatch'].sum())==dict(main=62,stress=60)[c]
        for key,kind in [('nav','J01'),('standalone','V7')]:
            nav=b[key];rec=find(rows(ep+'events.csv'),cost=c,book=kind,mode='continuous')
            dd=1-nav/np.maximum.accumulate(nav)
            for level in [5,10,15,20]:
                hits=[];flag=False
                for j,x in enumerate(dd):
                    if x<1e-12:flag=False
                    if x>=level/100 and not flag:hits.append(ds[j]);flag=True
                assert hits==[q['first'+str(level)]for q in rec if int(q['level'])>=level]
            for q in rec:
                i,j,h=[int(q[k])for k in ['p','q','h']]
                np.testing.assert_allclose(1-nav[j]/nav[i],float(q['depth']))
                v=b['native']if key=='nav'else np.c_[b['parts'],b['remainder']]
                for tag,lo,hi in [('loss',i,j),('back',j,h),('back3',j,min(j+3,h))]:
                    vec=v[lo:hi].T@(nav[lo:hi]/nav[i])
                    np.testing.assert_allclose(vec,[float(q[tag+'_'+k])for k in ['shortSOXX','shortSMH','longSOXX','longSMH','other']],atol=1.e-10)
                    np.testing.assert_allclose(vec.sum(),float(q[tag+'_v7']),atol=1.e-10)
        z=dict(np.load(file(feat+c+'.npz')));X=z['x0'];Y=z['y0'][:,0];p=np.r_[0,b['log'][:,1].cumsum()];u=np.arange(len(Y))
        actual=np.maximum(0,p[u+1]-np.min(p[u[:,None]+np.arange(2,7)],axis=1))
        np.testing.assert_allclose(actual,Y,atol=1e-11)
        f=read(feat+'protocol.json')['parameters']['models']
        pred=np.load(file(walk+c+'.npz'))['p0']
        high=b['nav']>=np.maximum.accumulate(b['nav'])-1e-12
        valid=~((u<982)&(u+6>982));saved=find(rows(fx+'forecasts.csv'),cost=c)
        data=folder('20-opportunity')+'features.npz'
        assert sha(data)==read('manifest.json')[data]
        px=np.load(file(data))['px'][:,1]
        sigma=np.r_[np.zeros(21),[np.std(np.diff(px[j-21:j+1]),ddof=1)for j in range(21,len(ds))]]
        v=np.c_[np.r_[0,b['sector']],np.r_[0,b['budget']],np.r_[False,b['both']],sigma,np.r_[np.zeros(21),p[21:]-p[:-21]]]
        for t in range(504,len(Y),126):
            train=u[valid&(u>=126)&(u+6<t)];test=u[valid&(u>=t)&(u<t+126)]
            if not len(test):continue
            for m,name in [(1,'base'),(5,'joint')]:
                a=fit(train,test,X,Y,f[name])
                np.testing.assert_allclose(pred[m,test,0],a,atol=1.e-9)
            train=u[valid&(u>=28)&(u+6<t)&high[u]];test=test[high[test]]
            if len(test):
                for k,name in [(4,'risk'),(5,'gain')]:
                    now=fit(train,test,v,Y,list(range(k)))
                    np.testing.assert_allclose(now,[float(r[name])for r in saved if int(r['i'])in test],atol=1.e-9)
        s=np.array([float(r['delta'])for r in saved]);r=np.array([(float(q['risk'])-float(q['observed']))**2 for q in saved]);g=np.array([int(q['cluster'])for q in saved])
        top=sorted(np.unique(g),key=lambda t:-s[g==t].sum())[:3];left=~np.isin(g,top)
        obs=find(rows(fx+'bands.csv'),cost=c,phase='all')[0]
        np.testing.assert_allclose([s.sum()/r.sum(),s[left].sum()/r[left].sum()],[float(obs[k])for k in ['loss','drop3']])
        assert float(obs['drop3'])<0
        if c=='main':
            fr=find(rows(pk+'frequency.csv'),cost=c,phase='all',cut=10,L=21)[0]
            assert [int(fr[k])for k in ['n','gains','events','joint']]==[177,151,14,14]
    print('Verified 9 sealed stages, 2 costs, 1300 intervals, 2 NAV series per cost, leg attribution, full walk and new-high refits, and top-three exclusions.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)