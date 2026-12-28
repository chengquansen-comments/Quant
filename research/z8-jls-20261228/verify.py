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
    def run(k):return root+'research/z8-jls-'+k+'_20261228/'
    link=root+'backtest_catalog/z8-jls-report_20261228/JLS'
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
        for i,j in get(b+'protocol.json')['data_visibility']['scriptsJLS'].items():assert sha('tools/soxs_template/'+i)==j
        attempts+=1
    f=run('check-jls33')
    fail=get(f+'failed_run.json')
    assert fail['hash']==sha(f+'protocol.json')
    for n,h in fail['files'].items():
        assert sha(f+n)==h
        with np.load(file(f+n))as a,np.load(file(run('check-jls33-r1')+n))as b:
            for field in ['book','nav','decision','goal']:np.testing.assert_array_equal(a[field],b[field])
    dates=np.load(file(run('inputs')+'regime.npz'))['dates']
    assert len(dates)==1300 and dates[982]=='2025-09-05'
    metrics={(q['key'],q['cost'],q['phase']):q for q in read(run('audit')+'metrics.csv')if q['case']=='normal'and q['ref']=='JLR96'}
    paths=0;checks=0;navs={}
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
            paths+=1
            name=Path(path).stem.removeprefix('control-')
            if not name.startswith('normal-'):continue
            _,cost,k=name.split('-');navs[k,cost]=v
            if k=='JLS00':continue
            b=z['book']
            sp=int((np.datetime64(dates[982])-np.datetime64(dates[0])).astype(int))
            for ph,l,h,u,w in [('all',0,1300,0,1891),('pre',0,982,0,sp),('post',982,1300,sp,1891)]:
                r=metrics[k,cost,ph];a=cal[u:w+1];dd=1-a/np.maximum.accumulate(a)
                events=int(sum(np.maximum.reduceat(dd,np.flatnonzero(dd<1e-13))>.2))
                for col,val in dict(dd=max(dd),n20=events,deep=sum(dd>=.20),cagr=(v[h]/v[l])**(365.25/(w-u))-1,thirdUsed=b[l:h,5].mean()/75000,reserve=b[l:h,4].mean()/75000,gross=b[l:h,8].mean()/75000).items():
                    assert abs(float(r[col])-val)<1e-8,(k,cost,ph,col,r[col],val)
                checks+=1
    for c in ['main','stress']:np.testing.assert_allclose(navs['JLS00',c],navs['JLR96',c],rtol=1.e-10)
    goals=read(run('report')+'goals.csv')
    assert len(goals)==52 and all(int(v['groups'])<=20 and int(v['signals'])<=35 and v['allGoalsVsParent']=='0' for v in goals)
    assert checks==330 and attempts==17
    print('Verified',attempts,'runs,',paths,'ledgers and',checks,'return/occupancy/drawdown summaries')
if __name__=='__main__':verify(lambda p:Path(__file__).resolve().parent/p)
