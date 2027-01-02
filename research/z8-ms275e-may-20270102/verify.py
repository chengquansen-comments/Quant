"""Check the sealed May extension independently, with standard Python and NumPy only."""
from pathlib import Path
import json,hashlib,sys,csv,io,zipfile
import numpy as np
from datetime import date
here=Path(__file__).resolve().parent
base=Path.cwd() if '--workspace'in sys.argv else here
if not __debug__:raise RuntimeError('须保留断言')
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def table(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def eq(x,y,atol=1.e-10):np.testing.assert_allclose(x,y,atol=atol,rtol=1.e-10)
def run():
 manifest=read(here/'manifest.json')
 for file,h in manifest.items():
    assert sha((here if '/' not in file else base)/file)==h,file
 main=base/'data/local/soxs_template'
 H=main/'research/z8-ms275e-may_20270102'
 cache=main/'candidate_perp_inputs/ms275e-may-um'
 C=main/'backtest_catalog'/H.name
 a=H/'00-data';d=H/'05-review'
 report=read(C/'MS275E-May.binding.json')
 for k,f in [('code',base/'tools/soxs_template/z8_may_report.py'),('report',H/'report.md'),('html',C/'MS275E-May.html'),('state',H/'state.json')]:assert report[k]==sha(f)
 for p,x in report['seals'].items():
    path=H/p
    assert sha(path/'results.json')==x
    res=read(path/'results.json')
    assert sha(path/'protocol.json')==res['protocol_sha256']
    for f,h in res['artifacts_sha256'].items():assert sha(path/f)==h
    for f,h in read(path/'protocol.json').get('data_visibility',{}).get('code',{}).items():assert sha(base/'tools/soxs_template'/f)==h
    assert not res['results']['orders_enabled']
 assert len(read(a/'archives.json'))==63 and len(read(a/'days.json'))==10
 for path,sub in [('archives.json',cache),('days.json',cache/'daily')]:
    for item in read(a/path):
        f=sub/item['rel'];assert sha(f)==item['sha256']==Path(str(f)+'.CHECKSUM').read_text().split()[0].lower()
 for r in table(a/'coverage.csv'):
    assert sha(cache/'rates-api'/(r['asset']+'.json'))==r['api']
    assert (int(r['minutes']),int(r['funding']),int(r['october']))==(224640,468,93)
 assert len(table(a/'funding.csv'))==1404
 mm=dict(np.load(a/'market.npz'));market=mm['bars'];start=mm['origin'].item()+4320*60000
 assert market.shape==(228960,3,6)
 metrics=table(d/'metrics.csv')
 for c in ('main','stress'):
    p=H/('03a-carry-'+c);ref=H/('04a-python-'+c)
    x=dict(np.load(p/'portfolio.npz'));y=dict(np.load(ref/'python.npz'))
    for k in ('goal','core','inventory','rights','mix','sales','transfer'):eq(x[k],y[k],1.e-9)
    np.testing.assert_array_equal(x['fills'],y['fills'])
    assert len(x['goal'])==1409 and not x['goal'][:1091,3].any()
    assert int(sum(np.load(p/'pressure.npz')['minutes']))==2947740
    nav=np.asarray([float(m['Nav'])for m in table(p/'account.csv')])
    assert len(nav)==2048
    eq(nav,y['cal'])
    dates=read(p/'days.json')
    assert [dates[i]for i in [0,109,1091,1409]]==['2021-05-03','2021-10-06','2025-09-05','2026-12-10']
    ix=[(date.fromisoformat(t)-date(2021,5,3)).days for t in dates]
    eq(nav[ix],x['nav'])
    for r in metrics:
        if r['cost']!=c or r['key']!='carry':continue
        l,h=dates.index(r['first']),dates.index(r['last'])
        cal=nav[ix[l]:ix[h]+1];daily=nav[ix[l:h+1]]
        ann=(cal[-1]/cal[0])**(365.25/(len(cal)-1))-1
        eq(ann,float(r['cagr']))
        eq(max(1-cal/np.maximum.accumulate(cal)),float(r['dd']))
        eq(ann/max(1-daily/np.maximum.accumulate(daily)),float(r['calmar']))
    fills=x['fills'][x['fills'][:,0]<224640]
    fee=.001 if c=='main' else .003
    q=read(p/'opening.json')
    lot=np.array([.001,.001,1.])
    pos=np.trunc(np.array(q['seed'][:3])*75000/market[4320,:,0]/lot)*lot
    delta=np.zeros((224640,3))
    for minute,j,qty,price in fills:
        j=int(j);t=int(minute)
        v=market[t+4319,j];assert v[1]<price if qty>0 else v[2]>price
        delta[t,j]+=qty
    held=pos+delta.cumsum(0)
    eq(held[-1],x['inventory'][155,:3],1.e-8)
    paid=(held*mm['funds'][4320:]).sum()
    cash=sum(float(g['Funding'])for g in table(p/'account.csv')[1:157])
    eq(paid,cash,1.e-6)
    eq(np.sum(np.abs(fills[:,2]*fills[:,3]))*fee,sum(float(g['Fees'])for g in table(p/'account.csv')[1:157]),1.e-6)
    print(c,len(fills),round(paid,6),nav[156],nav[-1])
 print('OK',len(manifest),'artifacts',len(report['seals']),'sealed stages')
if __name__=='__main__':run()