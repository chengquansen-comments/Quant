"""Verify J47 from the delivered daily paths, no API or trading permissions."""
from pathlib import Path
import csv,hashlib,json
import numpy as np
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    root=base+'research/'
    folder=lambda n:root+'z8-j'+n+'_20261225/'
    cat=base+'backtest_catalog/z8-j45-summary_20261225/J47'
    binding=read(cat+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(s in n.lower()for s in ('j38','j44','j45','j46','j47')):assert sha(n)==h,n
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_j47_report.py')==binding['renderer']
    for k,h in binding['sources'].items():

        p=root+k+'/'
        assert sha(p+'results.json')==h
        r=read(p+'results.json')
        assert sha(p+'protocol.json')==r['protocol_sha256']
        for n,v in r['artifacts_sha256'].items():assert sha(p+n)==v
    z=np.load(file(folder('44-cycle')+'paths.npz'))
    metrics=rows(folder('44-cycle')+'metrics.csv')
    assert len(metrics)==86 and len(rows(folder('45-robust')+'withdrawals.csv'))==218
    for i,q in enumerate(metrics):
        nav=z['nav'][i];cal=z['cal'][i]
        assert len(nav)==1301
        assert abs(max(1-cal/np.maximum.accumulate(cal))-float(q['dd']))<1.e-10
        assert abs(nav[-1]/nav[0]-1-float(q['total']))<1.e-8
    for c in ['main','stress']:
        e=rows(folder('45-summary')+'summary.csv')
        for ph in ['all','pre','post']:
            a=[r for r in e if r['cost']==c and r['scenario']=='normal' and r['phase']==ph]
            assert len(a)==13
            for r in a:assert abs((1+float(r['total']))/(1+float(a[0]['total']))-1-float(r['relative']))<1.e-9
    m=rows(folder('46-memory')+'episodes.csv')
    for q in m:
        if not q['recovered']or q['complete']=='0':continue
        i=int(q['bars']);n=int(q['n'])
        assert q['sequence'][i]in '木火'
        assert int(q['again'])==int(any(u in '金水'for u in q['sequence'][i+1:i+n+1]))
    v=rows(folder('47-visible')+'visible.csv')
    for r in rows(folder('47-visible')+'summary.csv'):
        if r['phase']!='all':continue
        a=[q for q in v if q['status']=='ok'and all(q[k]==r[k]for k in ['cost','market','n','label'])]
        assert len(a)==int(r['count'])
        assert sum(float(q['target'])>float(q['held'])+1.e-9 for q in a)==int(r['increase'])
        if a:assert abs(np.mean([float(q['net'])for q in a])-float(r['mean']))<1.e-10
    print('OK: J38-J47 files, 86 paths, support failures and J01 visibility')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)