"""Reconcile all fixed-principal index returns, cashflows, partial fills and report rows offline."""
from pathlib import Path
import numpy as np,csv,json,hashlib
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    research=base+'research/'
    d=lambda n:research+'z8-'+n+'_20261225/'
    rep=base+'backtest_catalog/z8-j31-results_20261225/J31'
    b=read(rep+'.binding.json')
    assert b['html']==sha(rep+'.html') and b['renderer']==sha('tools/soxs_template/z8_j31_report.py')
    assert sha(d('j31-results')+'stale75.csv')==b['extra']
    for n,h in read('manifest.json').items():
        if any(s in n for s in ['Z8-J31','verify_j31','z8-j30-','z8-j31-','z8_j30_','z8_j31_']):assert sha(n)==h,n
    for n,h in b['sources'].items():
        k=research+n+'/'
        assert sha(k+'results.json')==h
        r=read(k+'results.json')
        assert sha(k+'protocol.json')==r['protocol_sha256']
        for i,z in r['artifacts_sha256'].items():assert sha(k+i)==z,i
    root=d('j30-fixed');doc=d('j31-results')
    a=rows(root+'paths.csv');money=rows(doc+'summary.csv')
    daily=rows(doc+'daily75.csv')
    ds=[q['end']for q in daily if q['cost']=='main'and q['key'].startswith('Z8.J01')]
    assert len(ds)==1300 and ds[981]=='2025-09-05'
    ix=(np.array(['2021-10-06']+ds,dtype='datetime64[D]')-np.datetime64('2021-10-06')).astype(int)
    main=0;lookup={}
    for t in a:
        s=int(t['size']);key=t['key'];c=t['cost']
        n=root+'parts/'+t['i'].zfill(3)+'.npz'
        assert sha(n)==t['sha256']
        with np.load(file(n))as f:
            x,cal,m,h,o=[f[q]for q in ('nav','cal','book','hold','order')]
        assert x[0]==s and min(cal)>0 and len(x)==1301
        np.testing.assert_allclose(cal[ix],x,rtol=1.e-11)
        np.testing.assert_allclose(s*np.cumprod(1+m[:,0]/s),x[1:],rtol=1.e-10)
        np.testing.assert_allclose(m[:,1:4].sum(1),m[:,0],atol=1.e-7,rtol=0)
        np.testing.assert_allclose(m[:,5:8].sum(1),m[:,8],atol=1.e-7,rtol=0)
        np.testing.assert_allclose(o[...,0],o[...,1]+o[...,3],atol=1.e-6)
        assert abs(float(t['cash'])-m[:,0].sum())<1.e-6
        if h.ndim!=3:continue
        main+=1;lookup[s,c,key]=x
        np.testing.assert_allclose(h[:,:,11].sum(1),m[:,1],atol=1.e-6)
        np.testing.assert_allclose(h[:,:,2]-h[:,:,3],h[:,:,0]-h[:,:,1],atol=1.e-6)
        assert np.all(h[:,:,4]<=h[:,:,2]+1.e-6)
        np.testing.assert_allclose(o[...,3],o[...,5:8].sum(-1),atol=1.e-6)
        for ph,l,r in [('all',0,1300),('pre',0,982),('post',982,1300)]:
            row=next(u for u in money if (int(u['size']),u['cost'],u['key'],u['phase'])==(s,c,key,ph))
            v=cal[ix[l]:ix[r]+1];agg=o[l:r].sum((0,1))
            ann=(x[r]/x[l])**(365.25/(ix[r]-ix[l]))-1
            np.testing.assert_allclose([float(row[k])for k in ('cash','dd','cagr','fill','cut_fill','gross','over_avg','gap_avg','stale_avg')],
              [m[l:r,0].sum(),max(1-v/np.maximum.accumulate(v)),ann,agg[:,1].sum()/agg[:,0].sum(),agg[1:,1].sum()/agg[1:,0].sum(),m[l:r,8].mean()/s,*h[l:r,:,2:5].sum(1).mean(0)],rtol=1.e-10,atol=1.e-8)
    assert len(a)==156 and main==48 and len(money)==144
    with np.load(file(d('j30-robust')+'nav.npz'))as z:
        records=rows(d('j30-robust')+'withdrawals.csv')
        assert len(records)==len(z['nav'])
        for v,t in zip(z['nav'],records):assert abs(v[-1]-float(t['end']))<1.e-6
    with np.load(file(d('j31-capacity')+'sensitivity.npz'))as f:
        for i,t in enumerate(rows(d('j31-capacity')+'index.csv')):
            y=f['nav'][i]
            np.testing.assert_allclose(y[1:]/y[:-1]-1,f['cash'][i]/int(t['size']),atol=1.e-10)
    with np.load(file(d('j31-exec')+'two.npz'))as u:
        for i,t in enumerate(rows(d('j31-exec')+'two.csv')):
            np.testing.assert_allclose(u['nav'][i,:983],lookup[75000,t['cost'],t['key']][:983],rtol=1.e-10)
    print('OK: 156 runs, 144 size/cost/phase comparisons, 80 capacity paths,',len(records),'counterfactuals, no-HYPE prefixes')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
