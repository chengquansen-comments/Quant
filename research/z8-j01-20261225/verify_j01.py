"""Offline checks, Python 3 and NumPy. Run from the GitHub handoff directory."""
from pathlib import Path
import json,hashlib,csv,numpy as np
def verify(resolve):
    read=lambda n:json.loads(resolve(n).read_bytes())
    sha=lambda n:hashlib.sha256(resolve(n).read_bytes()).hexdigest()
    for n,h in read('manifest.json').items():assert sha(n)==h,n
    root='data/local/soxs_template/'
    folder='z8-jmix195-audit_20261225/'
    report=root+'backtest_catalog/'+folder
    bind=read(report+'J01.binding.json')
    assert sha(report+'J01.html')==bind['html']
    for d,h in bind['sources'].items():
        p=root+'research/'+d+'/'
        assert sha(p+'results.json')==h
        rec=read(p+'results.json')
        assert sha(p+'protocol.json')==rec['protocol_sha256']
        for name,k in rec['artifacts_sha256'].items():assert sha(p+name)==k,name
    cfg=read(root+'research/'+folder+'J01.json')
    assert cfg['third_policy']=='Z8.351-vote@0.1.0' and cfg['crypto_policy']=='Z8.355-style-fast-center25@0.1.0' and not cfg['orders_enabled']
    prefix=root+'research/z8-jmix195_20261225/'
    rows=lambda n:list(csv.DictReader(resolve(n).open(encoding='utf-8-sig')))
    z=np.load(resolve(prefix+'paths.npz'));days=z['dates'].tolist()
    assert len(days)==1301 and days[982]=='2025-09-05'
    for i,row in enumerate(rows(prefix+'metrics.csv')):
        v=z['nav'][i];d0=z['cal'][i]
        assert v[0]==100000 and abs(v[-1]-float(row['ending']))<1e-5
        np.testing.assert_allclose(z['legs'][i].sum(1),np.diff(v),atol=1.e-5,rtol=0.)
        assert abs(max(1-d0/np.maximum.accumulate(d0))-float(row['calendar_dd']))<1.e-10
    count=0
    for row in rows(prefix+'ledger.csv'):
        if row['key']!=cfg['id']:continue
        count+=1
        assert abs(float(row['principal'])+float(row['locked'])-float(row['equity']))<1e-5
        assert float(row['cratio'])+float(row['vratio'])<=2.150000001
        if float(row['reserve'])>1e-10:assert float(row['requestC'])+float(row['requestV'])<1e-10
    assert count==2600
    p=root+'research/z8-jmix195-check-r2_20261225/'
    a=np.load(resolve(p+'native.npz'))
    for j,row in enumerate(rows(p+'native.csv')):
        v=a['nav'][j]
        assert len(v)==95 and abs(v[0]-float(row['seed']))<1.e-6 and abs(v[-1]/v[0]-1-float(row['total']))<1.e-9
    print('Verified paths',len(z['nav']),len(a['nav']),'capital observations',count)
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
