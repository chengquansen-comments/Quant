"""Diagnostics with existing candidate paths; no new strategy selection."""
from .z8_mtv_fit_r1 import *
detaildir=home/'11b-contrast'
def run():
    if sealed(detaildir):return
    assert sealed(matched)
    contrasts=[('195F',B),('195WF','194W'),('195WF','195F'),('196R',B),('196WR','194W'),('196A','195WF'),('196A','196WR'),('197S','196A'),('197L','196WR')]
    freeze(detaildir,[matched,coverage],dict(firstError=digest(home/'11-contrast/failed_run.json'),revision='仅更正重名归因字段。',note='单项边际贡献、资格覆盖、模拟浮盈上限和新增日归因。事后诊断，不重选。同期不回填，首次再入不继承已终止的策略授权。',pairs=contrasts))
    try:
        diff=[];fund=[];dates0=[]
        for c in costs:
            data=features(c)
            for mode in ('raw','risk'):
                paths={k:book(c,k,mode)for k in keys}
                for k,b in contrasts:
                    x=paths[k];base=paths[b]
                    for ph in ('actual','late','dual','post','native94'):
                        l,h=phases[ph];v=a.metric(x,base,l,h);r=a.metric(base,base,l,h)
                        move=S*(x['rows'][l:h,:3]-base['rows'][l:h,:3]).sum(0)
                        diff.append(dict(cost=c,key=k,ref=b,mode=mode,phase=ph,dDD=v['dd']-r['dd'],refCM=r['calmar'],dCAGR=v['cagr']-r['cagr'],coinDelta=move[0],semiDelta=move[1],thirdDelta=move[2],**v))
                for k in active:
                    x=paths[k];f=x['formation'];v=f[:,:,1]-f[:,:,0]
                    if mode=='raw':np.testing.assert_allclose(f[:,:,0],data['request'],atol=1.e-10)
                    if k in ['195F','195WF','196A','197S']:
                        assert np.min(np.maximum(f[:,:,3],0.)-.52*np.maximum(v,0.))>=-1.e-10
                        assert not np.any((v>1.e-9)&(f[:,:,2]<=0.))
                        assert not np.any((v[1:]>1.e-9)&(f[:-1,:,0]<=1.e-10))
                    if k=='194T':np.testing.assert_allclose(v.sum(1),0.,atol=1.e-10)
                    for ph in ('actual','late','post','dual'):
                        l,h=phases[ph];sel=slice(l-cut,h-cut)
                        for i,label in enumerate(['ETH','SOL','HYPE']):
                            y=f[sel,i];t=v[sel,i]
                            fund.append(dict(key=k,mode=mode,cost=c,phase=ph,leg=label,valid=int(sum(data['admitted'][sel,i])),qualified=sum(y[:,0]>1.e-10),long=sum(y[:,2]>1.e-10),profit=sum((y[:,0]>1.e-10)&(y[:,3]>1.e-10)),expanded=sum(t>1.e-9),reduced=sum(t<-1.e-9),maxAdd=max(np.maximum(0.,t)),cash=sum(np.maximum(0.,y[:,3]))*S))
                    if mode=='raw':
                        m=path(c,k,True);v0=m['peak_buy_first']
                        for ix in sorted(set(np.flatnonzero(v0>=1.)).union([int(v0.argmax())])):
                            for i,label in enumerate(['ETH','SOL','HYPE']):
                                r=f[ix,i]
                                dates0.append(dict(cost=c,key=k,day=dates[ix+cut],leg=label,position=r[2],pl=r[3],raw=r[0],adjusted=r[1],add=v[ix,i],approved=x['goal'][ix,i+1],originalApproved=paths[B]['goal'][ix,i+1],heldAtEnd=x['core'][ix,i+1],pressure=v0[ix],original=path(c,B,True)['peak_buy_first'][ix]))
        for title,items in [('effects',diff),('eligibility',fund),('peaks',dates0)]:csvout(detaildir,title,items)
        end(detaildir,diagnostic=True)
    except Exception:fail(detaildir);raise
if __name__=='__main__':run()