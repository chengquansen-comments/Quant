from pathlib import Path
import hashlib,json,csv,sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
assert __debug__
for name,h in json.loads((root/'manifest.json').read_bytes()).items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==h
with (root/'data/local/soxs_template/research/z8-hype-floor-r1_20270101/cells.csv').open(encoding='utf-8-sig')as f:rows=list(csv.DictReader(f))
assert len(rows)==44
assert len(set((v['key'],v['mode'],v['cost']) for v in rows))==44
for v in rows:
 assert v['status']=='未通过'
 assert float(v['relative'])<0 or float(v['cm_delta'])<0 or float(v['dd_delta'])>0
print('verified 44 paired results')
from tools.soxs_template.z8_hype_floor import evaluate, CELLS
data=[dict(mode=u,cost=c,n=318,first='2025-09-05',end='2026-12-10',ref='185EM',multiple=5.,refMultiple=5.,calmar=10.,refCM=10.,dd=.18,refDD=.18)for u,c in CELLS]
def judge(rows,ok=True):
    return evaluate(rows,start='2025-09-05',end='2026-12-10',count=318,reference='185EM',matched=dict(main=True,stress=ok))[0]
assert judge(data)=='通过'
assert judge(data[:-1])==judge(data+[data[0]])==judge(data,False)=='证据不足'
for i,r in enumerate(data):
    for k,v in [('dd',.1800000001),('calmar',9.999999999),('multiple',4.999999999)]:
        changed=[dict(q)for q in data];changed[i][k]=v
        assert judge(changed)=='未通过'
    for k,v in [('n',317),('first','2025-10-01'),('ref','other'),('multiple',float('nan'))]:
        changed=[dict(q)for q in data];changed[i][k]=v
        assert judge(changed)=='证据不足'
print('32 checks passed')
