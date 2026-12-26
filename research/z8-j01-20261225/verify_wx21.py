"""Offline recheck of the WX21 report. Original Git bytes, Python and NumPy only."""
from pathlib import Path
import csv, hashlib, json
import numpy as np
def verify(file):
    read=lambda n:json.loads(file(n).read_bytes())
    rows=lambda n:list(csv.DictReader(file(n).open(encoding='utf-8-sig')))
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    folder=lambda tag:base+'research/z8-wx'+tag+'_20261226/'
    src,fc,book,cv,drv,order=[folder('21-'+t)for t in ('clock','race','ledger','coverage-r2','drivers','review')]
    dest=base+'backtest_catalog/z8-wx21-review_20261226/WX21'
    for path,h in read('manifest.json').items():
        if 'wx21' in path.lower():assert sha(path)==h,path
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html']
    assert sha(order+'report.md')==bind['report'] and sha(order+'state.json')==bind['state']
    assert sha('tools/soxs_template/z8_wx21_report.py')==bind['renderer']
    for d,h in bind['sources'].items():
        n=base+'research/'+d+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json')
        assert sha(n+'protocol.json')==rec['protocol_sha256']
        for k,t in rec['artifacts_sha256'].items():assert sha(n+k)==t
    z=dict(np.load(file(src+'clock.npz')))
    ds=z['dates'];assert len(ds)==1311 and ds[1300]=='2026-12-10' and ds[-1]=='2026-12-24'
    assert read(order+'state.json')['forward']==0
    alt=rows(cv+'coverage.csv')
    def take(values,**kw):return [r for r in values if all(r[k]==str(v)for k,v in kw.items())]
    def ranks(y,x):
        a=x[y];b=x[~y]
        return np.mean((a[:,None]>b)+.5*(a[:,None]==b))
    event={}
    for name in ('crypto','semi','third'):
        s=np.column_stack([z[name+t+'2.0'][:1301,0]for t in 'DWM'])
        event[name]=[t for t in range(1,1301)if s[t-1,0]==1 and list(s[t])==[-1,1,1]]
        for r in take(rows(fc+'predictions.csv'),name=name,k=2.0):
            i=int(r['i']);j=i+int(r['lag']);assert i in event[name]
            assert i>=504 and i+22<=1300 and not i<982<i+22
            for u in range(i+1,i+23):
                a=s[u,0]>0;b=(s[u,1:]<0).any()
                if a or b:
                    assert u>j and r['label']==('tie'if a and b else 'spread'if b else 'repair')
                    break
            else:assert r['label']=='open'
            assert abs(sum(float(r[k]) for k in ['race','tieProb','repairProb','openProb'])-1)<1.e-10
    for c in ('main','stress'):
        P=z[c+'Power']
        old=folder('18-functions')+c+'.npz'
        assert sha(old)==read('manifest.json')[old]
        np.testing.assert_allclose(P,np.load(file(old))['power'],atol=1.e-11)
        nav=np.exp(P.sum(1));peak=np.maximum.accumulate(nav);dd=1-nav/peak
        windows=np.r_[526:983,1004:1301]
        drivers=rows(drv+'drivers.csv')
        for m in [5,10,15,20]:
            below=dd>=m/100;cross=[];deep=False
            for t in range(len(dd)):
                if dd[t]<1e-12:deep=False
                if below[t] and not deep:deep=True;cross.append(t)
            assert cross==[int(r['i'])for r in take(rows(cv+'drawdowns.csv'),cost=c,level=m)]
            for r in take(drivers,cost=c,level=m):
                t=int(r['i']);p=int(np.argmax(nav[:t+1]));x=P[t]-P[p]
                assert r['driver']==['crypto','semi','third'][np.argmin(x)]
                np.testing.assert_allclose([float(r[k])for k in ['crypto','semi','third']],x)
            for ph in ('all','pre','post'):
                ix=[u for u in windows if ph=='all' or (u<=982)==(ph=='pre')]
                for scope,legs in [('crypto',['crypto']),('semi',['semi']),('either',['crypto','semi']),('any',list(event))]:
                    eligible=set()
                    for name in legs:
                        for j in event[name]:eligible.update(range(j+2,j+23))
                    row=take(alt,k=2.,scope=scope,phase=ph,level=m,cost=c)[0]
                    assert len(eligible.intersection(ix))==int(row['active'])
                    assert len(set(ix).intersection(cross))==int(row['n'])
                    assert len(eligible.intersection(ix,cross))==int(row['hits'])
        for lag,n in [(0,15),(1,13),(5,9)]:
            A=take(rows(book+'exposure.csv'),cost=c,name='crypto',k=2.,lag=lag)
            assert len(A)==n
            i=np.array([int(q['i'])for q in A]);x=np.array([float(q['race'])for q in A])
            u=P[i+22]-P[i+lag+1];y=np.array([q['label']=='spread'for q in A])
            np.testing.assert_allclose([float(q['leg'])for q in A],u[:,0])
            score=take(rows(book+'accuracy.csv'),cost=c,name='crypto',k=2.,lag=lag,phase='all',apart=0,score='race')[0]
            np.testing.assert_allclose([ranks(y,x),ranks(u[:,0]<-1e-10,x),((y-x)**2).mean()],[float(score[k]) for k in ['auc','accountLoss','brier']])
            if lag==5:np.testing.assert_allclose([ranks(y,x),ranks(u[:,0]<-1e-10,x)],[.9,.2])
    print('WX21 verified: 8 protocols, labels and clocks, two J01 account paths, first crossings, drivers, timing, accuracy and coverage.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)