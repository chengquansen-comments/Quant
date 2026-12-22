"""Offline verification from the handoff root. Requires Python 3.9+."""
import json,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
    manifest=read(root/'manifest.json')
    for n,h in manifest.items():
        if any(q in n for q in ('z3-quality','z3_quality','z3-expansion','z3_expansion')) or n in ('Z3-H24.md','verify_h24.py'):
            assert sha(root/n)==h,n
    base=root/'data/local/soxs_template'
    report=base/'backtest_catalog/z3-quality_20261223.html'
    bind=read(report.with_suffix('.binding.json'))
    assert sha(report)==bind['html']
    for n,files in bind['sources'].items():
        folder=base/'research'/n
        for name,h in files.items():assert sha(folder/name)==h
        r=read(folder/'results.json')
        assert sha(folder/'protocol.json')==r['protocol_sha256']
        for f,h in r['artifacts_sha256'].items():assert sha(folder/f)==h
        if 'attribution' in r:
            vals=read(folder/'ledger.json')['paths']
            for t,rows in r['attribution'].items():
                for k,row in rows.items():
                    assert abs(sum(map(sum,vals[t][k]))-row['up']-row['down'])<1e-5
            continue
        assert sha(folder/'target.json')==r['targets']
        t=read(folder/'target.json')
        ledger=read(folder/'ledger.json')
        assert len(ledger['dates'])==1309 and ledger['dates'][-1]=='2026-12-22'
        for c,plans in t.items():
            b=plans['Z3.73-20@0.1.0']
            for k,x in plans.items():
                v=ledger['paths'][k][c]['nav']
                assert len(v)==len(x)==len(b)==1309
                assert abs(75000*sum(y/x-1 for x,y in zip(v,v[1:]))-r['results'][k][c]['fixed']['pnl'])<1e-5
                for s,u in zip(x,b):
                    assert s[0]==u[0] and s[4:]==u[4:]
                    assert all(p==0 or q!=0 for p,q in zip(s,u))
                    assert sum(s)<=sum(u)+1e-9
                    if k.startswith(('Z3.H15','Z3.H16')):assert abs(sum(s)-sum(u))<1e-9
                peer=k.replace('H18','H17').replace('H19','H17').replace('H23','H22')
                if peer!=k:assert max(abs(sum(p)-sum(q)) for p,q in zip(x,plans[peer]))<1e-9
        print(n,'verified',len(plans))
if __name__=='__main__':verify()
