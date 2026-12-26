"""Verify JF23 from the delivered daily paths, no API or trading permissions."""
from pathlib import Path
import csv,hashlib,json
import numpy as np
def verify(file):
    read=lambda p:json.loads(file(p).read_bytes())
    rows=lambda p:list(csv.DictReader(file(p).open(encoding='utf-8-sig')))
    sha=lambda p:hashlib.sha256(file(p).read_bytes()).hexdigest()
    base='data/local/soxs_template/'
    root=base+'research/'
    folder=lambda n:root+'z8-jf'+n+'_20261226/'
    cat=base+'backtest_catalog/z8-jf23-follow_20261226/JF23'
    binding=read(cat+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(s in n.lower()for s in ('jf2',)):assert sha(n)==h,n
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_jf23_report.py')==binding['renderer']
    for k,h in binding['sources'].items():

        p=root+k+'/'
        assert sha(p+'results.json')==h
        r=read(p+'results.json')
        assert sha(p+'protocol.json')==r['protocol_sha256']
        for n,v in r['artifacts_sha256'].items():assert sha(p+n)==v
    z=dict(np.load(file(folder('21-efficiency')+'inputs.npz')))
    ds=z['dates'].tolist()
    assets=['BTC','ETH','SOL','HYPE','SOXX-SMH']
    assert len(ds)==1301 and ds[982]=='2025-09-05'
    assert np.isnan(z['log'][3,:982]).all()
    for n,g in read(folder('21-efficiency')+'protocol.json')['parameters']['windows']:
        a=lambda k:z[k+'_'+str(n)+'_'+str(g)]
        e=a('E');good=np.isfinite(e)
        assert np.all(np.abs(e[good])<1.00000001)
        price=np.sign(e)
        eligible=(price*(e-a('de'))>0)&(np.where(price>0,a('du'),a('dd'))>0)
        reverse=np.where(price>0,a('dd'),a('du'))
        state=np.where(eligible&(reverse<=0)&(price*a('de')>0),price,np.where(eligible&(reverse>0)&(price*a('de')<0),2*price,0))
        np.testing.assert_array_equal(state[good],a('strict')[good])
    detail=rows(folder('22-23-states')+'episodes.csv')
    last={};buckets={}
    for q in sorted(detail,key=lambda r:int(r['index'])):
        i=int(q['index']);h=int(q['horizon']);k=assets.index(q['asset']);s=int(q['state'])
        assert ds[i]==q['day'] and ds[i+h]==q['end'] and q['cut']<=q['day']
        assert not i<982<i+h
        assert z['strict_21_5'][k,i]==s and (i==0 or z['strict_21_5'][k,i-1]!=s)
        assert i>=last.get((k,s,h),0)
        last[k,s,h]=i+h
        r=np.expm1(z['log'][k,i+h]-z['log'][k,i])
        assert abs(r-float(q['ret']))<1.e-10
        if k<4 and h==5:buckets.setdefault(s,{}).setdefault(i,[]).append(r)
    for q in rows(folder('22-23-states')+'summary.csv'):
        if (q['n'],q['g'],q['mode'],q['scope'],q['horizon'],q['phase'])!=('21','5','strict','basket','5','all'):continue
        a=[np.mean(x)for x in buckets[int(q['state'])].values()]
        assert len(a)==int(q['count'])and abs(np.mean(a)-float(q['mean']))<1.e-10
    for r in rows(folder('23-audit')+'folds.csv'): assert r['observed']<r['start']
    for r in rows(folder('23-mechanism')+'signals.csv'):
        assert abs(float(r['delta_expired'])+float(r['delta_fresh'])-np.sign(int(r['state']))*(float(r['eff'])-float(r['previous_eff'])))<1.e-10
    assert sha(folder('23-refresh')+'protocol.json')==read(folder('23-refresh')+'failed_run.json')['protocol']
    print('Verified hashes, states, event clocks, forward returns, cohort means and fold boundaries')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)