"""Controller audit of exit-side and entry-side settlement risk. Same clock and inherited approvals."""
from .z8_mto_risk_r3 import *
from .z8_mto_settle import bench,clockO,lagO,marked,decompose,modes

def candidate(c,k,mode,use):
    if mode=='normal':return pair_path(c,k,False,use)
    if k==subject() and mode=='half3':
        key=k if use=='raw'or float(fit(c,k)['scale'])==1.075 else k+'-risk'
        return load(file(pressureN,c,key,mode))
    return load(file(lagO,c,k+'-'+use,mode))

def runlag(c):
    u=officialM(c)
    rows=[];pair0=[];cal=[];events=[];peak=[]
    leader=subject()
    for k in ctrl+list(dict.fromkeys([leader,elected()[0],*groupsN[1]])):
        cache={}
        for use in (['raw','risk']if k in ctrl+[leader] else ['raw']):
            worlds=[]
            ordered=modes if k in ctrl+[leader] else ['normal','slow']
            for mode in ordered:
                if k in ctrl:x=bench(c,k,use,mode)
                elif mode=='normal' or mode=='half3':x=candidate(c,k,mode,use)
                else:
                    alpha=spec(k).scale if use=='raw'else float(fit(c,k)['scale'])
                    sig=(mode,alpha)
                    if sig not in cache:
                        v=replayN(c,k,spec(k),u,alpha,mode)
                        cache[sig]=v
                    x,orders,mm=cache[sig]
                    persist(lagO,c,k+'-'+use,mode,x,orders,mm)
                worlds.append(x)
                marked(c,x,mode,k,use,rows)
                if mode in ('slow','entry'):
                    if k in ctrl:
                        tag=k if k==B or use=='raw' else k+'-risk'
                        mm=load(clockO/f'{c}-{tag}-{mode}-minutes.npz')
                    assert sum(mm['minutes'])==2723100
                    comp,v=downside(x,mm)
                    heavy=pair.sheet(dict(x,nav=x['nav'][cut:]),1.5)['fixed']
                    peak.append(dict(cost=c,key=k,case=mode,series=use,hits=sum(v>=1.),peak=max(v),heavy=sum(heavy>=1.),day=dates[cut+int(v.argmax())]))
                if mode!='slow':continue
                base=worlds[0]
                hold=x['room'][:,4];old=base['room'][:,4]
                a0=x['approval'][:,11:13].max(1);b0=base['approval'][:,11:13].max(1)
                changed=(hold>1.e-10)&(old<=1.e-10)
                lost=(b0>1.15+1.e-9)&(a0<=1.15+1.e-9)
                new=(a0>1.15+1.e-9)&(b0<=1.15+1.e-9)
                delta=(x['rows'][cut:,:3]-base['rows'][cut:,:3])*S
                dif=np.diff(np.log(x['nav'][cut:]/base['nav'][cut:]))
                idx=np.flatnonzero(changed)
                for j in range(1300):
                    events.append(dict(cost=c,key=k,series=use,day=dates[cut+j],freeBlocked=int(changed[j]),highLost=int(lost[j]),highNew=int(new[j]),prior=x['prior'][j],reserve=hold[j],baseReserve=old[j],boost=a0[j],baseBoost=b0[j],crypto=delta[j,0],semi=delta[j,1],third=delta[j,2],log=dif[j]))
                for ph in ['full','pre','post','late']:
                    l,h=segments[ph];p=slice(max(0,l-cut),h-cut)
                    cash=delta[p].sum(0)
                    cal.append(dict(cost=c,key=k,series=use,phase=ph,blocked=sum(changed[p]),overlap=sum((changed&lost)[p]),lost=sum(lost[p]),new=sum(new[p]),baseReserve=old[p].mean(),reserve=hold[p].mean(),crypto=cash[0],semi=cash[1],third=cash[2],net=sum(cash),exit=np.expm1(dif[p].sum()),timed=np.expm1(dif[p][changed[p]].sum())))
            if len(worlds)==4:pair0+=decompose(c,k,use,worlds)
    for name,q in [('hold',cal),('days',events),('results',rows),('effects',pair0),('risk',peak)]:save(lagO,name+'-'+c,q)
def run():
    if check(lagO):return
    assert check(pressureN) and check(clockO)
    freeze(lagO,'172-lag',[clockO,*rounds,pressureN],dict(subject=subject(),checks=[*ctrl,*groupsN[1],elected()[0]],stages=modes,description='正式、母版、锁定代表同情景分别看退出和新增，各自常规，六项压力之外再计单侧。其他第二轮版本只补原倍率退出半量。原始净贡献、可释放日、高增强日变化，未将损益变化直接归因于单笔延迟。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(runlag,costs))
        end(lagO,'分拆成交、跨日拖欠、增强机会与真实回放净差。',selected=subject())
    except Exception as err:failed(lagO,err);raise
if __name__=='__main__':run()
