"""JYP01–04. NumPy offline validation. Run from the original Git bytes."""
from pathlib import Path
import hashlib,json,csv
import numpy as np
def verify(file):
    base='data/local/soxs_template/'
    def read(n):return json.loads(file(n).read_bytes())
    def sha(n):return hashlib.sha256(file(n).read_bytes()).hexdigest()
    def folder(n):return base+'research/z8-jyp-'+n+'_20261228/'
    def rows(n,f):return list(csv.DictReader(file(folder(n)+f+'.csv').open(encoding='utf-8-sig')))
    def get(n,f):return dict(np.load(file(folder(n)+f+'.npz')))
    for n,h in read('manifest.json').items():
        if 'jyp' in n.lower():assert sha(n)==h,n
    f=base+'backtest_catalog/z8-jyp-review_20261228/JYP01-04'
    b=read(f+'.binding.json')
    assert sha(f+'.html')==b['html']
    for n,ext in [('report','md'),('state','json')]:assert sha(folder('review')+n+'.'+ext)==b[n]
    count=0
    for name,h in b['seals'].items():
        r=base+'research/'+name+'/'
        assert sha(r+'results.json')==h
        rec=read(r+'results.json')
        assert sha(r+'protocol.json')==rec['protocol_sha256']
        for n,v in rec['artifacts_sha256'].items():
            assert sha(r+n)==v,n
            if not n.endswith('.npz'):continue
            with np.load(file(r+n))as a:
                nav=a['nav'];ret=np.diff(nav)/nav[:-1]
                assert len(nav) in (95,1301) and abs(nav[0]-75000)<1e-6 and np.all(nav>0),n
                legs=a['raw'] if 'raw'in a else a['book'][:,1:4]
                np.testing.assert_allclose(ret,legs.sum(1)/75000,atol=1.e-9,err_msg=n)
                if 'core'in a:
                    np.testing.assert_allclose(abs(a['core']).sum(1)*75000,a['book'][:,6:8].sum(1),atol=1.e-5)
                    assert np.all(a['book'][:,4]/75000+1.e-8>=a['prior']),n
                if 'limits'in a:
                    z=a['limits']
                    assert np.all((z[:,2]>=0)&(z[:,2]<=z[:,1])),n
                count+=1
    assert sha(folder('review')+'candidates.json')==b['config']
    assert count==130,count
    assert sha(folder('preregister')+'plan.json')==b['plan']
    plan=read(folder('preregister')+'plan.json')
    assert plan['id']=='Z8.JYP01@0.1.0' and not any(plan[t]for t in ['paper_enabled','orders_enabled','qualified','auto_promote','review_enabled'])
    assert plan['watcher']==sha('tools/soxs_template/z8_jyp_watch.py')
    assert plan['strategy_protocol']==sha(folder('combine')+'protocol.json')
    assert all(abs(float(r['gap']))<=.001 for r in rows('controls','equal'))
    for r in rows('controls','withdraw'):
        v=get('controls',r['file'][:-4])['nav']
        y=get('combine','normal-'+r['cost']+'-'+r['key'])['nav']
        n=int(r['start'])+1
        np.testing.assert_allclose(v[:n],y[:n],rtol=1.e-10)
    assert len(rows('controls','withdraw'))==76
    nr=0
    for r in rows('review','comparison'):
        k,c,t=r['key'],r['cost'],r['case']
        if not k.startswith('JYP'):continue
        x=get('combine',f'{t}-{c}-{k}')
        v=x['nav'];y=x['cal']
        i,j={'pre':(0,982),'post':(982,1300),'all':(0,1300)}[r['phase']]
        assert abs(v[j]/v[i]-float(r['multiple']))<1.e-8
        if i==0 and j==1300:
            assert abs(max(1-y/np.maximum.accumulate(y))-float(r['dd']))<1.e-9
            assert sum(x['limits'][:,4]>=1.)==int(r['auth'])
            if k=='JYP01':assert int(r['auth'])==int(r['closeN'])==0
        nr+=1
    assert nr==144
    assert all(r['status']=='未通过'for r in rows('review','gates'))
    print('Verified 130 ledgers, 144 splits, 38 withdrawal replays and JYP01 observation registration.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)