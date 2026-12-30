"""Matched capital, execution scenarios, event withdrawal and chronological replays."""
from .z8_mtc_run import *
from . import z8_mtc_run as f0,z8_durable_run as dual_ledger
OLD=E;E=Y/'02-execution-r1'
trace=m.d.locally(f0.trace,E=E)
panel=m.d.locally(f0.panel,E=E)
def no_room(*args):
    return 0.
def native_pair(c,k):
    # The native venue captures the original function, not the cloned day-path source.
    # Remove only its independent third-sleeve capacity, leaving the free/ledger
    # assertion active. The main path already has a zero third room.
    with patch.object(dual_ledger.sleeve,'live_room',no_room):
        return rebuild(c,k,'native')


def masks(k):
    b=pairs[k];out={}
    for c in COST:
        d=np.diff(np.log(view(c,k)['nav']/view(c,b)['nav']))
        positive=sorted([tuple(part)for part in blocks if d[slice(*part)].sum()>1.e-10],key=lambda p:-d[slice(*p)].sum())
        for count in [1,3]:
            if len(positive)>=count:out[c+str(count)]=sorted(positive[:count])
    return out

def walk(k,mode):
    b=pairs[k];enabled=np.zeros(N,bool);steps=[]
    for i in range(504,N,126):
        l=0 if mode=='expand'else max(0,i-505)
        r=min(i+126,N)
        score=lambda q:min(z.metric(view(c,q),l,i-1)['calmar']for c in COST)
        take=score(k)>score(b)+1.e-10
        enabled[i:r]=take
        steps.append(dict(pair=k,method=mode,first=dates[i],end=dates[r],train=dates[l],last=dates[i-1],selected=k if take else b,dual=score(k),original=score(b)))
    return enabled,steps

def scenarios(c):
    orders=[]
    for k in central:
        for s in ['native','single','half','half3','stuck','exOil']:
            _,x,mm=native_pair(c,k)if s=='native'else rebuild(c,k,s,intraday=s in ('half','stuck'))
            h.store(E/f'{s}-{c}-{k}.npz',**x)
            if mm:h.store(trace(k,c,s),**mm)
            if s!='native':
                same0=panel(c,k,'normal')
                orders.append(dict(cost=c,key=k,case=s,navGap=float(max(abs(x['nav']/same0['nav']-1))),
                   exposureGap=float(np.max(abs(x['core']-same0['core']))),third=sum(x['third'])))
            print(c,k,s,flush=True)
    tab(E/f'control-{c}.csv',orders)

def falsify(c):
    eq=[];rollback=[];out=[];path=[]
    for k in central:
        b=pairs[k]
        amount=lambda x:float(x['rows'][:,3].mean())
        left,right=view(c,k),view(c,b)
        high,low=(k,b)if amount(left)>amount(right)else (b,k)
        upper,lower=view(c,high),view(c,low)
        goal=amount(lower);alpha=1.075
        best=(abs(amount(upper)-goal),alpha,upper)
        for i in range(4):
            if best[0]<=.001:break
            base=upper['rows'][:,4:6].sum(1).mean()
            alpha=min(1.075,float(alpha*(1.-(amount(upper)-goal)/base)))
            assert alpha>0
            upper=rebuild(c,high,scale=alpha)[0]
            gap=abs(amount(upper)-goal)
            path.append(dict(cost=c,key=k,step=i+1,shrunk=high,scale=alpha,goal=goal,gross=amount(upper),gap=gap))
            if gap<best[0]:best=(gap,alpha,upper)
        gap,factor,upper=best
        x,y=(upper,lower)if high==k else(lower,upper)
        h.store(U/f'matched-{c}-{k}.npz',nav=x['nav'],ref=y['nav'],cal=x['cal'],refcal=y['cal'],rows=x['rows'],other=y['rows'])
        for ph in ['full','pre','post']:
            l,r=spans[ph]
            residual=abs(x['rows'][l:r,3].mean()-y['rows'][l:r,3].mean())
            t1,t0=a.stat(x,y,l,r),a.stat(y,y,l,r)
            eq.append(dict(key=k,ref=b,cost=c,factor=factor,shrunk=high,gap=residual,matched=int(residual<=.001),
                draw=t1['dd'],baseDraw=t0['dd'],sortino=t1['sortino'],baseSortino=t0['sortino'],**compare(x,y,ph)))
        print(c,k,'matched',gap,flush=True)
        cache={}
        def switch(name,on):
            sig=on.tobytes()
            if sig not in cache:
                if on.all():v=left
                elif not on.any():v=right
                else:v=rebuild(c,k,switch=on)[0]
                if on.any()and not on.all():
                    n=int(np.flatnonzero(on!=on[0])[0])
                    np.testing.assert_allclose(v['nav'][:n+1],(left if on[0]else right)['nav'][:n+1],atol=1.e-9)
                f=f'{name}-{c}-{k}.npz'
                h.store(U/f,**v);cache[sig]=f,v
            return cache[sig]
        for label,parts in masks(k).items():
            on=np.ones(N,bool)
            for i,r in parts:on[i:r]=False
            filename,v=switch('restore-'+label,on)
            rollback.append(dict(key=k,ref=b,cost=c,case=label,file=filename,**compare(v,right,'full')))
        for mode in ['expand','roll']:
            on,steps=walk(k,mode);file,v=switch(mode,on)
            for row in [dict(first=dates[504],end=dates[-1],selected='combined'),*steps]:
                i,r=[dates.index(row[n])for n in ('first','end')]
                out.append(dict(key=k,cost=c,ref=b,method=mode,selected=row['selected'],first=row['first'],end=row['end'],file=file,otherCM=z.metric(right,i,r)['calmar'],**a.stat(v,right,i,r)))
        print(c,k,'counterfactuals',flush=True)
    for tag,d in [('match',eq),('steps',path),('restore',rollback),('walk',out)]:
        if d:tab(U/f'{tag}-{c}.csv',d)
def main():
    valid(P)
    with ProcessPoolExecutor(2)as pool:
        for folder,worker,params in [(E,scenarios,dict(cases=scenes,prior_failure=digest(OLD/'failed_run.json'),fix='独立原生撮合仍在计算旧第三仓空间，导致原始增强判断与零预留断言冲突。本次同时关闭原生入口的第三仓申请能力，保留原断言，所有执行情景重跑。',method='全量重演信号迟一期、加密半量、第三仓半量、阻塞、无布油、原生。去掉第三仓后仍复核无效性，半量与阻塞记录分钟。')),
         (U,falsify,dict(restore={k:masks(k)for k in central},walks={k:{m:walk(k,m)[1]for m in ['expand','roll']}for k in central},method='每对单独匹配。仅在全窗估计高侧双核请求倍率，前后段使用同一倍率，偏差超标不得称分段匹配。按决策时点恢复原三仓规则，切换时未退出仓位仍占用，连续重算。'))]:
            if (folder/'results.json').exists():valid(folder);continue
            seal(folder,'MS119-120-'+folder.name,[PLAN,P],params,names)
            try:list(pool.map(worker,COST));done(folder,research=True)
            except Exception as err:fail(folder,err);raise

if __name__=='__main__':main()
