"""WX27D / WX28E. Test equal-volume direction against known price sign and account functions."""
from .z8_wx27_support_r2 import *
end27=folder27('wx28-review')
def configH():
    p=read_json(extra27/'protocol.json')
    p.update(strategy_id='Z8.WX27D-WX28E-check',strategy_version='1.0.0',variants={'Z8.WX27D-WX28E-'+k+'@1.0.0':k for k in ['price','direction','functions','both','withdraw']},
        data_visibility=dict(source={v.name:verified(v)for v in [raw27,events27,events28,walk27,report27,extra27]},code=digest(Path(__file__))))
    p['parameters'].update(challenge='看到放量转负的条件风险后，冻结事后反证。高位放量且前一等额段为正时，先按当下常规5共同期动量正负切分，比较同号内当前等额转负和仍正的差异。连续回落按常规5期跌幅较前5期是否缩小切分。每个方向分别列五行活动、样本覆盖与21期结果。按相同训练期比较价格和计时基准、等额符号、过去5和21期五行功能、二者增量。强基准含固定期方向、推进变化、成交速度、行业波动与位置。全体训练，限制条件仅用于检验。三个增量对照乘3个任务及价格与分仓两类，主压分别校正。仅观察。')
    return p
def run():
    end27.mkdir(exist_ok=True);freeze(end27,configH());print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));z=dict(np.load(raw27/'state.npz'));ds=O['dates']
    _,t,h,d,Y,path,masks,group,S,gap=get27(O,z,'money',0)
    W=z['money'];r=O['v5'][:,:3,7];before=np.roll(r,5,axis=0)
    tasks=[('fire',masks['strong']|masks['weak'],masks['strong'],r>before,0),
      ('top',masks['broken']|masks['stall']|masks['run'],masks['broken'],r<0,3),
      ('bottom',masks['absorb']|masks['relay'],masks['absorb'],r>before,2)]
    rows=[];scores=[];tests=[];times=[];folds=list(folds25(len(ds),21,1))
    for c in cost:
        roles=np.concatenate([O[c+str(v)][:,:,:5]for v in (5,21)],2)
        P0=O[c+'power'];pnl=P0[22:]-P0[1:-21]
        control=np.concatenate([features25(O,c),gap[:,:,None],v26.indicators(O['px'][:,:3],0)[:,:,[0,4,5]],W[:,:,[5,6,9,10]],np.log(W[:,:,3:4]),before[:,:,None]],2)
        flags=np.stack([q[2] for q in tasks],2)
        fixed=np.stack([q[3] for q in tasks],2)
        ref=np.concatenate([control,fixed],2)
        X=[ref,np.concatenate([ref,flags],2),np.concatenate([ref,roles],2),np.concatenate([ref,flags,roles],2)]
        y=np.concatenate([Y,(pnl[:,:,None]>0)],2)
        pred=np.stack([np.concatenate([fit25(x,y,tr,te)[0]for tr,te in folds])for x in X])
        for key,active,sign,standard,k in tasks:
            for scope,jj in [('all',[0,1,2]),('core',[0,1]),('crypto',[0]),('v7',[1]),('third',[2])]:
                for ph in phases:
                    tag=dict(cost=c,scope=scope,phase=ph,task=key)
                    ok=active[t]&mask25(t,ph)[:,None]&np.isin(np.arange(3),jj)
                    for s in [0,1]:
                        for fix in [-1,0,1]:
                            u=ok&(sign[t]==s)&((standard[t]==fix)if fix>=0 else True)
                            if not u.any():continue
                            rows.append(dict(**tag,sign=s,fixed=fix,n=u.sum(),rate=mean(Y[t,:,k][u]),ret=mean(path[t,:,0][u]),low=mean(path[t,:,1][u]),log=mean(pnl[t][u]),**dict(zip(['water','wood','fire','earth','metal'],roles[t][u][:,:5].mean(0)))))
                    for task0,index in [('market',k),('leg',4)]:
                        loss=(pred[:,:,:,index]-y[t,:,index])**2
                        for apart in [0,1]:
                            u=ok.copy()
                            if apart:
                                for j in jj:u[:,j]&=np.isin(t,disjoint(t[u[:,j]],h))
                            days=u.any(1)
                            if not days.any():continue
                            err=(loss[:,days]*u[days]).sum(2)/u[days].sum(1)
                            for base,full in [(0,1),(0,2),(2,3)]:
                                spec=dict(**tag,target=task0,apart=apart,base=base,full=full)
                                scores.append(dict(**spec,n=u.sum(),days=days.sum(),gain=1-err[full].mean()/err[base].mean()))
                                if not apart and scope=='all'and ph=='all':
                                    tests.append(dict(**spec,**inference(t[days],err[base]-err[full])))
    for c in cost:holm([r for r in tests if r['cost']==c])
    for k,a in [('strata',rows),('increment',scores),('blocks',tests)]:rowsave(end27,k+'.csv',a)
    finish(end27,dict(forward=0,tests=len(tests)));print(verified(end27))
if __name__=='__main__':run()
