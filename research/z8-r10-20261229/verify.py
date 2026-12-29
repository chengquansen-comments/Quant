"""Offline verification using only the Python standard library, run with python -B verify.py."""
from pathlib import Path
import csv, json, math, hashlib, datetime, collections
base=Path(__file__).resolve().parent
root=base/'data/local/soxs_template'
study=root/'research'
a=study/'z8-r10-audit_20261229'
cat=root/'backtest_catalog'/a.name
def load(x):return json.loads(x.read_bytes())
def sha(x):return hashlib.sha256(x.read_bytes()).hexdigest()
def read(n):
    with (a/(n+'.csv')).open(encoding='utf-8-sig')as f:yield from csv.DictReader(f)
def near(a,b):assert math.isclose(a,b,rel_tol=1.e-9,abs_tol=1.e-10),(a,b)
if not __debug__:raise RuntimeError('Enable assertions')
for f,h in load(base/'manifest.json').items():assert sha(base/f)==h,f
b=load(cat/'R10.binding.json')
for file,field in [(a/'report.md','report'),(cat/'R10.html','html'),(cat/'attribution.json','attribution')]:assert sha(file)==b[field]
for f,h in b['seals'].items():
    d=study/f
    assert sha(d/'results.json')==h
    r=load(d/'results.json')
    assert sha(d/'protocol.json')==r['protocol_sha256']
    for name,digest in r['artifacts_sha256'].items():assert sha(d/name)==digest,name
assert sha(study/'z8-r10-book_20261229/failed_run.json')==b['failed']
stats={(r['key'],r['cost']):r for r in read('metrics')if r['window']=='all'}
paths={}
for r in read('ledger'):
    k,c=r['key'],r['cost'];nav,peak,worst,day,n=paths.get((k,c),(1.,1.,0.,'2016-12-09',0))
    assert day==r['decision'] and r['settlement']>day
    ret=sum(float(r[j])for j in ['crypto','v7','third'])
    near(ret,float(r['net']));nav*=1+ret;near(nav,float(r['index']))
    peak=max(nav,peak);worst=max(worst,1-nav/peak)
    paths[k,c]=nav,peak,worst,r['settlement'],n+1
assert len(paths)==10
for key,(nav,peak,worst,day,n)in paths.items():
    assert n==2513 and day=='2026-12-10'
    s=stats[key];near(nav,float(s['multiple']));near(worst,float(s['commonDD']))
    days=(datetime.date.fromisoformat(day)-datetime.date(2016,12,9)).days
    ann=nav**(365.25/days)-1
    near(ann,float(s['cagr']));near(ann/worst,float(s['calmar']))
cnt=collections.Counter()
for x in read('checks'):
    if x['day']<'2021':
        assert all(float(x[k])==0 for k in ('BTC','SOL','HYPE'))
        cnt[x['cost']]+=1
assert cnt=={'main':1022,'stress':1022}
for x in load(cat/'attribution.json'):
    near(-(sum(x['crypto'])+x['semi']+x['third']),x['drawdown'])
    near(x['drawdown'],float(stats['R',x['cost']]['dd']))
print('R10 verified: 10 ledgers, 2513 returns each, 2044 ETH-only checks, 2 drawdown attributions')
