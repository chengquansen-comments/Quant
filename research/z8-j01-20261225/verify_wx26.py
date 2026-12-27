from pathlib import Path
import hashlib,csv,json,numpy as np,itertools
def verify(file):
    base='data/local/soxs_template/'
    run=lambda s:base+'research/z8-wx26-'+s+'_20261227/'
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    def rows(s,k):return list(csv.DictReader(file(run(s)+k+'.csv').open(encoding='utf-8-sig')))
    for n,h in read('manifest.json').items():
        if 'wx26' in n.lower():assert sha(n)==h,n
    dest=base+'backtest_catalog/z8-wx26-flow-r2_20261227/WX26'
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html']and sha(run('flow-r2')+'report.md')==bind['report']
    for d,h in bind['seals'].items():
        n=base+'research/'+d+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json');assert sha(n+'protocol.json')==rec['protocol_sha256']
        for k,b in rec['artifacts_sha256'].items():assert sha(n+k)==b
    for t in rows('comparison','folds'):assert int(t['mature'])<int(t['first'])
    O=np.load(file(base+'research/z8-wx25-state_20261227/state.npz'))
    x=np.load(file(run('comparison')+'predictions.npz'))
    V=np.load(file(run('volume-r2')+'core.npz'))
    score=rows('volume-r2','scores');n=0
    for cost,H in itertools.product(['main','stress'],[5,21]):
        t=V['t'+str(H)];a=V[cost+str(H)];Y=V[cost+'y'+str(H)]
        assert not np.any((t<982)&(t+H+1>982))
        models=lambda s:[''.join(v)or 'base'for k in range(len(s)+1)for v in itertools.combinations(s,k)]
        keys=models('VRMZQ')
        np.testing.assert_allclose(a[[keys.index(k)for k in models('VRMZ')]],x[cost+str(H)][:,:len(t)])
        for j,task in enumerate(list('水木火土金')if H==5 else ['延续','反转','修复']):
            use=np.ones((len(t),3),bool)if H==5 else (O['v63'][t,:3,7]>0)&(O['v5'][t,:3,7]*(1 if j==0 else -1)>0)
            err=(a[:,:,:,j]-Y[:,:,j])**2
            for ph in ['all','pre','post']:
                active=use.copy()
                if ph!='all':active[(t<982)!=(ph=='pre')]=False
                day=active.any(1);mean=((err[:,day]*active[day]).sum(2)/active[day].sum(1)).mean(1)
                r=[q for q in score if (q['phase'],q['case'],q['market'],q['task'])==(ph,cost,'all',task)]
                assert len(r)==32
                np.testing.assert_allclose([float(q['brier'])for q in r],[mean[keys.index(q['model'])]for q in r])
                n+=len(r)
    a=rows('flow-r2','forecasts');assert len(a)==174
    error=lambda k:np.mean([(float(r[k])-float(r['outcome']))**2 for r in a])
    assert round(100*(1-error('all')/error('amount')),2)==5.9
    assert round(100*(1-error('resid')/error('amount')),2)==-.49
    print(n,'aggregate scores, 174 flow paths and 4 evidence bundles verified')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)