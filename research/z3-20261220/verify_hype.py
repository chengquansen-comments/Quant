"""Offline consistency checks for allocation overlays. Python 3.10+."""
from pathlib import Path
import json,hashlib,math
folder=Path(__file__).resolve().parent
root=(folder if (folder/'data/local/soxs_template').exists() else Path.cwd())/'data/local/soxs_template/research'
def check(a,b):
    if not math.isclose(a,b,abs_tol=1e-7,rel_tol=1e-10):raise ValueError((a,b))
def read(f):return json.loads(f.read_bytes())
for part in ['strength','hype-isolation','hype-episodes']:
    f=root/('z3-'+part+'_20261222')
    result=read(f/'results.json')
    hashes=dict(result['artifacts_sha256'],**{'protocol.json':result['protocol_sha256']})
    if part=='hype-episodes':hashes['daily.csv']=result['detail']
    else:hashes['target.json']=result['targets']
    for name,h in hashes.items():
        if hashlib.sha256((f/name).read_bytes()).hexdigest()!=h:raise ValueError(name)
    if part=='hype-episodes':continue
    ledger=read(f/'ledger.json')
    for c,targets in read(f/'target.json').items():
        parent=targets['Z3.73-20@0.1.0']
        for k,v in targets.items():
            assert len(v)==len(parent)==len(ledger['dates'])
            for row,base in zip(v,parent):
                assert row[0]==base[0] and row[4:]==base[4:]
                check(sum(row[1:4]),sum(base[1:4]))
                assert all(a==0 for a,b in zip(row,base) if b==0)
                if part=='hype-isolation':check(row[1]*base[2],row[2]*base[1])
            y=ledger['paths'][k][c]['nav']
            check(75000*sum(b/a-1 for a,b in zip(y,y[1:])),result['results'][k][c]['fixed']['pnl'])
    print(part,len(result['results']),'paired paths verified')
print('OK')
