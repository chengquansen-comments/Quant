"""WX27B / WX28A. Freeze conditional contrasts before reading any outcomes."""
from .z8_wx27_state import *
comparisons={'fire':('strong','weak',0),'stall':('stall','run',3),'bottom':('absorb','relay',2)}
def specE(task):
    p=read_json(raw27/'protocol.json');id='WX27B'if task=='fire'else 'WX28A'
    p.update(strategy_id='Z8.'+id+'-states',data_visibility=dict(source=verified(raw27),labels=verified(C25),code=digest(Path(__file__))),
        variants={'Z8.'+id+'-'+k+'@1.0.0':k for k in grids+['h5','h63','lag2']})
    p['parameters'].update(detail='放量滞涨只计前一等额段上涨、本段仍正但推进变慢；转负单列。承接与中继都须连续两段固定五期跌、两段等额也跌。真正修复须后来收复旧高且期末正。主动卖压确认另要求两段5日中最近的主动差为负并较前段更负。分层按63期、252期方向、WX25既有力量和原J01五行功能。全市场统计为每个市场起点等权，验证模型则按日等权。去重同时保留两类合并后第一个可用起点，不能把同一次行情全部当独立。')
    return p
def settings():
    return [(k,0)for k in grids]+[('money',q)for q in [3,4,5]]
def get27(O,z,mode,q):
    ids=[3,1,4]if mode=='fixed'else [0,1,2]
    S,Y,path,_,gap=tag25(O,q,ids)
    f,m,l,h,d=params[q]
    p=O['px'][:,ids];a=z[mode];n=len(p)
    hi=np.full_like(p,np.nan);lo=hi.copy()
    win=np.lib.stride_tricks.sliding_window_view(p,64,axis=0)
    hi[63:]=win.max(-1);lo[63:]=win.min(-1)
    high=np.roll(p-(hi+lo)/2,5,axis=0)>=0
    prior=np.roll(O['v5'][:,ids,7],5,axis=0);recent=O['v5'][:,ids,7]
    rising=O['v63'][:,ids,7]>0
    fire=rising&(recent>0);top=rising&(prior>0)&high&(a[:,:,6]>0)
    down=(recent<0)&(prior<0)
    pos=a[:,:,0]>0;inc=a[:,:,2]>0;prev=a[:,:,1]>0
    higher=pos&prev&inc;slower=pos&prev&~inc
    recover=(~pos)&(~prev)&inc;push=(~pos)&(~prev)&~inc
    active=(a[:,:,7]<0)&(a[:,:,7]<=a[:,:,8])
    masks=dict(strong=fire&higher,weak=fire&slower,fireRest=fire&~(higher|slower),run=top&higher,stall=top&slower,
        broken=top&prev&~pos,topRest=top&~prev,absorb=down&recover,relay=down&push,other=down&~(recover|push))
    for k in masks:masks[k]&=np.isfinite(a[:,:,0])
    groups=dict(all=np.ones_like(pos),up63=rising,down63=~rising,up252=O['v252'][:,ids,7]>0,down252=O['v252'][:,ids,7]<0,heavy=a[:,:,6]>0,sell=active,priorStrong=S==0,priorWeak=S==1)
    t=np.concatenate([te for _,te in folds25(n,h,d)]);t=t[t<=1292]
    return ids,t,h,d,Y,path,masks,groups,S,gap
def study(task):
    folder=events27 if task=='fire'else events28
    folder.mkdir(exist_ok=True);freeze(folder,specE(task));print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));z=dict(np.load(raw27/'state.npz'));ds=O['dates']
    states=[];history=[];contrast=[]
    for mode,q in settings():
        ids,t,h,d,Y,path,masks,groups,S,gap=get27(O,z,mode,q)
        base=mode=='money'and q==0
        W=z[mode];power=O['mainpower'];L=power[t+d+h]-power[t+d]
        cap=O['maingross'][t];logS=O['stresspower'][t+d+h]-O['stresspower'][t+d]
        y=np.concatenate([Y[t],path[t,:,:3],L[:,:,None],logS[:,:,None],cap[:,:,None],W[t,:,:7],O['main5'][t,:,:5]],axis=2)
        fields='up bear repair down ret minimum maximum pnl stress gross current prior delta days priorDays speed rel water wood fire earth metal'.split()
        for scope,js in [('all',[0,1,2]),('core',[0,1]),('crypto',[0]),('v7',[1]),('third',[2])]:
            if mode=='sell'and scope!='crypto':continue
            for ph in phases:
                pool=mask25(t,ph)[:,None]&np.isin(np.arange(3),js)
                for part,filter0 in groups.items():
                    if part!='all' and (not base or part=='sell'and scope!='crypto'):continue
                    ok=pool&filter0[t];tag=dict(mode=mode,q=q,scope=scope,phase=ph,part=part)
                    for k,v in masks.items():
                        if (task=='fire')==(k in ['absorb','relay','other']):continue
                        use=ok&v[t]
                        if not use.any():continue
                        i,j=np.nonzero(use)
                        count=sum(len(disjoint(t[i[j==jj]],h))for jj in js)
                        states.append(dict(**tag,state=k,n=len(i),dates=len(set(i)),spaced=count,**dict(zip(fields,y[use].mean(0)))))
                        if base and scope=='all'and ph=='all'and part=='all':
                            for a,b in zip(i,j):
                                u=t[a];history.append(dict(i=u,day=ds[u],origin=ds[u+d],last=ds[u+d+h],market=names[b],phase=phase_name(u),state=k,oldState=labels25[S[u,b]],**dict(zip(fields,y[a,b]))))
                    for key,(A,B,index)in comparisons.items():
                        if (key=='bottom')!=(task=='bottom'):continue
                        left=ok&masks[A][t];right=ok&masks[B][t]
                        if not(left.any()and right.any()):continue
                        for ap in [0,1]:
                            eligible=left|right
                            if ap:
                                for j in js:eligible[:,j]&=np.isin(t,disjoint(t[eligible[:,j]],h))
                            a=left&eligible;b=right&eligible
                            if not (a.any()and b.any()):continue
                            x=y[:,:,index];use=(a|b).any(1)
                            delta=((x-x[a|b].mean())*(a/a.sum()-b/b.sum())).sum(1)
                            info=inference(t[use],delta[use]) if base and ph=='all'and part=='all'and not ap else {}
                            contrast.append(dict(**tag,task=key,apart=ap,n0=a.sum(),n1=b.sum(),rate0=x[a].mean(),rate1=x[b].mean(),difference=x[a].mean()-x[b].mean(),ret=y[a,4].mean()-y[b,4].mean(),pnl=L[a].mean()-L[b].mean(),
                                **{k:info.get(k)for k in ['p63','p126','drop3','blocks','top3']}))
    for n,r in [('states',states),('signals',history),('contrast',contrast)]:rowsave(folder,n+'.csv',r)
    finish(folder,dict(n=len(history),forward=0));print(verified(folder))
if __name__=='__main__':study('fire');study('bottom')
