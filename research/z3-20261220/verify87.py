"""Offline checksum, reference and factorial reconciliation. Python 3.10+."""
from pathlib import Path
import json,math,hashlib
folder=Path(__file__).resolve().parent
root=(folder if (folder/'data/local/soxs_template').exists() else Path.cwd())/'data/local/soxs_template/research'
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify(name):
    path=root/(name+'_20261220')
    a=load(path/'results.json')
    for k,v in dict(a['artifacts_sha256'],**{'protocol.json':a['protocol_sha256']}).items():
        if sha(path/k)!=v:raise ValueError(path/k)
    if 'orders' in a and sha(path/'cuts.csv')!=a['orders']:raise ValueError('csv')
    return a,load(path/'ledger.json'),load(path/'protocol.json')
def same(x,y):
    if not math.isclose(x,y,abs_tol=1e-7,rel_tol=1e-9):raise ValueError((x,y))
a,l,p=verify('z3-causes-87-results')
b,t,q=verify('z3-causes-87-attribution')
_,prior,_=verify('z3-retry-85')
_,old,_=verify('z3-passive-83')
for k,v in l['paths'].items():
    for c,w in v.items():
        y=w['nav']
        if k in p['controls'] and prior['paths'][k][c]['nav']!=y:raise ValueError(k)
        if k==p['parameters']['masks']['15'] and old['paths'][k][c]['nav']!=y:raise ValueError(k)
        same(75000*sum(end/start-1 for start,end in zip(y,y[1:])),a['results'][k][c]['fixed']['pnl'])
        peak=dd=0
        for n in w['calendar']:
            peak=max(n,peak);dd=max(dd,1-n/peak)
        same(dd,a['results'][k][c]['fixed']['calendar_dd'])
for c,groups in t.items():
    for label,v in groups.items():
        for i in range(5):
            same(sum(w['share'][i] for w in b['results'][c][label].values()),v[p['parameters']['masks']['15']][i]-v[p['parameters']['masks']['0']][i])
print('Verified',2*len(l['paths']),'paths; 4 reference strategies; 6 attribution tables')
