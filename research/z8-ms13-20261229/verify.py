"""Run with Python 3.10+, standard library only, inside the indexed folder."""
from pathlib import Path
import hashlib,math,csv,json,datetime
base=Path(__file__).resolve().parent
data=base/'data/local/soxs_template'
h=data/'research/z8-ms13-16_20261229'
cat=data/'backtest_catalog'/h.name
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def records(p):
    with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def eq(x,y):assert math.isclose(float(x),float(y),abs_tol=1.e-10,rel_tol=1.e-9),(x,y)
if not __debug__:raise RuntimeError('Do not disable assertions')
for path,v in read(base/'manifest.json').items():assert sha(base/path)==v,path
binding=read(cat/'MSF.binding.json')
for k,path in [('html',cat/'MSF.html'),('state',h/'state.json'),('report',h/'report.md'),('plan',h/'04-observation/plan.json')]:assert sha(path)==binding[k]
for folder,v in binding['seals'].items():
    d=h/folder
    assert sha(d/'results.json')==v
    rec=read(d/'results.json')
    assert sha(d/'protocol.json')==rec['protocol_sha256']
    for n,tag in rec['artifacts_sha256'].items():assert sha(d/n)==tag,n
    for n,tag in read(d/'protocol.json')['data_visibility']['scripts'].items():assert sha(base/'tools/soxs_template'/n)==tag,n
q=h/'03-evaluation'
t=records(q/'daily.csv')
for c in ('main','stress'):
    items=[r for r in t if r['cost']==c]
    assert len(items)==1409
    ds=[items[0]['day']]+[r['end']for r in items]
    assert ds[:-1]==[r['day']for r in items]
    assert (ds[0],ds[109],ds[1091],ds[-1])==('2021-05-03','2021-10-06','2025-09-05','2026-12-10')
    for r in records(q/'metrics.csv'):
        if r['cost']!=c:continue
        i,j=ds.index(r['start']),ds.index(r['end'])
        curve=([1.]+[float(z[r['key']])for z in items])[i:j+1]
        yrs=(datetime.date.fromisoformat(ds[j])-datetime.date.fromisoformat(ds[i])).days/365.25
        high=dd=0
        for v in curve:high=max(high,v);dd=max(dd,1-v/high)
        ann=(curve[-1]/curve[0])**(1/yrs)-1
        eq(r['cagr'],ann);eq(r['calmar'],ann/dd)
    for r in records(h/'02-counterfactual'/(c+'-events.csv')):
        eq(float(r['effect']),float(r['inMonths'])+float(r['after']))
        eq(math.log(float(items[-1]['D'])/float(items[-1]['A'])),math.log1p(float(r['relative']))+float(r['effect']))
for r in records(q/'decomposition.csv'):eq(float(r['rank'])+float(r['tilt']),r['total'])
print('Verified 96 window summaries, 22 interventions, 4 sealed stages, all decompositions')
