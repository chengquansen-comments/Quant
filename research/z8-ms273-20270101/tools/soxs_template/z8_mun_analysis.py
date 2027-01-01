"""Feasible constant interventions and unattainable perfect-block bounds. No strategy selection."""
from .z8_mun_runs_r1 import *
from . import z8_mun_math as lab
import math
from collections import defaultdict
windowsP=['actual','dual','post','earlyClean','late','native94']
def measure(x,y,l,h):
    years=(days[h]-days[l])/365.25
    nav=x['nav'][l:h+1];r=np.diff(nav)/nav[:-1]
    ref=y['nav'][l:h+1];r0=np.diff(ref)/ref[:-1]
    cal=x['cal'][days[l]:days[h]+1];dd=1-cal/np.maximum.accumulate(cal)
    cm=max(1-nav/np.maximum.accumulate(nav))
    p=nav[-1]/nav[0];ann=p**(1./years)-1.
    v=p/(ref[-1]/ref[0])-1.
    n=int(np.ceil(.05*len(r)))
    return dict(multiple=p,cagr=ann,dd=max(dd),calmar=ann/cm,cmDD=cm,vol=r.std(ddof=1)*252**.5,rms=np.mean(dd**2)**.5,n20=int(sum(u>=.20 for u in np.maximum.reduceat(dd,np.where(dd<1e-12)[0]))),d20=int((dd>=.20).sum()),longest=int(np.max(np.diff(np.r_[np.where(dd<1.e-12)[0],len(dd)]))-1),es=-np.sort(r)[:n].mean(),sameTail=-r[np.argsort(r0)[:n]].mean(),worst=min(r),relative=v,gross=x['rows'][l:h,3].mean(),turn=sum(x['turn'][l:h])/years)
def fixed(x,y,l,h,k):
    q=measure(x,y,l,h)
    s=slice(l-cut,h-cut)
    flow=x['rows'][l:h,:3];dx=flow-y['rows'][l:h,:3]
    book=x['book'][s];orders=x['order'][s,1:]
    asks=orders[:,:,0].sum(1);fills=orders[:,:,1].sum(1)
    log=np.diff(np.log(x['nav'][l:h+1]/y['nav'][l:h+1]))
    use=x['act'][s] if k!='base'else np.zeros((h-l,12))
    quote=x['quoted'][s]if k!='base'else np.zeros((h-l,3))
    active=(abs(use[:,5])>1.e-11)|(quote[:,1]>0)
    consumed=use[:,5]
    holding=abs(x['core'][s]).sum(1)
    phases0=clock()[s,1]
    gap=abs(x['prior'][s])-abs(x['third'][s])
    q.update(actions=int(active.sum()),applied=abs(consumed).sum(),avgApplied=abs(consumed).sum()/max(1,int(active.sum())),quoteEdits=quote[:,1].sum(),quoteAttempts=quote[:,0].sum(),meanHeld=holding.mean(),saleOrder=asks.sum(),saleFill=fills.sum(),exit=fills.sum()/max(1.e-10,asks.sum()),left=asks.sum()-fills.sum(),oldDays=sum(gap>1.e-8),fees=book[:,[14,16,17]].sum(),funding=book[:,15].sum(),pressure=max(x['pressure'][s]),heavy=max(x['heavy'][s]),alerts=sum(x['pressure'][s]>=1.),exceed=sum(np.maximum(x['pressure'][s],x['heavy'][s])>2.),net=dx.sum()*S,crypto=dx[:,0].sum()*S,semi=dx[:,1].sum()*S,third=dx[:,2].sum()*S)
    for n,name in enumerate(['repair','expansion','fade','fall']):
        mask=phases0==n
        q[name+'N']=int(mask.sum());q[name+'Log']=log[mask].sum()
        q[name+'Held']=holding[mask].mean()if mask.any()else None
    return q
def intervals(paths,l,h,width):
    spans=lab.blocks(l,h,width,breaks)
    assert spans[0][0]==l and spans[-1][1]==h
    mat=np.stack([np.diff(np.log(x['nav']))for x in paths])
    vals=np.column_stack([mat[:,i:j].sum(1)for i,j in spans])
    return spans,vals-vals[0:1]
