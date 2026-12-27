import hashlib,csv,json,numpy as np
from pathlib import Path
def verify(file):
    read=lambda n:json.loads(file(n).read_bytes())
    sha=lambda n:hashlib.sha256(file(n).read_bytes()).hexdigest()
    for n,h in read('manifest.json').items():
        if 'wx25' in n.lower():assert sha(n)==h,n
    base='data/local/soxs_template/'
    run=lambda key:base+'research/z8-wx25-'+key+'_20261227/'
    cat=base+'backtest_catalog/z8-wx25-episodes_20261227/WX25'
    rec=read(cat+'.binding.json')
    assert rec['html']==sha(cat+'.html')and rec['report']==sha(run('episodes')+'report.md')
    for key,h in rec['seals'].items():
        n=base+'research/'+key+'/'
        assert sha(n+'results.json')==h
        r=read(n+'results.json')
        assert r['protocol_sha256']==sha(n+'protocol.json')
        for k,x in r['artifacts_sha256'].items():assert x==sha(n+k)
    def rows(d,name,**kw):
        return [r for r in csv.DictReader(file(run(d)+name+'.csv').open(encoding='utf-8-sig'))if all(r[k]==str(v)for k,v in kw.items())]
    z=dict(np.load(file(run('state')+'state.npz')))
    a=dict(np.load(file(run('paths')+'forecast.npz')))
    p=z['px'];r=np.diff(p,axis=0);t=a['i']
    assert len(t)==754 and not ((t<982)&(t+22>982)).any()
    for L in [5,21,63,252]:
        u=np.lib.stride_tricks.sliding_window_view(r,L,axis=0)
        v=z['v'+str(L)][L:]
        np.testing.assert_allclose(v[:,:,0]**2,(u.clip(min=0)**2).mean(-1),atol=1e-14)
        np.testing.assert_allclose(v[:,:,1]**2,(u.clip(max=0)**2).mean(-1),atol=1e-14)
        np.testing.assert_allclose(v[:,:,4],u.sum(-1)/abs(u).sum(-1))
    for i in t:
        for j in range(3):
            x=p[i+1:i+23,j];h=max(p[i-21:i+1,j])
            band=np.std(r[i-63:i,j],ddof=1)*np.sqrt(21)
            hit=lambda condition:next((n for n,q in enumerate(condition)if q),22)
            hi=hit(x>=x[0]+band);lo=hit(x<=x[0]-band);back=hit(x>=h)
            assert list(a['outcome0'][i,j])==[hi<lo and x[-1]>x[0],lo<back and x[-1]<x[0],back<lo and x[-1]>x[0],lo<hi and x[-1]<x[0]]
    for c in ['main','stress']:
        X=np.concatenate([np.tile(np.eye(3),(1301,1,1)),z[c+'gross'][:,:,None]]+[u for L in [5,21,63,252]for u in [z['v'+str(L)][:,:,5:6][:,:3],np.log(z['v'+str(L)][:,:3,2:3])]]+[z[c+'5'][:,:,3:4],z[c+'21'][:,:,2:3]],axis=2)
        o=z[c+'5'][6:,:,3];ind=np.arange(252,len(o));ind=ind[~((ind<982)&(ind+6>982))]
        results=[]
        for end in [13,14]:
            errs=[]
            for cut in range(504,len(o),126):
                tr=ind[ind+6<cut];te=ind[(ind>=cut)&(ind<cut+126)]
                if not len(te):continue
                y=o[tr].ravel();x=X[tr,:,:end].reshape(len(y),end);b=X[te,:,:end].reshape(-1,end)
                mu=x.mean(0);sd=x.std(0).clip(min=1e-8);x=((x-mu)/sd).clip(-4,4);b=((b-mu)/sd).clip(-4,4)
                b-=x.mean(0);x-=x.mean(0)
                fit=np.linalg.solve(x.T@x+.2*len(x)*np.eye(end),x.T@(y-y.mean()))
                errs.extend(((b@fit+y.mean()).clip(0,1)-o[te].ravel())**2)
            results.append(np.mean(errs))
        row=rows('flow','summary',edge='火土',cost=c,L=21,H=5,phase='all')[0]
        np.testing.assert_allclose(results,[float(row['base']),float(row['new'])])
    gate=rows('flow','gates');assert len(gate)==120 and not any(int(g['passed'])for g in gate)
    sel=t[(t>=982)&(z['v63'][t,0,7]>0)&(z['v5'][t,0,7]<0)&(z['v5'][t-5,0,7]<0)]
    assert len(sel)==24
    groups=np.split(sel,np.flatnonzero(np.diff(sel)>21)+1)
    assert [len(g)for g in groups]==[2,3,19]
    print('Verified 6 phases, 120 hypotheses, fire-to-earth refits, volatility, 2262 paths and 3 clustered episodes')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)