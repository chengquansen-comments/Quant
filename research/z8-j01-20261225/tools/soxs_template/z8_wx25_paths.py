"""WX25C. Distinguish observable strength from subsequent continuation and recovery."""
from .z8_wx25_flow import *
labels25=['strong','weak','neutralUp','easing','pressure','neutralDown','other']
def configC():
    p=read_json(A25/'protocol.json')
    p.update(strategy_id='Z8.WX25C-outcomes',data_visibility=dict(state=verified(A25),flow=verified(B25),script=digest(Path(__file__))),
       variants={'Z8.WX25C-'+str(i)+'-'+x+'@1.0.0':q for i,q in enumerate(params)for x in ['base','force','roles','joint']})
    p['parameters'].update(check='强基准含仓别、已有敞口、四周期动量与波动及距高。另加四周期B和E、短中长期B变速、快慢差，或全部五行，或全部合并。比较未来上涨先达且守住、先跌且期末仍负、先收复前高且期末正。各状态按共同日期的可用市场等权，控制期按日对三市场合并。方向主张为旺火延续更多，缓和比加压更少反转并更易修复。主窗六组方向和预测差检验分别按63期分块、126期复核，按同日汇总，组内Holm。重复触发只留每条市场序列每H期第一条，另列。',
        note='回调的修复边界是收盘t已知的中周期最高收盘；风险与上行边界对称。t+1已收复也记录为修复，反转须先触及下界且在修复之前、期末仍低于观察起点。先验分类无法涵盖全部行情。历史周月为滚动交易期，不用未收周月。')
    return p
def tag25(O,q,ids):
    f,m,l,h,d=params[q];p=O['px'][:,ids];n=len(p)
    F,M,L=[O['v'+str(i)][:,ids]for i in [f,m,l]]
    hi=np.full_like(p,np.nan);hi[m:]=np.lib.stride_tricks.sliding_window_view(p,m+1,axis=0).max(-1)
    a=F[:,:,3];b=F[:,:,4];up=(L[:,:,7]>0)&(F[:,:,7]>0);down=(L[:,:,7]>0)&(F[:,:,7]<0)
    rising=(a>M[:,:,3])&(b>M[:,:,4])&(a>0);fall=(a<M[:,:,3])&(b<M[:,:,4])
    e=b-np.roll(b,f,axis=0);g=F[:,:,8]
    state=np.select([up&rising,up&fall,up,down&(e>0)&(g>0),down&(e<0)&(g<0),down],np.arange(6),6)
    horizon=np.lib.stride_tricks.sliding_window_view(p[d:],h+1,axis=0)
    r=horizon-horizon[:,:,:1];N=len(r);v=L[:N,:,6]*np.sqrt(h)
    first=lambda mask:np.where(mask,np.arange(h+1),h+1).min(-1)
    pos=first(r>=v[:,:,None]);neg=first(r<=-v[:,:,None]);top=first(horizon>=hi[:N,:,None])
    end=r[:,:,-1];recover=(top<neg)&(end>0);bear=(neg<top)&(end<0)
    y=np.stack([(pos<neg)&(end>0),bear,recover,(neg<pos)&(end<0)],2).astype(float)
    path=np.stack([np.expm1(end),np.expm1(r.min(-1)),np.expm1(r.max(-1)),(top==0)],2)
    signal=np.concatenate([O['v'+str(i)][:,ids,3:5]for i in [f,m,l,252]]+[g[:,:,None],M[:,:,8:9],L[:,:,8:9],(a-M[:,:,3])[:,:,None],(b-M[:,:,4])[:,:,None]],2)
    gap=div(hi-p,L[:,:,6]*np.sqrt(m))
    return state,y,path,signal,gap
def agg25(t,gap):
    # Equal calendar days in the test of a forecast. No missing date is treated as an observation.
    v=np.isfinite(gap);return gap[v].mean()if v.any()else None
