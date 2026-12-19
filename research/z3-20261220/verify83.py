"""Python 3.10+ offline check. No account access or additional market data."""
import math,json,hashlib
from pathlib import Path
folder=Path(__file__).resolve().parent
base=(folder if (folder/'data/local/soxs_template').exists() else Path.cwd())/'data/local/soxs_template'
root=base/'research'
def check(x,y):
    if not math.isclose(x,y,abs_tol=1e-7,rel_tol=1e-10):raise ValueError((x,y))
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(name):
    path=root/(name+'_20261220')
    result=load(path/'results.json')
    for k,v in dict(result['artifacts_sha256'],**{'protocol.json':result['protocol_sha256']}).items():
        if sha(path/k)!=v:raise ValueError(path/k)
    return result,load(path/'ledger.json')
q,orders=read('z3-unfilled-82')
a,l=read('z3-passive-83')
s,_=read('z3-passive-83-check')
_,prior=read('z3-size-80')
ref='Z3.82-075-fixed@0.1.0'
for c,rows in orders.items():
    if l['paths'][ref][c]['nav']!=prior['paths']['Z3.81-75000-b20@0.1.0'][c]['nav']:raise ValueError(c)
    check(sum(row['cost'] for row in rows),q['results'][c]['all']['total'])
    check(1-sum(row['left']*row['anchor'] for row in rows)/sum(abs(row['qty'])*row['anchor'] for row in rows),a['results'][ref][c]['fixed']['all']['coverage'])
    for row in rows:
        check(abs(row['qty']),row['left']+row['filled'])
        check(row['cost'],row['left']*((1 if row['qty']>0 else -1)*(row['mark']-row['entry']-row['fund'])-row['entry']*(.001 if c=='main' else .003)))
    for k,t in l['paths'].items():
        v=t[c]['nav'];peak=dd=0.
        check(sum(b/j-1 for j,b in zip(v,v[1:]))*75000,a['results'][k][c]['fixed']['pnl'])
        for y in t[c]['calendar']:
            peak=max(peak,y)
            dd=max(dd,1-y/peak)
        check(dd,a['results'][k][c]['fixed']['calendar_dd'])
    print(c,len(rows),len(l['paths']),round(q['results'][c]['all']['total'],2))
print('OK')
