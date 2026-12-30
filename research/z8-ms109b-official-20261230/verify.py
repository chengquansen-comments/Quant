"""Offline evidence and registration check; no account dependencies."""
from pathlib import Path
import hashlib,json
if not __debug__:raise ValueError('Enable assertions')
home=Path(__file__).resolve().parent
data=home/'data/local/soxs_template/research_champions'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
for k,h in read(home/'manifest.json').items():assert sha(home/k)==h
p=read(data/'active_ms109b.json');r=read(data/p['record'])
assert sha(data/p['record'])==p['sha256']
for a in (p,r):
 assert a['strategy']=='Z8.MS109b@0.1.0' and a['status']=='USER_DESIGNATED_OFFICIAL_READ_ONLY'
 assert a['read_only'] and not a['orders_enabled'] and not a['auto_promote']
assert not p['qualified'] and not r['validation']['qualified'] and not r['validation']['passed']
assert not r['scope']['default_review'] and not r['scope']['production_instance']
assert r['parameters']['spec']['ceiling']==.975
q=data/'ms109b-v0.1.0'/'parity.json'
assert r['evidence']['proof']==sha(q) and read(q)['history_only']
parts=read(q)['parity']
assert {a['cost']for a in parts}=={'main','stress'}and len(parts)==2
for x in parts:
 assert x['n']==1409 and len(x['paths'])==7
 for v in x['paths']:assert v['n']==(94 if v['case']=='native'else 1300)
for name,h in r['evidence']['code'].items():
 f=home/'tools/soxs_template'/name
 if f.exists():assert sha(f)==h
assert all(float(v)>1 for v in r['validation']['normal_stress'].values())
print('Verified MS109b read-only identity, hashes, controls and 14 path receipts.')
