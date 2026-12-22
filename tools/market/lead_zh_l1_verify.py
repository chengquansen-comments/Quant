"""L1 offline audit. No credentials or network needed."""
import hashlib,json
from pathlib import Path
from statistics import mean,median
from datetime import datetime,timedelta
from math import isclose

ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'data/local/lead_zh_20261223/l1'
def read(name):
    return json.loads((D/name).read_bytes())


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def check():
    p,r,l=[read(n+'.json') for n in ('protocol','results','ledger')]
    assert sha(D/'protocol.json')==r['protocol_sha256']
    assert sha(D/'ledger.json')==r['artifacts_sha256']['ledger.json']
    for n,h in p['code_sha256'].items():
        assert sha(Path(__file__).with_name(n))==h
    for period in ('recent','earlier','case'):
        rows=l[period] if period!='case' else [l[period]]
        last=None
        for v in rows:
            sig,decision,oi=map(datetime.fromisoformat,(v['signal'],v['decision'],v['oi_at']))
            assert oi+timedelta(minutes=5)==decision
            assert sig+timedelta(minutes=v['minutes'])==decision
            assert 5<=v['minutes']<=40
            assert last is None or sig-last>=timedelta(minutes=90)
            last=sig
            assert sum(y is not None for y in v['other'])==v['coverage']
            assert sum(x>0 for x in v['breakout'])>=2 and max(v['since'])>=0
            bits=[min(v['buy'])>=.55,mean(v['oi'])>0,v['beat']>=4,min(v['since'])>=0,v['compression']<1]
            assert all(a==v['flags'][name] for a,name in zip(bits,('buy','oi','breadth','hold','compress')))
            if period=='case':
                assert sum(bits)==v['score_range'][0]
                continue
            assert sum(bits)==v['score'] and v['rules']['score3']==(v['score']>=3)
            assert v['coverage']==8
            for trade in v['outcomes'].values():
                for q in (10,30):
                    net=trade['gross']-trade['funding']-(2+trade['gross'])*q/10000
                    assert isclose(net,trade['net'+str(q)],abs_tol=1e-10)
                assert sum(u for t,u in trade['exit'])==1
        if period=='case':
            continue
        assert len(rows)==r[period]['confirmed']
        for rule,s in r[period]['stats'].items():
            group=[t for t in rows if t['rules'][rule]]
            assert len(group)==s['n'] and len(set(v['signal'][:10] for v in group))==s['days']
            kind={'score3strong':'strong','score3exit':'exit'}.get(rule,'basket')
            for c in ('net10','net30','gross'):
                for offset,lab in [(1,c),(5,'delay_'+c)]:
                    arr=[v['outcomes'][kind+str(offset)][c] for v in group]
                    assert len(arr)==s[lab]['n']
                    if arr:
                        assert abs(mean(arr)-s[lab]['mean'])<1e-10
                        assert abs(mean(x>0 for x in arr)-s[lab]['win'])<1e-10
        print(period,len(rows),len(r[period]['stats']),'verified')
    return p,r,l


if __name__=='__main__':
    check()
    for file,h in read('binding.json').items():
        assert sha(D/file)==h
    print('bindings OK')
