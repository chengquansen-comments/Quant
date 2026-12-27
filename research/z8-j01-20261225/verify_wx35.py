"""Recheck WX35 report, independent choices and interventions. Python and NumPy only."""
from pathlib import Path
import numpy as np,json,hashlib,csv
def verify(file):
    base='data/local/soxs_template/'
    run=lambda n:base+'research/z8-wx35-'+n+'_20261227/'
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    rows=lambda n,k:list(csv.DictReader(file(run(n)+k+'.csv').open(encoding='utf-8-sig')))
    for n,h in read('manifest.json').items():
        if 'wx35' in n.lower():assert sha(n)==h
    dest=base+'backtest_catalog/z8-wx35-review_20261227/WX35'
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html']and sha(run('review')+'standard.md')==bind['standard']
    for key,h in bind['seals'].items():
        n=base+'research/'+key+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json');assert sha(n+'protocol.json')==rec['protocol_sha256']
        for k,v in rec['artifacts_sha256'].items():assert sha(n+k)==v
    roles=rows('measure','roles');assert len(roles)==306
    for q in roles:
        np.testing.assert_allclose(sum(float(q[k+'Log'])for k in ['wood','fire','weaken','decline']),float(q['net']),atol=1e-10)
    audit=rows('decision','audit');choices=rows('decision','choices');tests=0
    for r in choices:
        if r['align'] not in ('head','seam')or r['style']!='past'or r['band']!='21'or r['width']=='252':continue
        a=[q for q in audit if q['role']==r['role']and q['start']==r['start']]
        assert len(a)==51
        b=max(a,key=lambda q:float(q['prior']or '-inf'))
        if float(b['prior'])<=1.e-10:b=a[0]
        assert b['key']==r['chosen']
        assert int(r['hit'])==int(float(b['result'])>1.e-10 and r['chosen']!=a[0]['key'])
        tests+=1
    assert tests==40
    summary=rows('intervention','summary');z=dict(np.load(file(run('intervention')+'paths.npz')))
    assert len(z['nav'])==42
    np.testing.assert_allclose(np.diff(z['nav'])/z['nav'][:,:-1],z['book'][:,:,0]/75000,atol=1.e-10)
    for r in summary:
        a=next(q for q in summary if q['case']=='original'and all(q[t]==r[t]for t in ['phase','cost','key']))
        v=z['nav'][int(r['index'])]/z['nav'][int(a['index'])]
        l,h={'all':(0,1300),'test':(252,1300),'pre':(252,982),'post':(982,1300)}[r['phase']]
        np.testing.assert_allclose(v[h]/v[l]-1,float(r['vsOwn']),atol=1.e-10)
    for a in rows('intervention','plan'):
        scores=np.array([[float(a[str(k)+c])for c in ('main','stress')]for k in range(4)]).max(1)
        assert int(a['choice'])==(scores.argmin()if min(scores)<-1.e-10 else -1)
    print('Verified 5 evidence sets, 306 role panels, 40 choices and 42 paths.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)