def upper(paths,l,h,spans,D,base,tag):
    y=(days[h]-days[l])/365.25
    cals=[np.array([x['cal'][days[i]:days[j]+1]for x in paths])for i,j in spans]
    gain,conserve=lab.envelope(cals)
    baseLog=math.log(base['multiple'])
    limit=gain(base['dd'])
    ann=lambda g:math.expm1(g/y)
    cagr=ann(limit)
    floor=conserve(baseLog)
    assert limit>=baseLog-1.e-9 and floor<=base['dd']+1.e-8
    loss=[np.array([1.-x['nav'][i+1:j+1]/x['nav'][i:j]for x in paths])for i,j in spans]
    tail=lab.best_es(loss,int(np.ceil((h-l)*.05)))
    rms=lab.min_rms(cals)
    assert tail<=base['es']+1e-10 and rms<=base['rms']+1e-9
    orders=np.stack([x['order'][:,1:,:2].sum(1)for x in paths])
    parts=np.stack([orders[:,i-cut:j-cut].sum(1)for i,j in spans])
    bestFill=lab.best_ratio(parts)
    states=clock()[l-cut:h-cut,1]
    r0=np.stack([np.diff(np.log(x['nav'][l:h+1]))for x in paths])
    masked=lambda phase:sum((r0[:,i-l:j-l]-r0[0:1,i-l:j-l])[:,states[i-l:j-l]==phase].sum(1).max()for i,j in spans)
    fixedbest=max(D.sum(1))
    assert D.max(0).sum()+1.e-9>=limit-baseLog
    return dict(**tag,baseline=base['cagr'],baseDD=base['dd'],baseES=base['es'],baseRMS=base['rms'],baseExit=base['exit'],staticBestAnn=ann(baseLog+fixedbest)-base['cagr'],bestAnn=ann(baseLog+D.max(0).sum())-base['cagr'],protectedAnn=cagr-base['cagr'],floorDD=base['dd']-floor,rmsRoom=base['rms']-rms,tailRoom=base['es']-tail,exitRoom=bestFill-base['exit'],repairLog=masked(0),expansionLog=masked(1))
