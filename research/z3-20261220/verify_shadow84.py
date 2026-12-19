"""Verify published hashes and summary counts without exchange access."""
from pathlib import Path
import json,hashlib
folder=Path(__file__).resolve().parent
root=folder if (folder/'data/local/soxs_template').exists() else Path.cwd()
base=root/'data/local/soxs_template'
reg=base/'research_champions'
def get(f):return json.loads(f.read_bytes())
def check(f,h):
    if hashlib.sha256(f.read_bytes()).hexdigest()!=h:raise ValueError(f)
point=get(reg/'active_z3_shadow.json')
check(reg/point['record'],point['sha256'])
rec=get(reg/point['record'])
if rec['orders_enabled'] or rec['auto_promote'] or not rec['read_only'] or rec['validation']['qualified']:raise ValueError('status')
for name,h in rec['evidence'].items():check(root/name,h)
for study in ('z3-insurance-91_20261220','z3-execution-calibration-93_20261220'):
    r=base/'research'/study;meta=get(r/'results.json')
    for k,v in dict(meta['artifacts_sha256'],**{'protocol.json':meta['protocol_sha256']}).items():check(r/k,v)
    if 'insurance' in study:
        for c,t in meta['results'][rec['strategy']]['historical'].items():
            v=t['0.05']
            if v['wins']!=sum(s>1e-10 for s in v['log_diff']):raise ValueError(c)
            print(c,v['wins'],v['events'],round(v['improvement']*100,2))
    else:
        for c,t in meta['results']['groups']['ALL'].items():
            if t['predicted']+t['miss']-t['false']!=t['actual']:raise ValueError(c)
            print(c,t['n'],t['actual'],t['predicted'])
print(rec['strategy'],rec['status'])
