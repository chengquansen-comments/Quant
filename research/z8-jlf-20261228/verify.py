"""Offline consistency checks for the released study. Python 3.10+ and NumPy."""
import json, hashlib, csv
from pathlib import Path
import numpy as np
def verify(file):
    if not __debug__:raise RuntimeError("Assertions required")
    def get(p):return json.loads(file(p).read_bytes())
    def sha(p):return hashlib.sha256(file(p).read_bytes()).hexdigest()
    def read(p):return list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    root='data/local/soxs_template/'
    def run(k):return root+'research/z8-jlf-'+k+'_20261228/'
    link=root+'backtest_catalog/z8-jlf-report_20261228/JLF'
    binding=get(link+'.binding.json')
    assert sha(link+'.html')==binding['html']
    for k,v in [('report','report.md'),('state','state.json'),('config','variants.json')]:
        assert sha(run('report')+v)==binding[k]
    for n in ['manifest.json','arrays.json','arrays2.json']:
        for name,h in get(n).items():assert sha(name)==h,name
    attempts=0
    for loc,h in binding['seals'].items():
        b=root+'research/'+loc+'/'
        assert sha(b+'results.json')==h
        result=get(b+'results.json')
        assert sha(b+'protocol.json')==result['protocol_sha256']
        for i,j in result['artifacts_sha256'].items():assert sha(b+i)==j,i
        for i,j in get(b+'protocol.json')['data_visibility']['scripts6'].items():assert sha('tools/soxs_template/'+i)==j
        attempts+=1
    dates=np.array([q['first']for q in read(run('origin')+'daily.csv')if q['cost']=='main'])
    assert len(dates)==1300 and dates[982]=='2025-09-05'
    metrics={(q['key'],q['cost'],q['phase']):q for q in read(run('audit')+'metrics.csv')if q['case']=='normal'and q['ref']=='JLR96'}
    paths=0;checks=0;navs={};skipped=0;coverage={c:np.zeros(1300)for c in ['main','stress']}
    for path in get('arrays.json')|get('arrays2.json'):
        with np.load(file(path))as z:
            if 'nav'not in z:continue
            v=z['nav'];cal=z['cal']
            assert len(v)in(95,1301) and v.min()>0 and abs(v[0]-75000)<1e-6
            g=z['raw'].sum(1)if 'raw'in z else z['book'][:,1:4].sum(1)
            np.testing.assert_allclose(np.diff(v)/v[:-1],g/75000,atol=1e-9)
            if 'brake'in z:np.testing.assert_allclose(v[:-1]/75000,z['brake'][:,0],atol=1e-9)
            if 'core'in z:
                np.testing.assert_allclose(np.abs(z['core']).sum(1)*75000,z['book'][:,6:8].sum(1),atol=1e-5)
                assert np.all(z['book'][:,4]/75000+1e-8>=z['prior'])
            if 'limits'in z:assert np.all(z['limits'][:,2]<=z['limits'][:,1])
            if 'controller'in z:
                assert np.isfinite(z['controller']).all()
                assert (z['controller'][:,2:4]>=-1.e-9).all()
            paths+=1
            name=Path(path).stem.removeprefix('control-')
            if not name.startswith('normal-'):continue
            _,cost,k=name.split('-',2)
            if k.startswith('JLS61-S'):
                b=z['controller'][:,20]>0
                assert b.sum()==260 and z['limits'][b,2].max()==0 and np.all(z['third'][b]<=z['prior'][b]+1.e-10)
                coverage[cost]+=b
                continue
            if k in ('JLS61-10','JLS61-14')and 'ages-r1' not in path:
                np.testing.assert_allclose(v,np.load(file(run('origin')+cost+'.npz'))['actual'],rtol=1.e-10)
                skipped+=1
                continue
            navs[k,cost]=v
            if k=='JLS61-R':continue
            b=z['book']
            sp=int((np.datetime64(dates[982])-np.datetime64(dates[0])).astype(int))
            for ph,l,h,u,w in [('all',0,1300,0,1891),('pre',0,982,0,sp),('post',982,1300,sp,1891)]:
                r=metrics[k,cost,ph];a=cal[u:w+1];dd=1-a/np.maximum.accumulate(a)
                events=int(sum(np.maximum.reduceat(dd,np.flatnonzero(dd<1e-13))>.2))
                for col,val in dict(dd=max(dd),n20=events,deep=sum(dd>=.20),cagr=(v[h]/v[l])**(365.25/(w-u))-1,thirdUsed=b[l:h,5].mean()/75000,reserve=b[l:h,4].mean()/75000,gross=b[l:h,8].mean()/75000).items():
                    assert abs(float(r[col])-val)<1e-8,(k,cost,ph,col,r[col],val)
                checks+=1
    assert skipped==4
    for c in ['main','stress']:
        assert np.all(coverage[c]==1)
        base=np.load(file(run('origin')+c+'.npz'))
        for k in ['JLR96','JLS61-R']:np.testing.assert_allclose(navs[k,c],base['actual'],rtol=1.e-10)
        np.testing.assert_allclose(base['crypto'].sum(1),base['net'][:,0],atol=1.e-5)
        np.testing.assert_allclose(base['crypto'].sum(1)-base['retained'].sum(1),base['inc'][:,0],atol=1.e-5)
    goals=read(run('report')+'goals.csv')
    assert len(goals)==144 and all(int(v['groups'])<=20 and int(v['signals'])<=32 for v in goals)
    assert checks==306 and attempts==20
    for k in ('62','63','64','62-c','63-c'):
        a=read(run('test-jls'+k)+'matches.csv')
        assert len(a)==6 and all(q['ok']=='1'and abs(float(q['gap']))<=.001 for q in a)
    for q in read(run('audit')+'rank.csv'):
        assert abs(float(q['score'])-min(float(q['main']),float(q['stress'])))<1.e-10
    print('Verified',attempts,'runs,',paths,'ledgers and',checks,'return/occupancy/drawdown summaries')
if __name__=='__main__':verify(lambda p:Path(__file__).resolve().parent/p)
