"""Portable official designation verifier. Does not connect to accounts."""
import hashlib,json
from pathlib import Path
here=Path(__file__).resolve().parent
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def read(f):return json.loads(f.read_bytes())
if not __debug__:raise RuntimeError('请打开断言')
for n,h in read(here/'manifest.json').items():assert sha(here/n)==h,n
reg=here/'data/local/soxs_template/research_champions'
pt=read(reg/'active_ms185em.json')
r=reg/pt['record'];a=read(r);p=reg/'ms185em-v0.1.0/parity.json'
assert pt['sha256']==sha(r)=='3f469be15e39657cd4f83e5ba0383cd25bfd5bd0efa20b42e38876f7e5942dcc'
assert a['strategy']==pt['strategy']==read(p)['strategy']=='Z8.MS185EM@0.1.0'
assert a['parameters']['series']=='raw'and a['parameters']['scale']==1.075 and a['cost']=='main'
assert pt['status']==a['status']=='USER_DESIGNATED_OFFICIAL_READ_ONLY'
for v in (pt,a):
 assert v['read_only']and not v['orders_enabled']and not v['auto_promote']
assert not pt['qualified'] and not a['validation']['qualified']and not any(a['scope'][i]for i in ['default_review','production_instance','account_takeover'])
assert a['validation']['counts']=={'通过':36,'未通过':22,'证据不足':5}
assert a['evidence']['parity']==sha(p)
for file in (here/'tools/soxs_template').glob('z8_ms185em_*.py'):
 assert a['evidence']['code'][file.name]==sha(file)
assert [q['cost']for q in read(p)['parity']]==['main','stress']
for q in read(p)['parity']:
 assert [q[k]for k in ['n','decisions','minutes','fields','minute_fields','scale']]==[1409,1300,2723100,34,22,1.075]
print('Verified',a['strategy'],a['status'],'orders_enabled',a['orders_enabled'])
