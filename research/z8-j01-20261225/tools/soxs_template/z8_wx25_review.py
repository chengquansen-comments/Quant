"""WX25D. Conditional tests for exposure persistence, mixed markets and sampling alignment."""
from .z8_wx25_paths import *
def configD():
    p=read_json(C25/'protocol.json')
    p.update(strategy_id='Z8.WX25D-challenge',variants={'Z8.WX25D-'+s+'@1.0.0':s for s in ['occupied','persistence','peer','offset','phase','payoff','age','divergence']},
        data_visibility=dict(source={v.name:verified(v)for v in [A25,B25,C25]},code=digest(Path(__file__))))
    p['parameters'].update(post='已知WX25B和C结论后冻结反证。火生土另控是否空仓、持仓持续度、过去21期土与过去21期名义均值。用下一独立五期的是否保住峰值、盈利、实质回吐及是否参与分开看。比较历史扩窗基准、增强控制组以及加入火的增量。加密与第三仓有无仓位分列，V7始终有目标。主压分开。缺证不补。',
       paths='原状态不改。21种非重叠日历起点分别重算，以市场等权复核。按同市场同历史段，配对同向短期收益与波动规模、距21高点、63及252期动量、当前连续同向天数相近的其他起点，间隔至少21期，每个起点取三个邻居，缺少时跳过。配对后是描述性反证。另分两核心及第三仓，固定日历起点，记录站回前高、平均下探与对称先跌。控制反转和回调在同一位置的选择偏差。',
       age='短期相对力量下降可能只是旧涨幅离开窗口。把过去5期和此前5期收益的正负能量、推进效率移动方向单列；观察在去掉第三仓、用相同日历起点和同风险位置对照后原方向是否保留。未搜索新阈值。')
    return p
def persistence25(O,c,out,eff):
    X=features25(O,c);gross=O[c+'gross'];mask=gross>1.e-10
    def ma(v):return np.vstack([np.zeros((20,3)),np.lib.stride_tricks.sliding_window_view(v,21,axis=0).mean(-1)])
    s=O[c+'21'];t=O[c+'5'];y=t[6:,:,3:4]
    main=np.concatenate([X,t[:,:,3:4]],2);extra=np.stack([mask,ma(mask),ma(gross),s[:,:,3],s[:,:,9]],2)
    folds=list(folds25(len(X),5,1));ts=np.concatenate([te for tr,te in folds])
    for length in [5,21]:
        fire=O[c+str(length)][:,:,2:3]
        for mode,b in [('base',main),('held',np.concatenate([main,extra],2))]:
            p=[np.concatenate([fit25(z,y,tr,te)[0]for tr,te in folds])[:,:,0]for z in [b,np.concatenate([b,fire],2)]]
            obs=y[ts,:,0];loss=(obs-p[0])**2;delta=loss-(obs-p[1])**2
            for ph in phases:
                f=mask25(ts,ph)
                for j,name in enumerate(['crypto','v7','third','all']):
                    for flag in ['every','active','empty']:
                        a=np.broadcast_to(f[:,None],obs.shape).copy()
                        if j<3:a&=(np.arange(3)==j)
                        if flag!='every':a&=mask[ts]==(flag=='active')
                        if not a.any():continue
                        pos=fire[ts,:,0]>0
                        out.append(dict(cost=c,phase=ph,mode=mode,L=length,market=name,flag=flag,n=a.sum(),on=(a&pos).sum(),
                            gain=delta[a].mean(),improve=ratio(delta[a].mean(),loss[a].mean()),yes=mean(obs[a&pos]),no=mean(obs[a&~pos])))
            if length==21 and mode=='held':
                for ph in phases:
                    f=mask25(ts,ph);b0=t[ts+6]
                    for flag in ['every','active','empty']:
                        valid=f[:,None]&(mask[ts] if flag=='active'else ~mask[ts]if flag=='empty'else np.ones_like(mask[ts]))
                        for on in [0,1]:
                            idx=valid&(fire[ts,:,0]==on)
                            paths=np.stack([O[c+'power'][ts+1+j]-O[c+'power'][ts+1]for j in range(6)],-1)
                            peak=paths.max(-1);end=paths[:,:,-1]
                            ex=idx&(peak>1.e-10)
                            if idx.any():eff.append(dict(cost=c,phase=ph,flag=flag,fire=on,n=idx.sum(),earth=mean(obs[idx]),peak=mean(peak[idx]>1.e-10),
                                conditional=mean(obs[ex]),positive=mean(end[idx]>1.e-10),give=mean((peak-end)[idx]),profit=mean(end[idx]),low=mean(paths.min(-1)[idx])))
