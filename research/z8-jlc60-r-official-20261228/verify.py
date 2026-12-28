"""Python 3 stdlib verification, run beside README.md in the pinned delivery."""
from pathlib import Path
import csv
import hashlib
import json
import math

base=Path(__file__).resolve().parent
reg=base/'data/local/soxs_template/research_champions'
bundle=reg/'jlc60-r-v0.1.0'
def get(f):return json.loads(f.read_bytes())
def check(p,h):
    if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=h:
        raise ValueError(p.name)

if not __debug__:raise ValueError('Run without -O')
for file,h in get(base/'manifest.json').items():check(base/file,h)
p=get(reg/'active_jlc60_r.json')
check(reg/p['record'],p['sha256'])
r=get(reg/p['record'])
assert r['strategy']==p['strategy']=='Z8.JLC60-R@0.1.0'
assert all(a['read_only'] and not a['orders_enabled'] and not a['auto_promote'] for a in [r,p])
assert r['parameters']['spec']==['same','cool','ends','face']
assert not p['qualified'] and not r['validation']['passed']
check(bundle/'history.json',r['evidence']['history'])
history=get(bundle/'history.json')
for file,h in {**history['reports'],**r['evidence']['inputs']}.items():check(bundle/file,h)
for f in (base/'tools/soxs_template').glob('z8_jlc60r_*.py'):
    check(f,r['evidence']['code'][f.name])
for c in ('main','stress'):
    proof=get(bundle/(c+'-proof.json'))
    inp=get(bundle/(c+'-inputs.json'))
    assert proof['strategy']==inp['strategy']==r['strategy'] and inp['simulation_only']
    assert len(proof['paths'])==7 and len(inp['frames'])==1300
    assert inp['source']==next(t['sha256'] for t in proof['paths'] if t['case']=='normal')
    for t in proof['paths']:
        assert t['cost']==c and t['n']==(94 if t['case']=='native' else 1300)
    tables=[]
    for part in ('crypto','v7','third'):
        with (bundle/f'{c}-{part}.csv').open(encoding='utf-8-sig',newline='')as f:
            tables.append(list(csv.DictReader(f)))
    assert all(len(t)==1300 for t in tables)
    nav=1.
    for i,triple in enumerate(zip(*tables)):
        a=triple[0]
        frame=inp['frames'][i]
        assert all(t['decision']==a['decision']==frame['day'] and t['settlement']==a['settlement']
                   and t['cost']==c and t['strategy']==p['strategy'] for t in triple)
        assert sum(frame['third'])<=frame['third_limit']+1.e-9<=frame['reserve']+2.e-9
        pnl=sum(float(x['net_usdt'])for x in triple)
        assert math.isclose(pnl,float(a['portfolio_net_usdt']),abs_tol=1.e-7)
        nav*=1+pnl/75000
        assert math.isclose(nav,float(a['portfolio_index']),rel_tol=1.e-8)
    print(c,len(tables[0]),round(nav,5))
print('OK',r['strategy'],'read-only, 14 paths, 2600 periods')
