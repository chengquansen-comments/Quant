"""Offline standard-library checks for the Z3.84-86 handoff."""
from pathlib import Path
import json,hashlib,math
folder=Path(__file__).resolve().parent
root=(folder if (folder/'data/local/soxs_template').exists() else Path.cwd())/'data/local/soxs_template/research'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify(name):
    r=root/(name+'_20261220')
    q=read(r/'results.json')
    for f,h in dict(q['artifacts_sha256'],**{'protocol.json':q['protocol_sha256']}).items():
        if sha(r/f)!=h:raise ValueError(f)
    if 'trace' in q and sha(r/'retries.csv')!=q['trace']:raise ValueError('CSV')
    return q,read(r/'ledger.json')
a,l=verify('z3-retry-85')
b,legs=verify('z3-retry-85-check-final')
_,prior=verify('z3-passive-83')
def same(x,y):
    if not math.isclose(x,y,abs_tol=1e-5,rel_tol=1e-10):raise ValueError((x,y))
for k,t in l['paths'].items():
    for c,u in t.items():
        if k in prior['paths'] and prior['paths'][k][c]['nav']!=u['nav']:raise ValueError(k)
        v=u['nav'];s=a['results'][k][c]['fixed']
        same(75000*sum(y/x-1 for x,y in zip(v,v[1:])),s['pnl'])
        if not l['cuts'][k]:continue
        same(sum(legs['components'][k][c]),s['pnl'])
        count={};requested=filled=0.
        for i,j,age,flat,lower,q,executed,price,failed,quotes in l['cuts'][k][c]:
            if age!=count.get((i-1,j),0):raise ValueError((k,c,i,j))
            if failed:count[i,j]=age+1
            requested+=price*q;filled+=price*executed
        same(filled/requested,s['exit']['coverage'])
print('Verified',len(l['paths'])*2,'curves and',sum(len(t) for t in l['cuts'].values()),'execution traces')
