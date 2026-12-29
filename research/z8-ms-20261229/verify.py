"""No third-party dependencies. Check the pinned evidence and recompute each displayed return."""
from pathlib import Path
import csv,math,json,hashlib,datetime
b=Path(__file__).resolve().parent
r=b/'data/local/soxs_template'
h=r/'research/z8-ms01-12_20261229'
cat=r/'backtest_catalog'/h.name
def read(p):return json.loads(p.read_bytes())
def rows(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def close(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-10),(x,y)
if not __debug__:raise RuntimeError('Do not disable assertions')
for name,digest in read(b/'manifest.json').items():assert sha(b/name)==digest,name
binding=read(cat/'MS.binding.json')
assert binding['report']==sha(h/'report.md')and binding['html']==sha(cat/'MS.html')
for folder,digest in binding['seals'].items():
 p=h/folder
 assert sha(p/'results.json')==digest
 rec=read(p/'results.json')
 assert sha(p/'protocol.json')==rec['protocol_sha256']
 for name,tag in rec['artifacts_sha256'].items():assert sha(p/name)==tag,name
 for file,tag in read(p/'protocol.json')['data_visibility']['script'].items():assert sha(b/'tools/soxs_template'/file)==tag,file
for c in ('main','stress'):
 checks=rows(h/f'02-pairs/parity-{c}.csv')
 assert len(checks)==14 and all(q['exact']=='True'and float(q['navError'])==0 for q in checks)
scores={(x['cost'],x['key'],x['phase']):x for x in rows(h/'04-audit-r2/metrics.csv')}
paths={}
for q in rows(h/'04-audit-r2/daily.csv'):
 key=q['key'];c=q['cost'];x=paths.setdefault((c,key),[('2021-05-03',1.,1.)])
 assert q['day']==x[-1][0] and q['day']<q['end']
 close(x[-1][1]*(1+sum(float(q[t])for t in ('crypto','semi','third'))),q['nav'])
 x.append((q['end'],float(q['nav']),float(q['refnav'])))
assert len(paths)==4
for (c,k),x in paths.items():
 assert len(x)==1410 and x[1091][0]=='2025-09-05' and x[-1][0]=='2026-12-10'
 for ph,i,t in [('full',0,1409),('pre',0,1091),('post',1091,1409)]:
  days=(datetime.date.fromisoformat(x[t][0])-datetime.date.fromisoformat(x[i][0])).days
  for u,label in [(1,k),(2,'01'if k=='03A' else '02')]:
   curve=[r[u]for r in x[i:t+1]];high=0.;dd=0.
   for level in curve:high=max(high,level);dd=max(dd,1-level/high)
   cagr=(curve[-1]/curve[0])**(365.25/days)-1
   z=scores[c,label,ph]
   close(cagr,z['cagr']);close(cagr/dd,z['calmar'])
for q in rows(h/'04-audit-r2/cycle.csv'):
 c,k,ref=q['cost'],q['key'],q['ref'];ph=q['phase']
 close(sum(float(q[n])for n in ('wood','fire','fade','decline')),math.log(float(scores[c,k,ph]['multiple'])/float(scores[c,ref,ph]['multiple'])))
print('Verified original seals, 28 parity records, 24 segmented indices and the cycle identities')
