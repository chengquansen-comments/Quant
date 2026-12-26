"""Conditional HYPE diagnostics and identical-clock peer checks. No trading rules."""
from .z8_jd01_run import *
special=root.with_name('z8-jd05-hype_20261226')
def run():
    special.mkdir(exist_ok=True)
    p=read_json(runpath/'protocol.json')
    p.update(strategy_id='Z8.JH-compare',variants={'Z8.JH-peers@0.1.0':'共同钟对照','Z8.JH-holding@0.1.0':'持仓条件'},
       data_visibility=dict(source=verified(scan),results=verified(runpath),code=digest(Path(__file__))),
       scoring='事后诊断。HYPE入篮后与同期BTC、ETH、SOL比较，标记价完整原生日线对数收益，5/21、10/42、21/63。HYPE相对ETH与SOL。区分下行抬升与上行衰减两类背离，记录条件首日至随后5、10、21共同期收益，按每组去重叠，同组剔除最大绝对值。J01目标非零与全体分开；归属期净现金含仓位变化。真实成交以主体账本为准。')
    freeze(special,p)
    ds,tapes,px=markets();days,_,loc=tapes['hype'];a=hstart
    z=dict(np.load(runpath/'paths.npz'))
    idx={(r['cost'],r['key']):i for i,r in enumerate(data(runpath,'metrics'))if r['scenario']=='normal'}
    obs=[];sums=[];net=[];groups0=[]
    for c in cost:
        ref=idx[c,j1]
        with np.load(inp/(c+'.npz'))as book:
            weights=book['dyn25'][0]
        for market,(dates,log,mapping)in tapes.items():
            l=a if market in ('hype','relative')else 0
            gold=aligned((dates,log,mapping),grids[0],bool(l))
            if market=='crypto':cash=z['book'][ref,:,1]
            elif market=='v7':cash=z['book'][ref,:,2]
            else:cash=z['coinp'][ref,:,3]
            for kind in ['top','bottom','high','low','accel','hot','multitop','multibottom']:
                flag=gold[0][kind]if not kind.startswith('multi')else np.stack([g[kind[5:]]for g in gold]).sum(0)>=2
                for phase,m,h in spans:
                    m=max(m,l)
                    ids=[]
                    for i in runs(flag[m:h])+m:
                        if i+5<=h and (not ids or i>=ids[-1]+5):ids.append(i)
                    val=[cash[i:i+5].sum()/size for i in ids]
                    net.append(dict(cost=c,market=market,signal=kind,phase=phase,count=len(ids),mean=np.mean(val)if ids else None,win=np.mean(np.array(val)>1.e-10)if ids else None,zero=sum(abs(q)<1.e-10 for q in val)))
        for j,leg in enumerate(coins):
            x=px[j];ret=np.diff(x);r=ret[loc[a]:loc[-1]]
            if c=='main':
                peer=px[1:3].mean(0)
                sums.append(dict(asset=leg,days=len(r),total=np.expm1(r.sum()),std=r.std(ddof=1),u=np.sqrt(np.mean(r.clip(0)**2)),d=np.sqrt(np.mean(np.minimum(r,0)**2)),big=sum(abs(np.expm1(r))>=.1),worst=np.expm1(r.min()),best=np.expm1(r.max()),dd=np.max(1-np.exp(x[loc[a]:]-np.maximum.accumulate(x[loc[a]:])))))
            for g,(fast,slow)in enumerate(grids[0]):
                m=indicator(x,fast,slow);on=lambda k:m[k][loc]
                falling=on('d')>lag(m['d'],fast)[loc]
                rising=on('u')>lag(m['u'],fast)[loc]
                labels=dict(top=on('top'),bottom=on('bottom'),hot=on('hot'),accel=on('accel'),otherbull=(on('spread')>0)&~on('top'),otherbear=(on('spread')<0)&~on('bottom'),
                    topD=on('top')&falling,topFade=on('top')&~falling,bottomU=on('bottom')&rising,bottomFade=on('bottom')&~rising)
                for kind,flag in labels.items():
                    for held in [0,1]:
                        mask=flag&(weights[:,j]>1.e-10)if held else flag
                        for n in [5,10,21]:
                            ids=[]
                            for i in runs(mask[a:-1])+a:
                                if i+n<len(ds)and(not ids or i>=ids[-1]+n):ids.append(i)
                            series=np.array([x[loc[i+n]]-x[loc[i]]for i in ids])
                            cash=[z['coinp'][ref,i:i+n,j].sum()/size for i in ids]
                            v=np.expm1(series)
                            item=dict(cost=c,asset=leg,scale=g,kind=kind,nonzero=held,n=n,count=len(ids),mean=None,median=None,win=None,exbest=None,net=None,excess=None)
                            if ids:
                                item.update(mean=v.mean(),median=np.median(v),win=np.mean(v>0),net=np.mean(cash),exbest=np.mean(np.delete(v,np.argmax(abs(v))))if len(v)>1 else None)
                                if leg=='HYPE':
                                    benchmark=px[1:3].mean(0)
                                    item['excess']=np.mean(np.expm1(series-[benchmark[loc[i+n]]-benchmark[loc[i]]for i in ids]))
                            groups0.append(item)
                            if leg=='HYPE' and n==5 and not g:
                                obs.extend(dict(cost=c,kind=kind,nonzero=held,start=ds[i],end=ds[i+n],cut=days[loc[i]],target=weights[i,j],change=v[t],net=cash[t])for t,i in enumerate(ids))
    family=[j1]+[k for k in new if '.JH'in k or 'relative'in k or 'shortvol'in k]
    mat={c:np.column_stack([np.diff(z['nav'][idx[c,k],a:])/z['nav'][idx[c,k],a:-1]for k in family])for c in cost}
    pb={n:gate.audit.pbo(mat,n,family)['pbo']for n in [6,8]}
    for name,r in [('peers',sums),('groups',groups0),('sample',obs),('cash',net)]:rowsave(special,name+'.csv',r)
    finish(special,dict(count=len(obs),family=family,pbo={str(k):float(v)for k,v in pb.items()},forward=0));print(verified(special))
if __name__=='__main__':run()