def run():
    if sealed(analysisC):return
    assert all(sealed(t)for t in (planC,parityC,rawC,matchC))
    freeze(analysisC,[rawC,matchC,planC],dict(choice='按关、轻、边界三条完整净路径作独立分块，63共同期和末尾余段。逐块事后取净对数收益最好者。双成本共同动作取每块两成本中较小的相对对数收益，再在三动作中取大。不是两成本独立最优，更不能与其他行相加。',bounds='以日历高水位除当前净值及累计对数收益为状态，保留非支配状态。先解回撤不增加的最大年化，再二分年化不降的最小最大回撤。独立求回撤均方根最小、5%尾损最小和退出率最大，不可同时实现。固定账本片段交接不扣调仓成本、库存与资金反馈，非全局可交易上界。用648条小样本穷举自检。',other='实际每档净路径按全窗、去代理、前后段、后487和94观察，对比同口径母体。盘中风险含分钟加密、半导体及第三仓义务，非全部盘中价格。'))
    try:
        checks=lab.validate()
        tab=defaultdict(list);matches=table(matchC,'summary')
        for b in anchors:
          for mode in modes:
            p=rawC if mode=='raw'else matchC
            pools={c:{k:load(file(p,c,b,k)) for k in ['base',*variants]}for c in costs}
            for c,paths in pools.items():
                y=paths['base']
                for k,x in paths.items():
                    for i,v in enumerate(x['nav']):tab['nav'].append(dict(ref=b,mode=mode,cost=c,key=k,day=dates[i],nav=v))
                    for ph in ['full',*windowsP]:
                        l,h=phases[ph]
                        tag=dict(ref=b,mode=mode,cost=c,key=k,phase=ph)
                        tab['basic'].append(dict(**tag,**measure(x,y,l,h)))
                        if ph=='full':continue
                        q=fixed(x,y,l,h,k)
                        z0=fixed(y,y,l,h,'base')
                        tags=['cagr','dd','calmar','es','sameTail','rms','n20','d20','exit','left','fees','funding','pressure','alerts','gross','meanHeld','turn']
                        tab['constant'].append(dict(**tag,**q,**{'d_'+name:q[name]-z0[name]for name in tags}))
                        if k=='base':continue
                        deltas=np.diff(np.log(x['nav']/y['nav']))
                        totals=[deltas[i:j].sum()for i,j in lab.blocks(l,h,0,breaks)]
                        pos=sorted([v for v in totals if v>1e-10],reverse=True)
                        bywin={}
                        for width in (126,252):
                            t=rb.windows(dates[l:h+1],x['nav'][l:h+1],y['nav'][l:h+1],width,False)
                            bywin['n'+str(width)]=t['count'];bywin['wins'+str(width)]=t['wins']
                        tab['stability'].append(dict(**tag,positive=len(pos),negative=sum(v<-1e-10 for v in totals),top1=pos[0]/sum(pos)if pos else None,top3=sum(pos[:3])/sum(pos)if pos else None,removed1=np.expm1(sum(totals)-sum(pos[:1])),removed3=np.expm1(sum(totals)-sum(pos[:3])),**bywin))
                a=paths['264E1']['act'][:,5];d=paths['265K1']['act'][:,5]
                both=(abs(a)>1e-11)&(abs(d)>1e-11)
                tab['overlap'].append(dict(ref=b,mode=mode,cost=c,earth=sum(abs(a)>1e-11),metal=sum(abs(d)>1e-11),both=sum(both),nominal=np.minimum(abs(a),abs(d)).sum()))
                for k in variants:
                    delta=np.diff(np.log(paths[k]['nav']/y['nav']))[cut:]
                    for i,band in enumerate([5,21,42]):
                        for state in range(4):
                            mask=clock()[:,i]==state
                            tab['cycle'].append(dict(ref=b,mode=mode,cost=c,key=k,fast=band,state=state,n=sum(mask),netLog=delta[mask].sum()))
            for el in elements:
                codes=['base',el+'1',el+'2']
                for ph in windowsP:
                    l,h=phases[ph];years=(days[h]-days[l])/365.25
                    for width in (1,21,63,126,0):
                        mats=[]
                        for c in costs:
                            paths=[pools[c][k]for k in codes];spans,D=intervals(paths,l,h,width)
                            tag=dict(ref=b,mode=mode,cost=c,element=el,phase=ph)
                            y=paths[0];base=fixed(y,y,l,h,'base')
                            level=base['cagr']+1
                            if width==63:
                                tab['frontier'].append(upper(paths,l,h,spans,D,base,tag))
                                for i,(left,right) in enumerate(spans):
                                    tab['blocks'].append(dict(**tag,start=dates[left],end=dates[right],light=D[1,i],full=D[2,i],best=D[:,i].max(),action=int(D[:,i].argmax())))
                            best=D.max(0)
                            tab['hindsight'].append(dict(**tag,width=width,n=len(spans),positive=sum(best>1e-10),bestLog=best.sum(),annRoom=level*np.expm1(best.sum()/years),top3=sum(sorted(best)[-3:])/best.sum()if best.sum()>1e-10 else None))
                            mats.append(D)
                        joint=np.minimum(*mats)
                        value=joint.max(0);plus=sum(value)
                        tab['common'].append(dict(ref=b,mode=mode,element=el,phase=ph,width=width,n=len(spans),agree=sum(value>1e-10),jointLog=plus,jointTerminal=np.expm1(plus),netNo3=np.expm1(plus-sum(sorted(value)[-3:])),top3=sum(sorted(value)[-3:])/plus if plus>1e-10 else None))
        for f,rows in tab.items():csvout(analysisC,f,rows)
        end(analysisC,tests=checks,valid=sum(int(v['match'])for v in matches),total=len(matches))
    except Exception:fail(analysisC);raise
if __name__=='__main__':run()