def run():
    C25.mkdir(exist_ok=True);freeze(C25,configC());print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));ds=O['dates'];n=len(ds);res=[];models=[];tests=[];paths=[];edges0=[];forms=[];save={}
    for q,(f,m,l,H,d)in enumerate(params):
        splits=list(folds25(n,H,d));t=np.concatenate([b for a,b in splits])
        for alt,ids in enumerate([[0,1,2],[3,1,4]]if q==0 else [[0,1,2]]):
            states,y,path,signal,gap=tag25(O,q,ids)
            if not alt:
                save['state'+str(q)]=states;save['outcome'+str(q)]=y;save['paths'+str(q)]=path
                for length in [505,982,1191]:
                    zz={k:v[:length]for k,v in O.items()if k.startswith('v')or k=='px'}
                    u,_,_,r,g=tag25(zz,q,ids)
                    for a,b in [(states,u),(signal,r),(gap,g)]:np.testing.assert_allclose(a[252:length],b[252:],equal_nan=True)
            for c in cost:
                if alt and c!='main':continue
                base=np.concatenate([features25(O,c,ids),gap[:,:,None]],2)
                functions=np.concatenate([O[c+str(i)][:,:,:5]for i in cycles],2)
                x=[base,np.concatenate([base,signal],2),np.concatenate([base,functions],2),np.concatenate([base,signal,functions],2)]
                pred=np.stack([np.concatenate([fit25(u,y,tr,te)[0]for tr,te in splits])for u in x])
                assert np.isfinite(pred).all()
                err=(pred-y[t])**2
                F=O[c+'power'];net=F[t+d+H]-F[t+d]
                for ph in phases:
                    mask=mask25(t,ph)
                    tag=dict(cost=c,q=q,alt=alt,phase=ph)
                    for j in range(3):
                        if c!='main' or alt:continue
                        for k,label in enumerate(labels25):
                            ix=np.flatnonzero(mask&(states[t,j]==k))
                            if not len(ix):continue
                            for apart in [0,1]:
                                ind=ix if not apart else ix[np.isin(t[ix],disjoint(t[ix],H))]
                                tt=t[ind]
                                res.append(dict(**tag,name=names[j],state=label,apart=apart,n=len(tt),runs=sum(np.diff(np.r_[-3,tt])>1),cont=mean(y[tt,j,0]),bear=mean(y[tt,j,1]),repair=mean(y[tt,j,2]),drop=mean(y[tt,j,3]),ret=mean(path[tt,j,0]),low=mean(path[tt,j,1]),up=mean(path[tt,j,2]),log=mean(net[ind,j])))
                    for cat,pair,metric,direction in [('fire',[0,1],0,1),('turn',[3,4],1,-1),('repair',[3,4],2,1)]:
                        for apart in [0,1]:
                            possible=mask[:,None]&np.isin(states[t],pair)
                            if apart:
                                for j in range(3):possible[:,j]&=np.isin(t,disjoint(t[possible[:,j]],H))
                            sel=[possible&(states[t]==k)for k in pair];target=y[t,:,metric]
                            if not all(r.any()for r in sel):continue
                            # State comparisons have one vote per event-market. Pooled models give each date equal weight.
                            rates=[target[u].mean()for u in sel]
                            edge=dict(**tag,task=cat,apart=apart,n0=sel[0].sum(),n1=sel[1].sum(),a=rates[0],b=rates[1],contrast=direction*(rates[0]-rates[1]),log0=mean(net[sel[0]]),log1=mean(net[sel[1]]))
                            edges0.append(edge)
                            day=possible.sum(1)>0
                            for j,label in enumerate(['base','force','roles','joint']):
                                allerr=err[j,:,:,metric];daily=div((allerr*possible).sum(1),possible.sum(1))
                                mse=daily[day].mean()
                                if not j:ref=daily
                                models.append(dict(**tag,task=cat,apart=apart,model=label,days=day.sum(),error=mse,improve=1-mse/ref[day].mean(),auc=auc(target[possible],pred[j,:,:,metric][possible])))
                                if j==3 and ph=='all' and not q and not alt and not apart:
                                    tests.append(dict(cost=c,task=cat,style='joint',**inference(t[day],(ref-daily)[day])))
                            if not q and not alt and ph=='all'and not apart:
                                null=target[possible].mean();weight=sel[0]/sel[0].sum()-sel[1]/sel[1].sum()
                                diff=(weight*(target-null)).sum(1)*direction
                                tests.append(dict(cost=c,task=cat,style='contrast',**inference(t[day],diff[day])))
                if not q and not alt:
                    save[c+'Pred']=pred;save['i']=t
                    for i,tt in enumerate(t):
                        for j,name in enumerate(names[:3]):
                            paths.append(dict(cost=c,i=tt,day=ds[tt],origin=ds[tt+d],last=ds[tt+d+H],phase=phase_name(tt),name=name,state=labels25[states[tt,j]],cont=y[tt,j,0],bear=y[tt,j,1],repair=y[tt,j,2],ret=path[tt,j,0],low=path[tt,j,1],pnl=net[i,j],**{'flags'+str(L):''.join(str(int(k))for k in O[c+str(L)][tt,j,:5])for L in cycles}))
    for c in cost:holm([r for r in tests if r['cost']==c])
    store(C25/'forecast.npz',**save)
    for k,v in [('segments',res),('contrast',edges0),('forecast',models),('tests',tests),('daily',paths)]:rowsave(C25,k+'.csv',v)
    finish(C25,dict(n=len(paths),forward=0));print(verified(C25))
if __name__=='__main__':run()
