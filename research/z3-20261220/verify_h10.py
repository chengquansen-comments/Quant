"""Offline verification from the handoff root. Requires Python 3.9+."""
import json,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
    manifest=read(root/'manifest.json')
    for n,h in manifest.items():
        if 'z3-downrisk' in n or 'z3_downrisk' in n or n in ('Z3-H10.md','verify_h10.py'):
            assert sha(root/n)==h,n
    base=root/'data/local/soxs_template'
    report=base/'backtest_catalog/z3-downrisk_20261223.html'
    bind=read(report.with_suffix('.binding.json'))
    assert sha(report)==bind['html']
    for n,files in bind['sources'].items():
        folder=base/'research'/n
        for name,h in files.items():assert sha(folder/name)==h
        r=read(folder/'results.json')
        assert sha(folder/'protocol.json')==r['protocol_sha256']
        for f,h in r['artifacts_sha256'].items():assert sha(folder/f)==h
        if 'csv' in r:
            assert sha(folder/'paired.csv')==r['csv']
            for k,row in r['results'].items():
                for c in ['main','stress']:
                    v=row[c]
                    assert abs(sum(read(folder/'ledger.json')['paths'][k][c]['net'])-v['cash_diff'])<1e-5
                    print(k,c,round(v['cash_diff'],2),round(v['pair3'],2))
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
                    if k.startswith(('Z3.H14','Z3.H10')):
                        assert all(p>=q-1e-9 for p,q in zip(s,u))
                        assert sum(map(abs,s))<=max(1,sum(map(abs,u)))+1e-9
                        peer=k.replace('-p50','peer-p50') if 'H14' in k else k.replace('-p50','pro-p50')
                    else:assert abs(sum(s)-sum(u))<1e-8
                if k.startswith(('Z3.H14','Z3.H10')) and peer!=k and peer in plans:
                    assert max(abs(sum(p)-sum(q)) for p,q in zip(x,plans[peer]))<1e-9
        print(n,'passed',len(b),len(plans))
if __name__=='__main__':verify()
