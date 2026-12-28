"""Run on unmodified Git bytes with NumPy. No upstream quotes or account access."""
from pathlib import Path
import numpy as np
import hashlib,csv,json
def run(file):
    assert __debug__
    def get(n):return json.loads(file(n).read_bytes())
    def digest(n):return hashlib.sha256(file(n).read_bytes()).hexdigest()
    def rows(n):return list(csv.DictReader(file(n).open(encoding='utf-8-sig')))
    root='data/local/soxs_template/'
    def folder(k):return root+'research/z8-jpl-'+k+'_20261228/'
    binding=root+'backtest_catalog/z8-jpl-delivery_20261228/JPL'
    b=get(binding+'.binding.json')
    assert b['html']==digest(binding+'.html')
    for name,rel in [('report','report.md'),('configuration','candidates.json'),('state','state.json')]:
        assert b[name]==digest(folder('delivery')+rel)
    for f,h in get('manifest.json').items():assert digest(f)==h,f
    for f,h in get('arrays.json').items():assert digest(f)==h,f
    n=0;normal={}
    for name,h in b['seals'].items():
        p=root+'research/'+name+'/'
        assert digest(p+'results.json')==h
        rec=get(p+'results.json');assert rec['protocol_sha256']==digest(p+'protocol.json')
        for f,value in rec['artifacts_sha256'].items():
            assert digest(p+f)==value,(name,f)
            if not f.endswith('.npz') or name.startswith('z8-jpl-budget_'):continue
            with np.load(file(p+f))as a:
                nav=a['nav'];ret=np.diff(nav)/nav[:-1]
                assert len(nav)in (1301,95)and nav.min()>0 and abs(nav[0]-75000)<1e-6
                legs=a['raw']if 'raw'in a else a['book'][:,1:4]
                np.testing.assert_allclose(ret,legs.sum(1)/75000,atol=1.e-9)
                if 'core'in a:
                    np.testing.assert_allclose(abs(a['core']).sum(1)*75000,a['book'][:,6:8].sum(1),atol=1.e-5)
                    assert np.all(a['book'][:,4]/75000+1.e-8>=a['prior'])
                if 'limits'in a:
                    z=a['limits'];assert np.all((z[:,2]>=0)&(z[:,2]<=z[:,1]))
                if len(nav)==1301 and f.startswith(('main-JPL','stress-JPL')):
                    c,k=f[:-4].split('-');d=a['cal']
                    normal[k,c]=((nav[-1]/nav[0])**(365.25/(len(d)-1))-1,max(1-d/np.maximum.accumulate(d)))
                n+=1
    assert n==318 and len(normal)==178
    p=folder('review')
    screening=rows(p+'screen.csv')
    baseline={r['cost']:r for r in rows(p+'metrics.csv') if r['key']=='JYP06'and r['phase']=='all'and r['case']=='normal'}
    assert len(screening)==89
    for r in screening:
        k=r['key'];both=True
        for c in ('main','stress'):
            a,d=normal[k,c];ref=baseline[c]
            assert abs(a-float(r[c]))<1e-9 and abs(d-float(r['dd'+c.title()]))<1e-9
            both=both and a>=float(ref['cagr'])-1e-10 and d<=float(ref['dd'])+1e-10
        assert int(r['preserve'])==int(both)
        assert int(r['half'])==int(int(r['structures'])<=20 and int(r['signals'])<=35)
    assert sum(int(r['half'])for r in screening)==31 and not any(int(r['joint'])for r in screening)
    assert all(r['status']=='未通过'for r in rows(folder('delivery')+'gates.csv'))
    print('Verified 318 ledgers, 178 full-period results, 89 versions and 31 half-size variants.')
if __name__=='__main__':run(lambda n:Path(__file__).resolve().parent/n)
