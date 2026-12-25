"""Independent checks from delivered simulated paths only. Requires numpy, no network."""
from pathlib import Path
import numpy as np,csv,json,hashlib
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    d=lambda n:base+'research/z8-'+n+'_20261225/'
    rep=base+'backtest_catalog/z8-j29-paired_20261225/J29'
    b=read(rep+'.binding.json')
    assert b['html']==sha(rep+'.html') and b['renderer']==sha('tools/soxs_template/z8_j29_report.py')
    for n,h in read('manifest.json').items():
        if any(s in n for s in ['Z8-J29','verify_j29']+['z8'+t+'j'+str(v) for v in range(26,30)for t in ['_','-']]):assert sha(n)==h,n
    for n,h in b['sources'].items():
        k=base+'research/'+n+'/'
        assert sha(k+'results.json')==h
        r=read(k+'results.json')
        assert sha(k+'protocol.json')==r['protocol_sha256']
        for i,z in r['artifacts_sha256'].items():assert sha(k+i)==z
    def load(n):
        f=d(n)
        z=dict(np.load(file(f+'paths.npz')))
        index={(q['cost'],q['key'],q['scenario']):i for i,q in enumerate(rows(f+'metrics.csv'))}
        assert len(z['nav'])==len(index) and z['dates'][982]=='2025-09-05'
        ix=(z['dates'].astype('datetime64[D]')-np.datetime64('2021-10-06')).astype(int)
        np.testing.assert_allclose(z['cal'][:,ix],z['nav'],rtol=1.e-11)
        np.testing.assert_allclose(np.diff(z['nav'],axis=1),z['legs'].sum(2),atol=1.e-5,rtol=0)
        np.testing.assert_allclose(z['coinp'].sum(2),z['legs'][:,:,0],atol=1.e-5,rtol=0)
        return index,z
    idx,z=load('j28-29r3');two,w=load('j28-29r3-two');both,dual=load('j26-baskets')
    for mapping,u in [(two,w),(both,dual)]:
        assert not u['held'][:,:,3].any() and not u['coinp'][:,:,3].any()
        for key,j in mapping.items():
            i=idx[key]
            np.testing.assert_allclose(z['nav'][i,:983],u['nav'][j,:983],rtol=1.e-10)
            np.testing.assert_allclose(z['held'][i,:982],u['held'][j,:982],atol=1.e-10)
    j1,j25=read(d('j28-29r3')+'protocol.json')['controls']
    ds=z['dates'].tolist()
    with np.load(file(d('j27-withdrawals')+'withdrawals.npz'))as f:y=f['nav'];sol=f['sol']
    E=rows(d('j27-sol-net')+'episodes.csv')
    assert len(y)==98 and sum(e['phase']=='all'for e in E)==98
    for e in E:
        i=idx[e['cost'],j25,'normal'];j=int(e['counterfactual_index'])
        l,h=[ds.index(e[n])for n in ('signal','settle')]
        v=z['nav'][i];np.testing.assert_allclose(y[j,:ds.index(e['trigger'])+1],v[:ds.index(e['trigger'])+1],rtol=1.e-12)
        assert abs(v[h]/v[l]/(y[j,h]/y[j,l])-1-float(e['isolated']))<1.e-10
        realized=z['coinp'][i,l:h,2]/v[l];alt=sol[j,l:h]/y[j,l]
        assert abs(np.sum(realized-alt)-float(e['sol_delta']))<1.e-9
        assert abs(np.maximum(0.,np.minimum(0.,realized)-np.minimum(0.,alt)).sum()-float(e['avoided']))<1.e-9
        assert abs(np.maximum(0.,np.maximum(0.,alt)-np.maximum(0.,realized)).sum()-float(e['missed']))<1.e-9
    for t in rows(d('j27-episodes-r2')+'stats.csv'):
        r=np.array([float(e[t['method']])for e in E if e['cost']==t['cost']and e['phase']==t['phase']])
        pos=r[r>1.e-12];neg=r[r< -1.e-12]
        assert len(pos)==int(t['wins']) and len(neg)==int(t['losses']) and len(r)==int(t['events'])
        if len(pos)*len(neg):assert abs(-pos.mean()/neg.mean()-float(t['payoff']))<1.e-8
    paths=np.load(file(d('j29-paired')+'paths.npz'))['nav']
    for v,t in zip(paths,rows(d('j29-paired')+'trials.csv'),strict=True):
        ix,a=(idx,z)if t['basket']=='three'else(two,w)
        ref=a['nav'][ix[t['cost'],j1,'normal']]
        if t['tag']=='same':np.testing.assert_array_equal(ref[:983],v[:983])
        end=-1 if t['tag']=='same'else 982
        assert abs(v[end]/ref[end]-1-float(t['end']))<1.e-10
    for row in rows(d('j26-state')+'decomp.csv'):
        assert abs((1+float(row['mean_policy']))*(1+float(row['inherited']))-1-float(row['total']))<1.e-12
    assert len(rows(d('j28-29r2-history')+'history.csv'))==2611
    print('OK',len(idx),len(two),len(both),'full paths, 98 withdrawals, 16 matched diagnostics, 2611 cumulative trials')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
