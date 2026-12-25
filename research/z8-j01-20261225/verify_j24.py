"""Offline verification. From the delivered directory run python -B verify_j24.py."""
from pathlib import Path
import numpy as np,hashlib,json,csv
def verify(file):
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    rows=lambda n:list(csv.DictReader(file(n).open(encoding='utf-8-sig')))
    base='data/local/soxs_template/'
    root=base+'research/'
    full=root+'z8-j22-25_20261225/'
    path=lambda n:root+'z8-j22-25-'+n+'_20261225/'
    report=base+'backtest_catalog/z8-j22-25-events_20261225/J24'
    binding=read(report+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(x in n for x in ('j22-25','z8_j24','Z8-J24','verify_j24')):assert sha(n)==h,n
    assert binding['html']==sha(report+'.html') and binding['renderer']==sha('tools/soxs_template/z8_j24_report.py')
    for k,name in [('report','report.md'),('state','state.json')]:assert binding[k]==sha(path('events')+name)
    for name,h in binding['sources'].items():
        p=root+name+'/'
        assert h==sha(p+'results.json')
        v=read(p+'results.json')
        assert v['protocol_sha256']==sha(p+'protocol.json')
        for n,u in v['artifacts_sha256'].items():assert u==sha(p+n),n
    a=rows(full+'metrics.csv')
    z=dict(np.load(file(full+'paths.npz')))
    s=rows(path('segments')+'segments.csv')
    assert len(a)==128 and len(s)==384 and z['dates'][982]=='2025-09-05'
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
        with np.load(file(full+c+'_budget.npz'))as f:
            for k,m in zip(f['keys'].tolist(),f['scales']):
                i=index[c,k,'normal']
                np.testing.assert_array_equal(z['defense'][i],m[:-1])
                assert m.min()>=.5 and m.max()<=1
            assert np.max(f['beta'][-95:])<1.25
    dates=(np.arange(ix[-1]+1)+days[0]).astype(str).tolist()
    ev=rows(path('events')+'events.csv')
    assert len(ev)==504
    for t in ev:
        v=z['cal'][index[t['cost'],t['key'],'normal']]
        p,b,r=[dates.index(t[k])for k in ('peak','trough','end')]
        assert abs(float(t['loss'])-(1-v[b]/v[p]))<1.e-10
        assert abs(float(t['rebound'])-(v[r]/v[b]-1))<1.e-10
    for q in rows(full+'ledger.csv'):
        assert abs(float(q['equity'])-float(q['principal'])-float(q['locked']))<1.e-5
    for name,key in [('check','contrast'),('native-r2','native')]:
        r=rows(path(name)+key+'.csv')
        n=np.load(file(path(name)+key+'.npz'))['nav']
        assert len(r)==len(n)
        for a,y in zip(r,n):
            assert abs(y[-1]/y[0]-1-float(a['total']))<1.e-8
    assert len(rows(path('history')+'history.csv'))==2605
    for run in ['match','solcheck']:
        with np.load(file(path(run)+'nav.npz'))as f:
            for j,u in enumerate(rows(path(run)+'matched.csv')):
                k=u['key'] if run=='match' else 'Z8.J25-base@0.1.0'
                v=z['nav'][index[u['cost'],k,'normal']];b=f['nav'][j]
                s,e=dict(all=(0,1300),pre=(0,982),post=(982,1300))[u.get('phase','all')]
                assert abs(v[e]/v[s]/(b[e]/b[s])-1-float(u['relative' if run=='match' else 'end']))<1.e-10
    print('OK: 128 paths, 384 segments, 504 event comparisons, ledgers, matched and native controls, 2605 trials')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
