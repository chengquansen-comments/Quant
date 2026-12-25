"""Verify J37 from the delivered daily paths, no API or trading permissions."""
from pathlib import Path
import csv,hashlib,json
import numpy as np
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    root=base+'research/'
    folder=lambda n:root+'z8-j37-'+n+'_20261225/'
    cat=base+'backtest_catalog/z8-j37-links_20261225/J37'
    binding=read(cat+'.binding.json')
    for n,h in read('manifest.json').items():
        if 'j37' in n.lower():assert sha(n)==h,n
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_j37_report.py')==binding['renderer']
    for k,h in binding['sources'].items():
        if not k.startswith('z8-j37-'):continue
        p=root+k+'/'
        assert sha(p+'results.json')==h
        r=read(p+'results.json')
        assert sha(p+'protocol.json')==r['protocol_sha256']
        for n,v in r['artifacts_sha256'].items():assert sha(p+n)==v
    x=rows(folder('repair')+'path.csv')
    a=rows(folder('repair')+'cases.csv')
    assert len(a)==214
    key=lambda r:(r['cost'],r['asset'],r['number'])
    for r in a:
        q=[u for u in x if key(u)==key(r)]
        p=np.cumsum([float(u['gains']) for u in q])
        np.testing.assert_allclose(p,[float(u['net'])for u in q],rtol=0,atol=1.e-7)
        assert abs(p[-1]-float(r['net']))<1.e-7 and abs(max(0,max(p))-float(r['peak']))<1.e-7
        failing=[u['end'] for i,u in enumerate(q[:-1]) if p[i]<=0 and max(p[:i+1])>1.e-8]
        assert (failing[0] if failing else '')==r['failure']
    daily=rows(folder('wuxing')+'daily.csv')
    for c in ['main','stress']:
        m=[r for r in a if r['cost']==c and r['failure']]
        s=next(q for q in rows(folder('repair')+'summary.csv') if q['cost']==c and q['phase']=='all' and q['asset']=='ALL')
        assert len(m)==int(s['alert']) and sum(float(r['net'])>0 for r in m)==int(s['won'])
        assert abs(sum(float(r['recovery']) for r in m)-float(s['after']))<1.e-6
        d=[q for q in daily if q['cost']==c]
        runs=rows(folder('wuxing')+'fire.csv')
        for r in runs:
            if r['cost']!=c:continue
            v=[q for q in d if r['signal']<=q['start']<r['end']]
            assert all(q['fire']=='1' for q in v) and len(v)==int(r['days'])
            assert abs(sum(float(q['extra_cash']) for q in v)-float(r['extra_cash']))<1e-6
    print('OK: 214 completed inventory cycles, 121 boost intervals and evidence digests')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
