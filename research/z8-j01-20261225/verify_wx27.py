from pathlib import Path
import hashlib,csv,json,numpy as np
def verify(file):
    base='data/local/soxs_template/'
    folder=lambda k:base+'research/z8-'+k+'_20261227/'
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    def rows(k,n,**kw):return [r for r in csv.DictReader(file(folder(k)+n+'.csv').open(encoding='utf-8-sig'))if all(r[b]==str(v)for b,v in kw.items())]
    manifest=read('manifest.json')
    for n,h in manifest.items():
        if 'wx27' in n.lower()or 'wx28' in n.lower():assert sha(n)==h,n
    dest=base+'backtest_catalog/z8-wx27-divergence_20261227/WX27-28'
    bind=read(dest+'.binding.json')
    assert sha(dest+'.html')==bind['html']and sha(folder('wx27-divergence')+'report.md')==bind['report']
    for name,h in bind['seals'].items():
        n=base+'research/'+name+'/'
        assert sha(n+'results.json')==h
        rec=read(n+'results.json')
        assert sha(n+'protocol.json')==rec['protocol_sha256']
        for x,y in rec['artifacts_sha256'].items():assert sha(n+x)==y
    name=base+'research/z8-wx25-state_20261227/state.npz'
    assert sha(name)==manifest[name]
    O=np.load(file(name));p=O['px'];ds=O['dates']
    z=np.load(file(folder('wx27-equal')+'state.npz'))
    assert np.array_equal(z['dates'],ds)
    legs=z['legs'];a=z['money']
    np.testing.assert_allclose(a[:982,0],legs[:982,:3].mean(1),equal_nan=True)
    np.testing.assert_allclose(a[982:,0],legs[982:,:4].mean(1),equal_nan=True)
    np.testing.assert_allclose(a[:,1],legs[:,4:6].mean(1),equal_nan=True)
    np.testing.assert_allclose(a[:,:,0]-a[:,:,1],a[:,:,2],equal_nan=True)
    for q in rows('wx27-walk','folds'):assert int(q['mature'])<int(q['test'])
    t=np.arange(504,len(ds)-22);t=t[~((t<982)&(t+22>982))]
    assert len(t)==754
    obs=[]
    for j in range(3):
        for i in t:
            x=p[:,j];m=x[i-68:i-4];u=a[i,j];now,last=u[:2]
            high=(x[i]>x[i-63]and x[i-5]>x[i-10]and x[i-5]>=(max(m)+min(m))/2 and u[6]>0 and last>0)
            bottom=x[i]<x[i-5]<x[i-10]and now<0 and last<0
            if not high and not bottom:continue
            path=x[i+1:i+23]-x[i+1];risk=np.std(np.diff(x[i-63:i+1]),ddof=1)*np.sqrt(21)
            hit=lambda v:next((k for k,b in enumerate(v)if b),22)
            up=hit(path>=risk);down=hit(path<=-risk);fix=hit(path+x[i+1]>=x[i-21:i+1].max())
            if j>=2:continue
            if high and x[i]>=x[i-5]:obs.append(('top',now<0,int(down<up and path[-1]<0),i,j))
            if bottom:obs.append(('bottom',now>last,int(fix<down and path[-1]>0),i,j))
    for name,side,n,k in [('top',True,45,14),('top',False,141,7),('bottom',True,96,27),('bottom',False,96,38)]:
        u=[z for z in obs if z[0]==name and z[1]==side]
        assert len(u)==n and sum(q[2]for q in u)==k
    for flag in [0,1]:
        vals=[]
        for name,side,_,i,j in obs:
            if name!='bottom'or not side:continue
            if int(min(p[i+1:i+6,j])>=min(p[i-4:i+1,j]))==flag:vals.append(np.expm1(p[i+22,j]-p[i+6,j]))
        d=rows('wx28-confirm-r2','support',state='absorb',scope='core',cost='main',q=0,phase='all',apart=0,held=flag)[0]
        assert len(vals)==int(d['n'])
        np.testing.assert_allclose(np.mean(vals),float(d['ret']))
    print('8 seals, 754 origins, turnover aggregates, direction labels, horizon isolation and support results verified.')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)