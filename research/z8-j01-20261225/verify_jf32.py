"""Verify JF32 from the delivered daily paths, no API or trading permissions."""
from pathlib import Path
import csv,hashlib,json
import numpy as np
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    root=base+'research/'
    folder=lambda n:root+'z8-jf'+n+'_20261226/'
    cat=base+'backtest_catalog/z8-jf32-audit_20261226/JF32'
    binding=read(cat+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(s in n.lower()for s in ('jf29','jf3')):assert sha(n)==h,n
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_jf32_report.py')==binding['renderer']
    for k,h in binding['sources'].items():

        p=root+k+'/'
        assert sha(p+'results.json')==h
        r=read(p+'results.json')
        assert sha(p+'protocol.json')==r['protocol_sha256']
        for n,v in r['artifacts_sha256'].items():assert sha(p+n)==v
    F=folder('29-forces-r2');P=folder('30-32-paths');A=folder('32-audit')
    for fail in ('29-forces','32-diagnostics'):
        assert sha(folder(fail)+'protocol.json')==read(folder(fail)+'failed_run.json')['protocol']
    from collections import Counter
    z=dict(np.load(file(F+'features.npz')))
    ds=z['dates'].tolist()
    assert len(ds)==1301 and ds[982]=='2025-09-05'
    names=['BTC','ETH','SOL','HYPE']
    feed=rows(F+'volume.csv');meta=rows(F+'features.csv');cases=rows(P+'samples.csv')
    q=lambda key:z['21_5_'+key]
    for j,sym in enumerate(names):
        records=[r for r in feed if r['asset']==sym]
        px=np.array([float(r['log']) for r in records])
        vol=np.array([float(r['volume']) for r in records])
        buy=np.array([float(r['buy']) for r in records])
        assert min(vol)>0 and np.all(buy>=0)and np.all(buy<=vol+1.e-6)
        assert np.all(np.diff(np.array([r['day'] for r in records],dtype='datetime64[D]')).astype(int)==1)
        idx=z['pos'+sym]
        def eff(x):return x.sum()/max(1e-14,np.abs(x).sum())
        for r in meta:
            if r['asset']!=sym:continue
            i=int(r['i']);t=idx[i]
            assert r['date']==ds[i] and r['cut']==records[t]['day']<=r['date']
            assert j!=3 or i>=982
            rr=np.diff(px[t-26:t+1]);u=eff(rr[5:]);w=eff(rr[:-5]);core=eff(rr[5:-5])
            fresh=(u-core+eff(rr)-w)/2
            assert abs(fresh-float(r['fresh']))<1.e-9
            assert abs(fresh+float(r['removed'])-u+w)<1.e-9
            assert abs(vol[t-4:t+1].mean()/vol[t-25:t-4].mean()-float(r['ratio']))<1.e-9
            assert abs(2*buy[t-4:t+1].sum()/vol[t-4:t+1].sum()-1-float(r['flow']))<1.e-9
        for r in cases:
            if r['asset']!=sym:continue
            i=int(r['t']);e=ds.index(r['end']);a,b=idx[i],idx[e]
            assert i<e and not i<982<e
            assert abs(np.expm1(px[b]-px[a])-float(r['ret']))<1.e-10
            stop=px[a:b+1].min()>=px[a-5:a+1].min() and px[b]>px[a]
            target={'bottom':stop,'fire':px[b]>px[a],'fade':px[b]<px[a]}[r['task']]
            assert target==bool(float(r['y']))
    for r in rows(P+'folds.csv'):assert int(r['through'])<int(r['start'])
    cm=rows(A+'comparisons.csv');fore=rows(A+'predictions.csv')
    for model in ['JF29','JF30','JF31','JF32']:
        parts=[r for r in fore if r['name']==model]
        count=Counter(r['day']for r in parts)
        weights=np.array([1/count[r['day']]for r in parts]);weights/=weights.sum()
        actual=np.array([int(float(r['outcome']))for r in parts])
        r=next(q for q in cm if q['case']=='expanding'and q['name']==model and q['phase']=='all')
        for ix,field in enumerate(['before','after']):
            prob=np.array([float(row['p'+str(ix)])for row in parts])
            assert abs(np.average((prob-actual)**2,weights=weights)-float(r[field]))<1.e-10
            delta=prob[actual==1,None]-prob[None,actual==0]
            w=weights[actual==1,None]*weights[None,actual==0]
            auc=np.average((delta>0)+.5*(delta==0),weights=w)
            assert abs(auc-float(r['a'+str(ix)]))<1.e-10
    print('OK: hashes, four tapes, decomposition, volumes, outcome labels, time boundaries and primary Brier/AUC values')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)