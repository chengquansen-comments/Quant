from pathlib import Path
import hashlib,pickle,json,collections
p=Path('data/local/soxs_template/research/z6-v7-replay-inputs_20261220')
q=p/'schedules.pickle';assert hashlib.sha256(q.read_bytes()).hexdigest()==json.loads((p/'receipt.json').read_bytes())[q.name]
z=pickle.loads(q.read_bytes())
a,b=[z[k][1]for k in ('SOXX','SMH')]
d=sorted(set(a)&set(b))
T=collections.Counter()
for i,s in enumerate(d):
 if not '2021-10-06'<=s<'2026-12-10':continue
 p=d[i-1]
 T[a[s],b[s],a[s]>a[p],b[s]>b[p]]+=1
print('episodes',T)
print('diff',sum(n for (x,y,j,k),n in T.items()if x!=y),'rise',sum(n for (x,y,j,k),n in T.items()if j!=k))

