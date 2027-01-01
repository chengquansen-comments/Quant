"""Closed-day rules for the isolated crypto sleeve. No inventory creates eligibility."""
import numpy as np
signals=['短线反抽','峰值回吐','反抽与回吐共识','反抽伴随相对加速','短趋势再起','回调后的再突破','相对强度广度','量价同向修复','上行扩散','短中期趋势持续']
actions=['基础与增强独立','原需求先降后补','强势腿竞争增量','仅扩低占用','多数改善才扩','下行风险收缩','跨期盈利延续','高位去拥挤','新增与留存非对称','反弹预算再平衡']
drops=['删除额外币间倾斜','删除BTC趋势分','删除成分广度','删除绝对方向分','删除相对强弱分','删除能量差','去掉盈利惯性','合并方向和能量','只保留主因子与广度','仅主因子和基本保护']
omits=[{'tilt'},{'btc'},{'breadth'},{'absolute'},{'relative'},{'energy'},{'memory'},
       {'energy','absolute','tilt'},{'energy','absolute','relative','btc','tilt'},{'energy','absolute','relative','btc','breadth','tilt','memory','style'}]
def generate(panel,raw,unit,axis,policy,remove=(),strength=1.):
    ref,z,ok=panel
    n,m=ok.shape
    assert z.shape[:2]==(n,m)and raw.shape==(n,m+1)and not np.any(raw[:,1:][~ok]>1.e-12)
    total=ok.sum(1)
    avg=lambda f:np.where(ok,f,0.).sum(1)/np.maximum(1,total)
    pos=lambda a:np.maximum(0.,a)
    hold=raw[:,1:];mass=hold.sum(1)
    rerate=z[:,:,5];peak=z[:,:,6];trend=z[:,:,9];speed=z[:,:,8]
    own=z[:,:,10];lead=z[:,:,11];energy=z[:,:,12]
    axes=[rerate,peak,np.minimum(rerate,peak),.5*(rerate+speed),
          .5*(rerate+trend),.5*(z[:,:,4]+z[:,:,3]),.5*(lead+speed),.5*(z[:,:,7]+rerate),
          .5*(energy+speed),trend]
    score=2*axes[axis];den=2
    for f,q in [('absolute',own),('relative',lead),('energy',energy)]:
        if f not in remove:score=score+q;den+=1
    score=score/den
    breadth=avg(np.sign(own)) if 'breadth'not in remove else np.zeros(n)
    leaders=avg(lead) if 'relative'not in remove else np.zeros(n)
    b=ref[:,2] if 'btc'not in remove else np.zeros(n)
    impulse=(2*avg(score)+breadth+b)/(2+int('btc'not in remove)+int('breadth'not in remove))
    shock=np.maximum(ref[:,3],np.sort(z[:,:,13],1)[:,-2] if m>=2 else 0.)
    permit=np.clip((3.-shock)/1.75,0.,1.)*(ref[:,5]==0.)
    # Carry the protection of Q051. Restore to present demand only. Never grant a new name.
    cash=np.clip(.5*pos(-impulse)+.25*ref[:,4]*(1.-leaders),0.,1.)
    up=pos(impulse);strong=pos(avg(score))
    reward=.5*(up+np.minimum(up,pos(leaders)))
    use=np.divide(mass,unit,out=np.zeros_like(mass),where=unit>0)
    if 'style'not in remove:
        if policy==0:boost=up
        elif policy==1:boost=reward*(1.-cash)
        elif policy==2:boost=strong
        elif policy==3:boost=up*np.clip(2.-use,0.,1.)
        elif policy==4:boost=up*pos(breadth)
        elif policy==5:boost=up*(1.-pos(-avg(energy)) if 'energy'not in remove else 1.)
        elif policy==6:boost=np.maximum(reward,up*pos(avg(peak)))
        elif policy==7:boost=reward;cash=np.maximum(cash,.5*pos(avg(own-peak)) if 'absolute'not in remove else 0.)
        elif policy==8:boost=np.minimum(up,strong)
        elif policy==9:boost=pos(avg(rerate))*up;cash=np.maximum(cash,.5*pos(-avg(peak)))
        else:raise ValueError(policy)
    else:boost=up
    # Hard constraints apply even in simplification trials.
    release=np.zeros(n);add=np.zeros(n);tilt=np.zeros((n,m));d=u=0.;p=np.zeros(m)
    for i in range(n):
        if mass[i]<=1.e-12:d=u=0.;p=np.zeros(m);continue
        d+=max(-.125,min(.25,min(1.,cash[i]*strength)-d))
        target=min(1.,boost[i]*strength)
        if 'memory'not in remove and impulse[i]>0 and u>target:target=.5*(u+target)
        u=min(permit[i],u+max(-.25,min(.125,target-u)))
        p=p+np.minimum(.125,np.maximum(-.25,score[i]*strength-p))
        p=np.where((hold[i]>1e-12)&ok[i],p,0.)
        tilt[i]=p;release[i]=d;add[i]=u
    if 'tilt'in remove:tilt.fill(0.)
    tilt=np.where(ok,tilt,0.)
    base=mass*(1.-release)
    bonus=np.minimum(mass,unit)*add
    # Latent demand is separate from account permission, which is calculated again in the replay.
    shares=hold*np.exp(1.5*tilt)
    shares=np.divide(shares,shares.sum(1)[:,None],out=np.zeros_like(shares),where=shares.sum(1)[:,None]>0)
    cap=hold*(1.+permit[:,None])
    def spread(v,desired,ceil):
        got=np.minimum(v*desired[:,None],ceil)
        rest=pos(desired-got.sum(1));free=pos(ceil-got)
        got+=np.minimum(1.,rest/np.maximum(1.e-12,free.sum(1)))[:,None]*free
        return got
    baseline=spread(shares,base,cap)
    pr=shares.copy()
    if policy in [2,8]and 'style'not in remove:
        pr*=pos(tilt) if 'tilt'not in remove else 1.
        pr=np.divide(pr,pr.sum(1)[:,None],out=np.zeros_like(pr),where=pr.sum(1)[:,None]>0)
        bonus=np.where(pr.sum(1)>0,bonus,0.)
    extra=spread(pr,bonus,pos(cap-baseline))
    coins=baseline+extra
    assert np.min(coins,initial=0.)>=0. and not np.any(coins[hold==0])
    assert np.max(coins.sum(1)-mass-bonus)<1.e-9
    return np.column_stack((raw[:,0],coins)),np.column_stack((impulse,release,add,base,bonus))
