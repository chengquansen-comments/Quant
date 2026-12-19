import json,numpy as np
from pathlib import Path
from collections import Counter
base=Path('data/local/soxs_template/research')
src=base/'z3-unfilled-82_20261220'
targets=json.loads((base/'z3-size-80_20261220/plans.json').read_bytes())
def check():
 out={}
 for c,a in json.loads((src/'requests.json').read_bytes()).items():
  y=targets['plans'][c]['20'][0]
  seen={}
  rows=[]
  for u in a:
   if 'cut' not in u['bucket']:continue
   coin=u['bucket'].split('-')[0]; j=('BTC','ETH','SOL','HYPE').index(coin)
   i=u['i'];last,age=seen.get(j,(-2,0))
   age=age if last==i-1 else 0
   seen[j]=i,(age+1 if u['left'] else 0)
   rows.append(dict(i=i,day=u['day'],asset=coin,age=age,flat=not y[i][j],lower=bool(i and y[i][j]<y[i-1][j]),gap=bool(u['entry']<u['anchor']),miss=u['left']>0,remain=u['left'],notional=-u['qty']*u['anchor']))
  out[c]={}
  for label,q in [('first',[r for r in rows if not r['age']]),('retry',[r for r in rows if r['age']]),('age2',[r for r in rows if r['age']>=2]),('age3',[r for r in rows if r['age']>=3]),('flat',[r for r in rows if r['flat']]),('lower',[r for r in rows if r['lower'] and not r['flat']]),('drift',[r for r in rows if not r['lower'] and not r['flat']]),('adverse',[r for r in rows if r['gap']]),('other',[r for r in rows if not r['gap']])]:
   days=sorted(set(r['i'] for r in q))
   out[c][label]=dict(n=len(q),miss=sum(r['miss'] for r in q),starts=[targets['dates'][d] for i,d in enumerate(days) if i==0 or d-days[i-1]>5],years=dict(Counter(r['day'][:4] for r in q)),by_asset=dict(Counter(r['asset'] for r in q)))
 return out
if __name__=='__main__':
 for c,t in check().items():
  for label,q in t.items():print(c,label,q['n'],q['miss'],len(q['starts']),q['years'],q['by_asset'])

