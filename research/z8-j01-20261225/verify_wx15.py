"""Offline recheck of the WX15-WX17 report. Original Git bytes, Python and NumPy only."""
from pathlib import Path
import csv, hashlib, json
import numpy as np
def verify(file):
    read=lambda n:json.loads(file(n).read_bytes())
    rows=lambda n:list(csv.DictReader(file(n).open(encoding='utf-8-sig')))
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    folder=lambda tag:base+'research/z8-wx'+tag+'_20261226/'
    cyc,pot,flow,ev,order=[folder(t)for t in ('15-cycles','16-potential','17-flow-r2','17-test','17-order')]
    dest=base+'backtest_catalog/z8-wx17-order_20261226/WX15'
    for path,h in read('manifest.json').items():
        if any(k in path.lower()for k in ('wx15','wx16','wx17')):assert sha(path)==h,path
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html']
    assert sha(order+'report.md')==bind['report'] and sha(order+'state.json')==bind['state']
    assert sha('tools/soxs_template/z8_wx17_report.py')==bind['renderer']
    for d,h in bind['sources'].items():
        n=base+'research/'+d+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json')
        assert sha(n+'protocol.json')==rec['protocol_sha256']
        for k,t in rec['artifacts_sha256'].items():assert sha(n+k)==t
    Z=dict(np.load(file(cyc+'states.npz')));ds=Z['ds'];assert len(ds)==1301
    for m in ['crypto','semi','mix','three']:
        for t in 'DWM':assert np.all(Z[m+t+'cut']<=ds)
    for r in rows(cyc+'turns.csv'):assert r['pivot']<=r['close']<=r['day']
    for r in rows(cyc+'cycles.csv'):
        l,h,s=[int(r[n])for n in ['l','r','s']]
        assert l<h<s and ds[l]==r['start'] and ds[h]==r['top']and ds[s]==r['end']
        x=Z[r['market']+'D']
        np.testing.assert_allclose(np.expm1([x[h]-x[l],x[s]-x[h],x[s]-x[l]]),[float(r[n])for n in ['confirmed_up','confirmed_down','ret']])
    for q in rows(pot+'folds.csv'):assert q['visible']<q['start']
    for q in rows(pot+'estimates.csv'):
        if q['truth']=='1':
            i=int(q['i']);x=Z[q['market']+'D'];f=np.expm1(x[i:i+22]-x[i])
            assert i+21<=982 or i>=982
            np.testing.assert_allclose([max(f),-min(f),f[-1]],[float(q[n])for n in ['up','down','ret']],atol=1.e-10)
    stamp=rows(flow+'daily.csv');book=rows(flow+'cycle_book.csv');seq=rows(flow+'order_trials.csv')
    for c in ('main','stress'):
        v=[r for r in stamp if r['cost']==c];nav=np.r_[1.,[float(r['NAV'])for r in v]]
        assert np.array_equal([r['day']for r in v],ds[1:])
        pnl=np.array([[float(q[k])for k in ['crypto','semi','third']]for q in v])
        np.testing.assert_allclose(np.diff(np.log(nav)),pnl.sum(1),atol=1.e-10)
        for r in book:
            if r['cost']!=c:continue
            l,h=int(r['l']),int(r['s'])
            np.testing.assert_allclose(nav[h]/nav[l]-1,float(r['book_return']),atol=1.e-10)
            np.testing.assert_allclose([float(r[t])for t in ('crypto','semi','third')],pnl[l:h].sum(0),atol=1.e-10)
        names=dict(zip('水木火土金',['water','wood','fire','earth','metal']))
        dates={s:i for i,s in enumerate(ds)}
        def steps(l,h,text):
            j=0
            for i in range(l,h):
                if i and v[i-1][names[text[j]]]=='1':j+=1
                if j==6:break
            return j
        for r in seq:
            if r['cost']==c:assert steps(dates[r['start']],dates[r['end']],r['seq'])==int(r['steps'])
        for r in rows(ev+'fixed.csv'):
            if r['cost']!=c:continue
            l,i,h=[dates[r[n]]for n in ('signal','known','end')]
            assert i-l==21 and h-i==int(r['h'])
            assert steps(l+1,i+1,'水木火土金水')==int(r['count'])
            np.testing.assert_allclose([nav[i]/nav[l]-1,nav[h]/nav[i]-1],[float(r[n])for n in ('at','after')],atol=1.e-10)
    print('OK: as-of dates, directional changes, folds, future ranges,',len(book),'cycle books and',len(seq),'order paths')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)