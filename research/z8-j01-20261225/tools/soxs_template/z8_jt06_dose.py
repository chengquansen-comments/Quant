"""Post hoc constant scaling of crypto exposure only. No trading authority."""
from .z8_jt03_run import *
dosepath=root.with_name('z8-jt06-dose_20261226')
def run():
    dosepath.mkdir(exist_ok=True)
    jobs=[(k,h) for k in (primary[1],focus) for h in (up,new[-5],new[-2])]
    p=read_json(runpath/'protocol.json')
    p.update(strategy_id='Z8.JT06-dose',variants={f'Z8.JT06-match{j}@0.1.0':[k,h]for j,(k,h) in enumerate(jobs)},
        scoring='事后对照，不选优。分段取两路径实际加密平均名义较低者，等比例下调较高者的加密目标。按已实现均值反算，最多三次重放取最后，保持原参考预留路径与实际库存。每段敞口误差超过0.1个权益百分点则不认作匹配。',data_visibility=dict(replay=verified(runpath),code=digest(Path(__file__))))
    freeze(dosepath,p);boot(state())
    z=dict(np.load(runpath/'paths.npz'));ds=z['dates'].tolist()
    ix={(r['cost'],r['key']):i for i,r in enumerate(data(runpath,'metrics'))if r['scenario']=='normal'}
    stats=[];hist=[];navs=[];records=[]
    avg=lambda b:np.array([b[l:h,6].mean()/size for tag,l,h in spans[1:]])
    for c in cost:
        a=arrays(c)
        for k,ref in jobs:
            goal=np.minimum(*[avg(z['book'][ix[c,v]]) for v in (k,ref)])
            paths=[]
            for v in (k,ref):
                j=allkeys.index(v);idx=ix[c,v];b=z['book'][idx];u=z['nav'][idx]
                rate=goal/avg(b)
                if min(rate)<1.-1.e-10:
                    temp=dict(a,dyn25=a['dyn25'].copy())
                    for step in range(3):
                        for h,(_,l,r)in enumerate(spans[1:]):temp['dyn25'][j,l:r,:4]=a['dyn25'][j,l:r,:4]*rate[h]
                        y=locally(engine,arrays=lambda c:temp)(c,v)
                        u=y.nav;b=diagnostics(y,c,size)['book'];got=avg(b)
                        hist.append(dict(cost=c,key=k,ref=ref,leg=v,step=step+1,pre=rate[0],post=rate[1],pre_gap=got[0]-goal[0],post_gap=got[1]-goal[1]))
                        rate=np.minimum(1.,rate*goal/got)
                paths.append((u,b));navs.append(u);records.append(b)
            (v,b),(r,o)=paths
            for ph,l,h in spans:
                left=b[l:h];right=o[l:h]
                gap=(left[:,6]-right[:,6]).mean()/size
                stats.append(dict(cost=c,key=k,ref=ref,phase=ph,avg=left[:,6].mean()/size,gap=gap,ok=int(abs(gap)<=.001),
                reserve_gap=(left[:,4]-right[:,4]).mean()/size,gross_gap=(left[:,8]-right[:,8]).mean()/size,
                relative=(v[h]/v[l])/(r[h]/r[l])-1,calmar=gate.engine.nav_stats(v[l:h+1],ds[l:h+1])['calmar']-gate.engine.nav_stats(r[l:h+1],ds[l:h+1])['calmar']))
            print(c,k,ref,flush=True)
    rowsave(dosepath,'summary.csv',stats);rowsave(dosepath,'steps.csv',hist)
    store(dosepath/'paths.npz',dates=ds,nav=np.stack(navs),book=np.stack(records))
    finish(dosepath,dict(replays=len(hist),forward=0));print(verified(dosepath))
if __name__=='__main__':run()
