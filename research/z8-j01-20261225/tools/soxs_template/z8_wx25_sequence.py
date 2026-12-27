"""WX25E. Separate position in a trend from fading pressure. Historical falsification."""
from .z8_wx25_review import *
E25=out25('sequence')
def configE():
    p=read_json(D25/'protocol.json')
    p.update(strategy_id='Z8.WX25E-sequence',variants={'Z8.WX25E-'+s+'@1.0.0':s for s in ['first','continued','symmetric','increment','timing']},
        data_visibility=dict(parent=verified(D25),state=verified(A25),paths=verified(C25),script=digest(Path(__file__))))
    p['parameters'].update(retest='WX25D后的反证。对63期上行且近5期下跌，按此前互不重叠5期收益是否已负分首次与连续，首次仅指前一窗口未跌。观察未来21期能否先触及对称正负边界并守住方向，不再要求回到旧高；对照5与63期。将缓和和加压在同一位置内比较，明确不支持的交叉格。急跌和缓跌都保留，单独记录正向半波动扩大或下行半波动下降。另用已知5期涨跌对照此前5期，算上升和下跌的变化来源。',
       extra='检验鲜明方向判断能否在控制既有趋势后产生信息。相同504起点和扩窗，基准含强基准、连续同向年龄、距高、此前5期动量，增量仅加短期与前期正负半波动的相对增量和B、E变化，训练只用已知的同类回落或上涨起点。反证阶段无新仓位，不能用于事后晋级。')
    return p
def run():
    E25.mkdir(exist_ok=True);freeze(E25,configE());print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));a=dict(np.load(C25/'forecast.npz'));rows=[];scores=[];predictions=[]
    s=O['v5'][:,:3];old=np.roll(s,5,axis=0);p=O['px'][:,:3];days=np.arange(len(p))
    age=days[:,None]-np.maximum.accumulate(np.where(np.sign(s[:,:,7])!=np.roll(np.sign(s[:,:,7]),1,axis=0),days[:,None],0),axis=0)
    scale=O['v63'][:,:3,2]
    new=np.stack([(s[:,:,0]-old[:,:,0])/scale,(s[:,:,1]-old[:,:,1])/scale,s[:,:,3]-old[:,:,3],s[:,:,4]-old[:,:,4]],2)
    for q in [0,3,4]:
        S=a['state'+str(q)];Y=a['outcome'+str(q)];R=a['paths'+str(q)]
        f,m,l,h,d=params[q];splits=list(folds25(len(p),h,d));ts=np.concatenate([b for tr,b in splits])
        _,_,_,_,gap=tag25(O,q,[0,1,2])
        for cat,ok in [('rise',S<=2),('pull',(S>=3)&(S<=5))]:
            same=(old[:,:,7]<0)if cat=='pull'else (old[:,:,7]>0)
            for ph in phases:
                u=ts[mask25(ts,ph)]
                for market,ids in [('all',[0,1,2]),('core',[0,1]),('crypto',[0]),('v7',[1]),('third',[2])]:
                    for hist,sel in [('all',ok),('first',ok&~same),('continued',ok&same)]:
                        for label,gate in [('all',ok)]+[(labels25[k],S==k)for k in (range(3)if cat=='rise'else range(3,6))]:
                            i,j=np.nonzero(sel[u]&gate[u]&np.isin(np.arange(3),ids))
                            if not len(i):continue
                            t=u[i]
                            rows.append(dict(H=h,phase=ph,name=market,side=cat,history=hist,state=label,n=len(i),dates=len(np.unique(t)),
                                prior=mean(old[t,j,7]),now=mean(s[t,j,7]),age=mean(age[t,j]+1),gap=mean(gap[t,j]),
                                plus=mean(new[t,j,0]>0),minus=mean(new[t,j,1]<0),up=mean(Y[t,j,0]),down=mean(Y[t,j,3]),ret=mean(R[t,j,0]),low=mean(R[t,j,1]),peak=mean(R[t,j,2]),repair=mean(Y[t,j,2]),bear=mean(Y[t,j,1])))
            for c in cost:
                b=np.concatenate([features25(O,c),gap[:,:,None],np.log1p(age)[:,:,None],old[:,:,5:6]],2)
                allrows=[];truth=Y[:,:,[0,3]]
                for tr,te in splits:
                    ti,tj=np.nonzero(ok[tr]);si,sj=np.nonzero(ok[te])
                    if not len(si):continue
                    i=np.r_[tr[ti],te[si]];j=np.r_[tj,sj];idx=np.arange(len(i));r=idx[:len(ti)];v=idx[len(ti):]
                    probs=[]
                    for z in [b,np.concatenate([b,new],2)]:
                        probs.append(fit25(z[i,j][:,None,:],truth[i,j][:,None,:],r,v)[0][:,0])
                    allrows.append(np.c_[i[v],j[v],truth[i[v],j[v]],probs[0],probs[1]])
                out=np.vstack(allrows);i,j=out[:,:2].astype(int).T
                for k,target in enumerate(['up','down']):
                    y=out[:,2+k];x=out[:,4+k];z=out[:,6+k]
                    for ph in phases:
                        for market in ['all','core']:
                            use=mask25(i,ph)&((j<2)if market=='core'else True)
                            aa=(y[use]-x[use])**2;bb=(y[use]-z[use])**2
                            scores.append(dict(cost=c,H=h,phase=ph,mode=cat,name=market,target=target,n=use.sum(),base=aa.mean(),new=bb.mean(),gain=1-bb.mean()/aa.mean(),auc0=auc(y[use],x[use]),auc1=auc(y[use],z[use])))
                if q==0:
                    for r in out:predictions.append(dict(cost=c,side=cat,day=O['dates'][int(r[0])],name=names[int(r[1])],up=r[2],down=r[3],refUp=r[4],refDown=r[5],newUp=r[6],newDown=r[7]))
    for k,v in [('sequence',rows),('scores',scores),('paths',predictions)]:rowsave(E25,k+'.csv',v)
    finish(E25,dict(rows=len(rows),forward=0));print(verified(E25))
if __name__=='__main__':run()
