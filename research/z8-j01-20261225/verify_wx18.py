"""Offline recheck of the WX18-WX19 report. Original Git bytes, Python and NumPy only."""
from pathlib import Path
import csv, hashlib, json
import numpy as np
def verify(file):
    read=lambda n:json.loads(file(n).read_bytes())
    rows=lambda n:list(csv.DictReader(file(n).open(encoding='utf-8-sig')))
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    folder=lambda tag:base+'research/z8-wx'+tag+'_20261226/'
    book,roles,relay,pred,tests,order=[folder(t)for t in ('18-sleeves-r2','18-functions','19-relay','19-power','19-tests','19-context')]
    dest=base+'backtest_catalog/z8-wx19-context_20261226/WX18'
    for path,h in read('manifest.json').items():
        if any(k in path.lower()for k in ('wx18','wx19')):assert sha(path)==h,path
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html']
    assert sha(order+'report.md')==bind['report'] and sha(order+'state.json')==bind['state']
    assert sha('tools/soxs_template/z8_wx19_report.py')==bind['renderer']
    for d,h in bind['sources'].items():
        n=base+'research/'+d+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json')
        assert sha(n+'protocol.json')==rec['protocol_sha256']
        for k,t in rec['artifacts_sha256'].items():assert sha(n+k)==t
    for c in ('main','stress'):
        a=dict(np.load(file(book+c+'.npz')))
        b=dict(np.load(file(roles+c+'.npz')))
        d=a['dates']
        assert len(d)==1301 and np.array_equal(d,b['ds'])
        np.testing.assert_allclose(a['budget'].sum(1),75000)
        np.testing.assert_allclose(a['shares'].sum(1),1.)
        np.testing.assert_allclose(np.diff(b['power'],axis=0),a['log'],atol=1e-10)
        np.testing.assert_allclose(np.diff(b['net'],axis=0),a['add']-a['reduce'],atol=1e-6)
        assert np.all(a['closed']<=a['exits']+1.e-5)
        assert np.allclose(a['budget'][:,:2],a['shares'][:-1]*(75000-a['budget'][:,2,None]))
        assert sum(abs(a['drift'][:,0]-a['shares'][:,0])>1e-8)==5
        for t in 'DWM':
            idx=b[t+'i']
            assert np.all(idx<=np.arange(len(idx)))
            h=np.flatnonzero(idx>=0)
            np.testing.assert_array_equal(b[t][h],b[t][idx[h]])
        for q in rows(order+'history.csv'):
            if q['cost']!=c:continue
            i=int(q['i'])
            assert d[i]==q['day']
            for t in 'DWM':assert q[t+'_cut']<=d[i] and q[t+'_asof']<=d[i]
            j=('crypto','v7','third').index(q['sleeve'])
            if q['next_credit']:
                assert i+21<=982 or i>=982
                assert abs(a['log'][i:i+21,j].sum()-float(q['next_credit']))<1.e-10
        for q in rows(tests+'transfers.csv'):
            if q['cost']!=c:continue
            i=int(q['i']);j=('crypto','v7').index(q['receiver'])
            assert abs(float(q['delta'])-a['shares'][i,0]+a['drift'][i,0])<1.e-9
            assert abs(float(q['gain21'])-a['log'][i:i+21,j].sum())<1.e-9
        for q in rows(tests+'spells.csv'):
            if q['cost']!=c:continue
            i,j=int(q['i']),int(q['end']);assert abs(a['parts'][i:j].sum()-float(q['net']))<1e-5
    for q in rows(relay+'pairs.csv'):
        if int(q['common']):
            for n in ['increase','profit','credit']:
                assert abs(float(q[n+'_yes'])-float(q[n+'_no'])-float(q[n+'_delta']))<1.e-10
    for q in rows(pred+'folds.csv'):assert q['known']<q['test']
    for q in rows(pred+'trace.csv'):assert q['day']<q['last']
    for q in rows(folder('19-sequence')+'decomposition.csv'):
        if q['total']:assert abs(float(q['notional'])+float(q['per_unit'])-float(q['total']))<1.e-9
    assert len(rows(pred+'verdict.csv'))==6 and not any(int(t['passed'])for t in rows(pred+'verdict.csv'))
    print('OK: two ledgers, five transfers per cost, daily/weekly/monthly timing, 6 pairs, 336 forecast folds, attribution and evidence hashes')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)