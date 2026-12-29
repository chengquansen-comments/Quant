"""Python 3.10+ standard-library checks of the public historical package."""
from pathlib import Path
import hashlib,csv,json,math,datetime
base=Path(__file__).resolve().parent
root=base/'data/local/soxs_template'
h=root/'research/z8-mx01-20_20261229'
cat=root/'backtest_catalog'/h.name
def obj(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(n):
    with (h/'07-review'/(n+'.csv')).open(encoding='utf-8-sig') as f:yield from csv.DictReader(f)
def eq(a,b):assert math.isclose(a,b,rel_tol=1.e-8,abs_tol=1.e-10),(a,b)
if not __debug__:raise RuntimeError('Do not disable assertions')
for k,v in obj(base/'manifest.json').items():assert sha(base/k)==v,k
binding=obj(cat/'MX.binding.json')
for f,v in binding['seals'].items():
    folder=h/f
    assert sha(folder/'results.json')==v
    r=obj(folder/'results.json')
    assert r['protocol_sha256']==sha(folder/'protocol.json')
    for a,x in r['artifacts_sha256'].items():assert sha(folder/a)==x,(a,x)
    for a,x in obj(folder/'protocol.json')['data_visibility']['code'].items():
        if a.startswith('z8_mx_'):assert sha(base/'tools/soxs_template'/a)==x,a
assert sha(h/'report.md')==binding['report'] and sha(cat/'MX.html')==binding['html']
assert sha(h/'03-replay/failed_run.json')==binding['failed']
metrics={(q['key'],q['cost'],q['phase']):q for q in rows('metrics')if q['ref']=='R'}
paths={}
for a in rows('daily'):
    w=paths.setdefault((a['key'],a['cost']),[('2021-05-03',1.)])
    assert w[-1][0]==a['day']<a['end']
    ret=sum(float(a[s])for s in ['crypto','v7','third'])
    eq(ret,float(a['net']))
    eq(w[-1][1]*(1+ret),float(a['index']))
    w.append((a['end'],float(a['index'])))
assert len(paths)==16
for (k,c),w in paths.items():
    assert len(w)==1410 and w[109][0]=='2021-10-06' and w[1091][0]=='2025-09-05' and w[-1][0]=='2026-12-10'
    for name,l,r in [('full',0,1409),('pre',0,1091),('post',1091,1409)]:
        curve=w[l:r+1]
        t=metrics[k,c,name]
        high=0;dd=0
        for _,x in curve:
            high=max(high,x)
            dd=max(dd,1-x/high)
        dur=(datetime.date.fromisoformat(w[r][0])-datetime.date.fromisoformat(w[l][0])).days
        mult=w[r][1]/w[l][1];growth=mult**(365.25/dur)-1
        eq(mult,float(t['multiple']));eq(growth,float(t['cagr']));eq(growth/dd,float(t['calmar']))
for t in rows('shapley'):eq(sum(float(t[k])for k in ('crypto','semi','third')),float(t['total']))
print('OK: sealed files, 16 portfolio paths, 48 paired windows and contribution identities')