def run():
    D25.mkdir(exist_ok=True);freeze(D25,configD());print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));a=dict(np.load(C25/'forecast.npz'))
    held=[];retained=[];pair=[];offset=[];origin=[];mix=[];age=[]
    for c in cost:persistence25(O,c,held,retained)
    t=a['i'];S=a['state0'];y=a['outcome0'];path=a['paths0']
    for ph in phases:
        u=t[mask25(t,ph)]
        for task,cases,k,sgn in [('fire',[0,1],0,1),('turn',[3,4],1,-1),('repair',[3,4],2,1)]:
            target=y[:,:,k];sel=np.isin(S[u],cases)
            for m,ix in [('all',[0,1,2]),('core',[0,1]),('crypto',[0]),('v7',[1]),('third',[2])]:
                use=sel&np.isin(np.arange(3),ix)
                tag=dict(phase=ph,task=task,market=m)
                for start in range(21):
                    values=[target[u][use&(S[u]==i)&((u[:,None]-504)%21==start)]for i in cases]
                    if all(map(len,values)):
                        offset.append(dict(**tag,offset=start,n0=len(values[0]),n1=len(values[1]),difference=sgn*(values[0].mean()-values[1].mean())))
                values=[use&(S[u]==i)for i in cases]
                if all(v.any()for v in values):
                    z0,z1=values
                    mix.append(dict(**tag,n0=z0.sum(),n1=z1.sum(),rate0=mean(target[u][z0]),rate1=mean(target[u][z1]),
                      difference=sgn*(mean(target[u][z0])-mean(target[u][z1])),ret0=mean(path[u,:,0][z0]),ret1=mean(path[u,:,0][z1]),
                      low0=mean(path[u,:,1][z0]),low1=mean(path[u,:,1][z1]),down0=mean(y[u,:,3][z0]),down1=mean(y[u,:,3][z1])))
            if ph=='all':continue
            for j,m in enumerate(names[:3]):
                px=O['px'][:,j];r=O['v5'][:,j,7];days=np.arange(len(r))
                age0=days-np.maximum.accumulate(np.where(np.sign(r)!=np.roll(np.sign(r),1),days,0))
                hi=np.lib.stride_tricks.sliding_window_view(px,22).max(-1)
                feat=np.c_[r[u],O['v21'][u,j,2],hi[u-21]-px[u],O['v63'][u,j,5],O['v252'][u,j,5],age0[u]]
                feat=(feat-feat.mean(0))/feat.std(0).clip(min=1.e-9)
                g,b=[np.flatnonzero(S[u,j]==q)for q in cases]
                for val,ids in zip(cases,[g,b]):
                    if len(ids):
                        i=u[ids];age.append(dict(task=task,market=m,phase=ph,state=labels25[val],n=len(ids),age=mean(age0[i]+1),past=mean(r[i-5]),now=mean(r[i]),distance=mean(hi[i-21]-px[i]),vol=mean(O['v21'][i,j,2])))
                for k0 in g:
                    avail=b[np.abs(u[b]-u[k0])>=21]
                    if len(avail)<3:continue
                    dist=((feat[avail]-feat[k0])**2).sum(1);take=np.argsort(dist,kind='stable')[:3]
                    i=u[k0];p=u[avail[take]]
                    origin.append(dict(task=task,market=m,phase=ph,day=O['dates'][i],peers='/'.join(O['dates'][p]),distance=mean(np.sqrt(dist[take])),
                       diff=sgn*(target[i,j]-mean(target[p,j])),ret=path[i,j,0]-mean(path[p,j,0]),low=path[i,j,1]-mean(path[p,j,1])))
    for ph in phases:
        for task in ['fire','turn','repair']:
            for m in ['all','core']+names[:3]:
                ok=lambda r:r['task']==task and(ph=='all'or ph==r['phase'])
                near=[r for r in origin if ok(r)and(m=='all'or m==r['market']or(m=='core'and r['market']!='third'))]
                shifts=[r['difference']for r in offset if r['market']==m and ok(r)and r['phase']==ph]
                pair.append(dict(phase=ph,task=task,market=m,n=len(near),paired=mean([r['diff']for r in near]),distance=mean([r['distance']for r in near]),offsets=len(shifts),positive=sum(z>0 for z in shifts),median=quant(shifts,.5)))
    for k,v in [('held',held),('retention',retained),('pairs',origin),('matched',pair),('offset',offset),('mix',mix),('age',age)]:rowsave(D25,k+'.csv',v)
    finish(D25,dict(n=len(origin),forward=0));print(verified(D25))
if __name__=='__main__':run()
