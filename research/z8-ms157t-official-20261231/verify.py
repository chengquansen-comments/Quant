"""Check the public registration and read-only flags offline."""
import json,hashlib
from pathlib import Path
top=Path(__file__).resolve().parent
read=lambda path:json.loads(path.read_bytes())
sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
if not __debug__:raise ValueError('请启用断言')
for name,digest in read(top/'manifest.json').items():
 assert sha(top/name)==digest,name
base=top/'data/local/soxs_template/research_champions'
a=read(base/'active_ms157t.json')
p=base/a['record']
r=read(p)
assert a['sha256']==sha(p)
for v in [a,r]:
 assert v['strategy']=='Z8.MS157T@0.1.0' and v['status']=='USER_DESIGNATED_OFFICIAL_READ_ONLY'
 assert v['read_only'] and not v['orders_enabled'] and not v['auto_promote']
assert not a['qualified'] and not r['validation']['qualified'] and not r['scope']['default_review']
assert r['parameters']['scale']==1.075 and r['parameters']['series']=='raw'
q=base/'ms157t-v0.1.0/parity.json'
assert sha(q)==r['evidence']['parity']
assert [v['cost'] for v in read(q)['parity']]==['main','stress']
for item in read(q)['parity']:
 assert item['n']==1409 and item['changed']==42 and item['decisions']==1300
for path in (top/'tools/soxs_template').glob('z8_ms157t_*.py'):
 assert sha(path)==r['evidence']['code'][path.name]
print('MS157T OK',sha(p))
