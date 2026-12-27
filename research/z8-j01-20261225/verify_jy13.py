"""Offline JY13-16 audit. Run with NumPy in the original Git checkout."""
import json,csv,hashlib
from pathlib import Path
import numpy as np
def verify(file):
    base='data/local/soxs_template/'
    folder=lambda n:base+'research/z8-jy'+n+'_20261227/'
    read=lambda n:json.loads(file(n).read_bytes())
    digest=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    def rows(n,k):return list(csv.DictReader(file(folder(n)+k+'.csv').open(encoding='utf-8-sig')))
    for n,h in read('manifest.json').items():
        if any(z in n.lower()for z in ['jy13','jy_integr']):assert digest(n)==h,n
    f=base+'backtest_catalog/z8-jy13-review_20261227/JY13-16'
    b=read(f+'.binding.json')
    assert digest(f+'.html')==b['html']
    for name,ext in [('report','md'),('state','json')]:assert digest(folder('13-review')+name+'.'+ext)==b[name]
    count=0
    for k,h in b['seals'].items():
        root=base+'research/'+k+'/'
        assert digest(root+'results.json')==h
        rec=read(root+'results.json');assert digest(root+'protocol.json')==rec['protocol_sha256']
        for n,h in rec['artifacts_sha256'].items():
            assert digest(root+n)==h
            if not n.endswith('.npz'):continue
            with np.load(file(root+n))as a:
                nav=a['nav'];r=np.diff(nav)/nav[:-1]
                assert len(r)in [94,1300] and min(nav)>0
                if 'book'in a:np.testing.assert_allclose(r,a['book'][:,1:4].sum(1)/75000,atol=1e-9)
                elif 'raw'in a:np.testing.assert_allclose(r,a['raw'].sum(1)/75000,atol=1e-9)
                if 'trace'in a:
                    tr=a['trace'];assert np.min(tr[:,0]-tr[:,1])>-1.e-9
                    np.testing.assert_allclose((tr[:,6]+tr[:,7])*75000,np.r_[0,tr[:-1,13].cumsum()],atol=1.e-5)
                if 'cal'in a:
                    cal=a['cal']
                    np.testing.assert_allclose(cal[[0,-1]],nav[[0,-1]],atol=1.e-6)
                count+=1
    assert digest(folder('13-review')+'candidates.json')==b['candidates']
    def get(f,n):return dict(np.load(file(folder('13-'+f)+n+'.npz')))
    def path(c,k):
        if k in ['JY16','JY16D']:return get('water-r1' if k=='JY16'else 'water-d',c+'-'+k+'-normal')
        return get('integrate-r1',c+'-'+k)
    tab=rows('13-review','comparison')
    spans={'all':(0,1300),'pre':(0,982),'post':(982,1300)}
    for c in ['main','stress']:
        ref=path(c,'J01')['nav']
        for k in {x['key']for x in tab}:
            a=path(c,k);v=a['nav']
            if k in ['JY16','JY16D']:
                p='water-r1'if k=='JY16'else'water-d'
                cash=get(p,c+'-'+k+'-reserve')
                np.testing.assert_allclose(v,get('allocation',c+'-'+('JY15R'if k=='JY16'else'JY15')+'-cash')['nav'],rtol=1.e-10)
                native=get(p,c+'-'+k+'-native')
            else:
                cash=get('roles','cash-'+c+'-'+k)
            np.testing.assert_allclose(cash['raw'][:,:2],a['book'][:,1:3],atol=1.e-6)
            np.testing.assert_allclose(cash['raw'][:,2],-a['book'][:,16],atol=1.e-6)
            for q in [x for x in tab if x['cost']==c and x['key']==k]:
                l,h=spans[q['phase']]
                assert abs(v[h]/v[l]/(ref[h]/ref[l])-1-float(q['relative']))<1e-9
                assert abs(a['book'][l:h,0].sum()-float(q['cash']))<1e-5
                if q['phase']=='all':
                    assert abs((v[-1]/75000)**(365.25/1891)-1-float(q['cagr']))<1e-8
                    cal=a['cal'];dd=1-cal/np.maximum.accumulate(cal)
                    assert abs(max(dd)-float(q['dd']))<1e-8
        for r in rows('13-review','native'):
            if r['cost']!=c:continue
            k=r['key']
            z=get('water-r1'if k=='JY16'else 'water-d',c+'-'+k+'-native')if k in ['JY16','JY16D']else get('native-r2',c+'-'+k)
            assert abs(z['nav'][-1]/get('native-r2',c+'-J01')['nav'][-1]-1-float(r['relative']))<1e-8
    for name in ['13-audit','13-water-audit']:
        for row in rows(name,'attribution'):
            assert abs(float(row['cash'])-sum(float(row[n])for n in ['C','V','T']))<1e-6
    print('Verified',len(b['seals']),'bundles,',count,'paths,',len(tab),'normal comparisons, reserve and native returns.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)