"""Local integrity and arithmetic tests, without market data or live credentials."""
from pathlib import Path
import hashlib,json,csv,numpy as np
def verify(file):
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    read=lambda n:json.loads(file(n).read_bytes())
    rows=lambda n:list(csv.DictReader(file(n).open(encoding='utf-8-sig')))
    prefix='data/local/soxs_template/'
    src=lambda n:prefix+'research/z8-j'+n+'_20261225/'
    cat=prefix+'backtest_catalog/z8-j34-36-audit-r2_20261225/J36'
    ref=read(cat+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(s in n for s in ['z8-j32','z8-j33','z8-j34','z8_j32','z8_j33','z8_j34','z8_j36','Z8-J36','verify_j36']):assert sha(n)==h,n
    assert ref['html']==sha(cat+'.html') and ref['renderer']==sha('tools/soxs_template/z8_j36_report.py')
    for k,t in [('report','report.md'),('state','state.json')]:assert sha(src('34-36-audit-r2')+t)==ref[k]
    for n,h in ref['sources'].items():
        p=prefix+'research/'+n+'/'
        assert sha(p+'results.json')==h
        u=read(p+'results.json')
        assert u['protocol_sha256']==sha(p+'protocol.json')
        for f,x in u['artifacts_sha256'].items():assert sha(p+f)==x,f
    p=src('34-36');v=dict(np.load(file(p+'paths.npz')))
    ds=v['dates'].astype('datetime64[D]');ix=(ds-ds[0]).astype(int)
    a=rows(p+'metrics.csv');index={(r['key'],r['cost'],r['scenario']):i for i,r in enumerate(a)}
    assert len(a)==86 and len(index)==86 and v['dates'][982]=='2025-09-05'
    for i,t in enumerate(a):
        y=v['nav'][i];d=v['cal'][i]
        np.testing.assert_allclose(d[ix],y,rtol=1.e-10)
        assert abs(float(t['dd'])-max(1-d/np.maximum.accumulate(d)))<1.e-10
        if t['scenario']=='compound':continue
        b=v['book'][i]
        np.testing.assert_allclose(b[:,0],np.diff(y)/y[:-1]*75000,atol=1.e-6,rtol=0)
        np.testing.assert_allclose(b[:,0],b[:,1:4].sum(1),atol=1.e-6,rtol=0)
        np.testing.assert_allclose(b[:,1],v['coinp'][i].sum(1),atol=1.e-6,rtol=0)
    base=read(p+'protocol.json')['baseline']
    for t in rows(src('34-36-audit-r2')+'summary.csv'):
        k,c,sc=t['key'],t['cost'],t['scenario'];i=index[k,c,sc];j=index[base,c,sc]
        l,r={'all':(0,1300),'pre':(0,982),'post':(982,1300)}[t['phase']]
        q,b=v['nav'][[i,j],l:r+1];d=v['cal'][i,ix[l]:ix[r]+1]
        dd=1-d/np.maximum.accumulate(d)
        peaks=np.maximum.reduceat(dd,np.flatnonzero(dd==0.))
        assert [sum(peaks>h/100)for h in [5,10,15,20]]==[int(t['n'+str(h)])for h in [5,10,15,20]]
        assert abs(float(t['relative'])-q[-1]/q[0]/(b[-1]/b[0])+1)<1.e-9
        assert abs(float(t['cagr'])-(q[-1]/q[0])**(365.25/(ix[r]-ix[l]))+1)<1.e-9
    for t in rows(src('34-36-audit-r2')+'decomp.csv'):
        assert abs(np.expm1(sum(float(t[s]) for s in ['down_log','rebound_log','other_log']))-float(t['relative']))<1.e-9
        assert abs(sum(float(t[k])for k in ['crypto','v7','third'])-sum(float(t[k])for k in ['in_down','in_up','flat']))<1.e-6
    fac=src('33-boost')
    with np.load(file(fac+'paths.npz'))as z:
        for i,t in enumerate(rows(fac+'index.csv')):
            if t['mode']=='both':np.testing.assert_array_equal(z['nav'][i],v['nav'][index[base,t['cost'],t['scenario']]])
            if t['mode']!='both':
                for j,k in enumerate(['crypto','v7']):
                    if t['mode']!=k:assert np.allclose(z['multipliers'][i,:,j],1.)
    with np.load(file(src('34-36-checks')+'nav.npz'))as z:
        r=rows(src('34-36-checks')+'withdrawals.csv')
        assert len(r)==len(z['nav'])==216
        for t,y in zip(r,z['nav']):assert abs(y[-1]-float(t['end']))<1.e-7
    u=src('34-36-native-r2')
    with np.load(file(u+'native.npz'))as z:
        for t,y in zip(rows(u+'native.csv'),z['nav']):
            assert len(y)==95 and abs(y[-1]/75000-1-float(t['total']))<1.e-9
    print('OK 86 paths, 258 phase rows, 48 factorial, 216 robustness and 10 native paths')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
