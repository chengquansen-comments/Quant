"""Offline check of aggregate evidence. No market API, no trading credentials."""
from pathlib import Path
import csv,json,hashlib
import numpy as np
def verify(path):
    sha=lambda k:hashlib.sha256(path(k).read_bytes()).hexdigest()
    get=lambda k:json.loads(path(k).read_bytes())
    rows=lambda k:list(csv.DictReader(path(k).open(encoding='utf-8-sig')))
    base='data/local/soxs_template/'
    prefix=base+'research/'
    folder='z8-jholdout_20261225'
    early='z8-jearly-r3_20261225'
    dest=prefix+folder+'/'
    html=base+'backtest_catalog/'+folder+'/J-forward'
    binding=get(html+'.binding.json')
    assert sha(html+'.html')==binding['html']
    assert sha('tools/soxs_template/z8_jf_report.py')==binding['renderer']
    for k,h in binding['files'].items():assert sha(dest+k)==h
    plan=prefix+'z8-jforward_20261225/plan.json'
    assert sha(plan)==binding['plan'] and not get(plan)['live']
    for n,h in get(plan)['code'].items():
        if n.startswith('z8_jf_'):assert sha('tools/soxs_template/'+n)==h
    for n,h in get('manifest.json').items():
        if any(tag in n for tag in ('z8-jholdout','z8-jearly','z8-jforward','z8_jf_','verify_forward','Z8-forward')):assert sha(n)==h,n
    for name in (folder,early):
        p=prefix+name+'/'
        assert binding['sources'][name]==sha(p+'results.json')
        o=get(p+'results.json')
        assert o['protocol_sha256']==sha(p+'protocol.json')
        for k,h in o['artifacts_sha256'].items():assert sha(p+k)==h
        z=np.load(path(p+'paths.npz'));full=name==folder
        a=rows(p+('metrics.csv' if full else 'early.csv'))
        assert len(a)==len(z['nav'])==(48 if full else 24)
        for i,q in enumerate(a):
            y=z['nav'][i];v=z['cal'][i] if full else y
            assert y[0]==100000 and abs(float(q['end'])-y[-1])<1e-6
            assert abs(float(q['dd'])-max(1-v/np.maximum.accumulate(v)))<1.e-10
            if full:np.testing.assert_allclose(z['legs'][i].sum(1),np.diff(y),rtol=0,atol=1.e-5)
    ev=rows(dest+'events_j01.csv');sel=[r for r in rows(dest+'portability.csv') if r['key']=='J01']
    assert len(ev)==156 and len(sel)==12
    for r in sel:
        a=[q for q in ev if (q['cost'],q['basket'])==(r['cost'],r['basket'])]
        assert len(a)==13
        assert all(abs(sum(float(q[k])for k in ('crypto','v7','third'))-float(q['log_diff']))<1e-9 for q in a)
        pos=sorted([float(q['log_diff'])for q in a if float(q['log_diff'])>0],reverse=True)
        assert abs(sum(pos[:3])/sum(pos)-float(r['top3']))<1.e-9
        assert max(a,key=lambda x:float(x['log_diff']))['start']==r['best']=='2025-08-13'
    print('OK: 48 portfolios, 24 earlier paths, 156 contributions, plan and report bindings')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
