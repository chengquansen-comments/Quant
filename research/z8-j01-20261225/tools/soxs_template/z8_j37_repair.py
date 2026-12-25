"""J37 review of recovery after the first failure to retain a positive mark. No execution assumption."""
from .z8_j37_wuxing import *
follow=path.with_name('z8-j37-repair_20261225')
def run():
    follow.mkdir(exist_ok=True)
    p=read_json(path/'protocol.json')
    p.update(strategy_id='Z8.J37-repair',variants=['Z8.J37-repair@0.1.0'],data_visibility=dict(source=verified(path),book=verified(root),code=digest(Path(__file__))),
       scoring='观察23次盈转亏后追加反证。首次正累计分腿净损益之后首次降至非正，严格要求仍持有并早于最终退出。统计该点到最终退出的表现、再转正与下一次机会。仅既有路径，不能等价为提前退出的可成交收益。')
    freeze(follow,p)
    ref=data(path,'rounds');ds=feeds29();idx=inputs();cases=[];detail=[];cohorts=[];evidence=[]
    for c in cost:
        a=books(idx,size,c,j1);h=a['hold'];order=a['order']
        daily=data(path,'daily')
        for q in ref:
            if q['cost']!=c or q['complete']!='1':continue
            j=coins.index(q['symbol']);l=ds.index(q['start']);e=ds.index(q['end'])
            net=np.r_[0.,np.cumsum(h[l:e,j,11])]
            assert abs(net[-1]-float(q['net']))<1.e-6
            hits=np.flatnonzero((np.maximum.accumulate(net)>1.e-8)&(net<=0.))
            live=bool(len(hits)and hits[0]<e-l)
            t=l+hits[0]if live else None
            lag=ds.index(q['next_signal'])-e if q['next_signal']else None
            if lag is not None:
                rr=ds.index(q['next_signal']);gap=rr-int(q['entry_wait'])
                tx=np.flatnonzero(h[e:rr+1,j,1]>1.e-7)
                assert len(tx) and gap==e+tx[0]
            else:gap=None
            row=dict(cost=c,phase=q['phase'],asset=q['symbol'],number=int(q['i']),start=ds[l],end=ds[e],peak=net.max(),net=net[-1],once=int(net.max()>1.e-8),
                 nonpositive=int(live),exit_only=int(len(hits)>0 and not live),failure=ds[t] if live else None,mark=net[t-l]if live else None,
                 recovery=net[-1]-net[t-l]if live else None,again=int(np.max(net[t-l+1:])>1.e-8)if live else None,won=int(net[-1]>0),
                 release_to_next=lag,first_target=ds[gap]if gap is not None else None,wait=int(q['entry_wait'])if lag is not None else None)
            cases.append(row)
            for k in range(l,e):
                j0=k-l
                detail.append(dict(cost=c,asset=q['symbol'],number=int(q['i']),signal=ds[k],end=ds[k+1],net=net[j0+1],held=h[k,j,0],first_cut=int(q['first_sell']==ds[k]),
                   gains=h[k,j,11],request_buy=order[k,j,0,0],request_sell=order[k,j,1:,0].sum(),cash_sold=order[k,j,1:,2].sum(),exit_left=order[k,j,2,3]))
        for ph,_,_ in spans:
            for asset in ['ALL',*coins]:
                v=[t for t in cases if t['cost']==c and (ph=='all'or t['phase']==ph)and (asset=='ALL'or t['asset']==asset)]
                if not v:continue
                s=[t for t in v if t['nonpositive']];up=[t for t in s if t['won']];lose=[t for t in s if not t['won']]
                ret=[t for t in v if t['wait'] is not None]
                cohorts.append(dict(cost=c,phase=ph,asset=asset,n=len(v),once=sum(x['once'] for x in v),to_loss=sum(x['once']*(1-x['won']) for x in v),
                    at_exit=sum(x['exit_only'] for x in v),alert=len(s),again=sum(x['again']for x in s),won=len(up),lost=len(lose),win=ratio(len(up),len(s)),
                    after=sum(x['recovery'] for x in s),up=sum(x['recovery']for x in up),down=sum(x['recovery']for x in lose),ex_best=sum(x['recovery']for x in s)-max([x['recovery']for x in s]+[0]),
                    next_count=len(ret),late=sum(x['wait']>0 for x in ret),median_idle=np.median([x['release_to_next']for x in ret])if ret else None))
        r=data(ablation,'index')
        with np.load(ablation/'paths.npz')as z:
            legs={q['mode']:z['legs'][i] for i,q in enumerate(r)if q['cost']==c and q['scenario']=='normal'}
        for ph,l,r0 in spans:
            for layer in ['crypto','v7']:
                other='v7'if layer=='crypto'else'crypto'
                part=(legs['both']-legs[other]+legs[layer]-legs['none'])*.5
                change=part[l:r0].sum(0)
                evidence.append(dict(cost=c,phase=ph,layer=layer,total=sum(change),crypto=change[0],v7=change[1],third=change[2]))
            np.testing.assert_allclose(sum(t['total']for t in evidence if t['cost']==c and t['phase']==ph),(legs['both'][l:r0]-legs['none'][l:r0]).sum(),atol=1.e-8)
    for key,rs in [('cases',cases),('path',detail),('summary',cohorts),('credit',evidence)]:rowsave(follow,key+'.csv',rs)
    finish(follow,dict(cases=len(cases),forward=0));print(verified(follow))
if __name__=='__main__':run()
