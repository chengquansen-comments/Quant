"""Offline verification. From the delivered directory run python -B verify_j20.py."""
from pathlib import Path
import numpy as np,hashlib,json,csv
def verify(file):
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    rows=lambda n:list(csv.DictReader(file(n).open(encoding='utf-8-sig')))
    base='data/local/soxs_template/'
    root=base+'research/'
    full=root+'z8-j18-20_20261225/'
    path=lambda n:root+'z8-j18-20-'+n+'_20261225/'
    report=base+'backtest_catalog/z8-j18-20-diagnostic_20261225/J20'
    binding=read(report+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(x in n for x in ('j18-20','z8_j20','Z8-J20','verify_j20')):assert sha(n)==h,n
    assert binding['html']==sha(report+'.html') and binding['renderer']==sha('tools/soxs_template/z8_j20_report.py')
    for k,name in [('report','report.md'),('state','state.json')]:assert binding[k]==sha(path('diagnostic')+name)
    for name,h in binding['sources'].items():
        p=root+name+'/'
        assert h==sha(p+'results.json')
        v=read(p+'results.json')
        assert v['protocol_sha256']==sha(p+'protocol.json')
        for n,u in v['artifacts_sha256'].items():assert u==sha(p+n),n
    a=rows(full+'metrics.csv')
    z=dict(np.load(file(full+'paths.npz')))
    s=rows(path('segments')+'segments.csv')
    assert len(a)==92 and len(s)==276 and z['dates'][982]=='2025-09-05'
    index={(m['cost'],m['key'],m['scenario']):i for i,m in enumerate(a)}
    days=z['dates'].astype('datetime64[D]');ix=(days-days[0]).astype(int)
    for i,m in enumerate(a):
        nav=z['nav'][i]
        assert nav[0]==100000
        np.testing.assert_allclose(nav,z['cal'][i,ix],rtol=1.e-11)
        np.testing.assert_allclose(np.diff(nav),z['legs'][i].sum(1),rtol=0,atol=1.e-5)
        np.testing.assert_allclose(z['coinp'][i].sum(1),z['legs'][i,:,0],atol=1.e-5,rtol=0)
    for m in s:
        i=index[m['cost'],m['key'],m['scenario']]
        l,h=dict(all=(0,1300),pre=(0,982),post=(982,1300))[m['phase']]
        v=abs(z['held'][i,l:h]);active=v.sum(1)>1.e-9
        top=(v[active].max(1)/v[active].sum(1)).mean()
        ca=z['cal'][i,ix[l]:ix[h]+1];dd=1-ca/np.maximum.accumulate(ca)
        nav=z['nav'][i]
        ann=(nav[h]/nav[l])**(365.25/(ix[h]-ix[l]))-1
        np.testing.assert_allclose([top,v.max(1).mean(),max(dd),ann],[float(m[k])for k in ('largest','account','daydd','cagr')],atol=1.e-10,rtol=0)
        six=np.column_stack([z['coinp'][i,l:h],z['legs'][i,l:h,1:]])/nav[l:h,None]
        y=six.sum(1);loss=np.minimum(0.,y);sd=np.sqrt(np.mean(loss*loss))
        contrib=np.mean(loss[:,None]*six,axis=0)/sd
        np.testing.assert_allclose(contrib,[float(m['rc_'+n]) for n in ('btc','eth','sol','hype','v7','third')],rtol=0,atol=1.e-12)
        assert abs(contrib.sum()-float(m['rc_risk']))<1.e-11
        pos=contrib[:4].clip(0)
        assert abs(pos.max()/pos.sum()-float(m['rc_share']))<1.e-10
    for c in ['main','stress']:
        with np.load(file(full+c+'_targets.npz'))as f:
            w=dict(zip(f['keys'].tolist(),f['targets']))
        risk=read(full+'protocol.json')['parameters']['primary'][2]
        np.testing.assert_allclose(w[risk].sum(1),w['Z8.J20-same@0.1.0'].sum(1),rtol=0,atol=1.e-10)
        np.testing.assert_array_equal(w[risk][982:999],w['dyn25'][982:999])
        assert not np.any(w[risk][:982,3])
        with np.load(file(full+c+'_risk.npz'))as f:
            ts=f['features'][f['keys'].tolist().index(risk)]
            ix0=np.r_[63:982,999:1300]
            np.testing.assert_allclose(ts[ix0,13:],w[risk][ix0,1:4]-w['Z8.J17-cash@0.1.0'][ix0,1:4],atol=1.e-12)
    for q in rows(full+'ledger.csv'):
        assert abs(float(q['equity'])-float(q['principal'])-float(q['locked']))<1.e-5
    for name,key in [('check','contrast'),('native','native')]:
        r=rows(path(name)+key+'.csv')
        n=np.load(file(path(name)+key+'.npz'))['nav']
        assert len(r)==len(n)
        for a,y in zip(r,n):
            assert abs(y[-1]/y[0]-1-float(a['total']))<1.e-8
    assert len(rows(path('history')+'history.csv'))==2590
    print('OK: 92 replay paths, 276 segment risks, controls, withdrawals, native tests and 2590 trials')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
