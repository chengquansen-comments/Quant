"""Standalone recomputation of the J21 event boundaries and attribution."""
from pathlib import Path
import numpy as np,csv,json,hashlib
def verify(path):
    sha=lambda n:hashlib.sha256(path(n).read_bytes()).hexdigest()
    read=lambda n:json.loads(path(n).read_bytes())
    rows=lambda n:list(csv.DictReader(path(n).open(encoding='utf-8-sig')))
    prefix='data/local/soxs_template/'
    root=prefix+'research/'
    folder=lambda n:root+'z8-j21-'+n+'_20261225/'
    cat=prefix+'backtest_catalog/z8-j21-diagnosis_20261225/J21'
    binding=read(cat+'.binding.json')
    for n,h in read('manifest.json').items():
        if any(s in n for s in ('z8-j21','z8_j21','verify_j21','Z8-J21')):assert h==sha(n),n
    assert sha(cat+'.html')==binding['html'] and sha('tools/soxs_template/z8_j21_report.py')==binding['renderer']
    assert sha(folder('diagnosis')+'report.md')==binding['report'] and sha(folder('diagnosis')+'state.json')==binding['state']
    for k,h in binding['sources'].items():
        p=root+k+'/'
        assert sha(p+'results.json')==h
        r=read(p+'results.json')
        assert sha(p+'protocol.json')==r['protocol_sha256']
        for n,exp in r['artifacts_sha256'].items():assert sha(p+n)==exp,n
    e=rows(folder('events')+'episodes.csv')
    hits=rows(folder('events')+'crossings.csv')
    z=dict(np.load(path(folder('ledger')+'daily.npz')))
    days=z['dates'].tolist();seam=days.index('2025-09-05')
    assert len(days)==1892 and z['ix'][982]==seam
    leg=z['columns'].tolist()
    count=0
    for n,c in enumerate(z['costs'].tolist()):
        y=z['nav'][n];x=z['pnl'][n]
        np.testing.assert_allclose(x.sum(1),np.diff(y),atol=1.e-5,rtol=0)
        for scope,l,r in [('full',0,len(y)-1),('early',0,seam),('late',seam,len(y)-1)]:
            pick=[v for v in e if v['cost']==c and v['scope']==scope]
            pp=bot=l;intervals=[]
            for i in range(l+1,r+1):
                if y[i]<y[bot]:bot=i
                if y[i]>=y[pp] or i==r:
                    if y[bot]<.95*y[pp]:intervals.append((pp,bot,i))
                    pp=bot=i
            assert len(intervals)==len(pick)
            for (p,t,h),v in zip(intervals,pick):
                assert [days[p],days[t],days[h]]==[v[k]for k in ('peak','trough','end')]
                assert int(v['recovered'])==int(y[h]>=y[p])
                assert abs(float(v['depth'])-100*(1-y[t]/y[p]))<1.e-9
                for tag,a,b,sign in [('loss',p,t,-1),('recover',t,h,1)]:
                    parts=np.array([float(v[tag+'_'+k])for k in leg])
                    np.testing.assert_allclose(parts,sign*x[a:b].sum(0)*100/y[p],rtol=0,atol=1.e-8)
                    np.testing.assert_allclose([parts[:4].sum(),parts[4:9].sum(),parts[9:].sum()],[float(v[tag+'_'+k])for k in ['crypto','v7','third']],rtol=0,atol=1.e-8)
                hr=[u for u in hits if u['id']==v['id']]
                assert [int(u['threshold'])for u in hr]==[j for j in (5,10,15,20)if y[t]<y[p]*(1-j/100)]
                for u in hr:
                    obs=next((j for j in z['ix'] if p<j<=t and y[j]<y[p]*(1-int(u['threshold'])/100)),None)
                    assert u['common']==('' if obs is None else days[obs])
                    left=0 if obs is None else 100*(y[obs]-y[t])/y[p]
                    assert abs(float(u['after'])-left)<1.e-8
                count+=scope=='full'
        print(c,[sum(v['cost']==c and v['scope']=='full'and float(v['depth'])>t for v in e)for t in (5,10,15,20)])
    assert count==84
    print('OK: 84 continuous events, reset segments, daily 16-leg PnL and threshold crossings')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
