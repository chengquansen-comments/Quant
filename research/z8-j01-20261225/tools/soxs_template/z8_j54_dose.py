"""Exposure control: piecewise constant risk dose for J01 crypto, identical accounting."""
from .z8_j54_run import *
matchedpath=root.with_name('z8-j54-dose_20261225')
def dose_job(task):
    c,k,goal,base=task
    q=np.ones((1300,6));q[:,5]=0.
    rate=np.minimum(1.,goal/base)
    hist=[]
    for step in range(3):
        q[:982,:4]=rate[0];q[982:,:4]=rate[1]
        y=locally(engine,masks=lambda c:{j1:q})(c,j1)
        b=diagnostics(y,c,size)['book']
        got=np.array([b[l:h,6].mean()/size for _,l,h in spans[1:]])
        hist.append(dict(cost=c,key=k,iteration=step+1,pre=rate[0],post=rate[1],pre_gap=got[0]-goal[0],post_gap=got[1]-goal[1]))
        rate=np.clip(rate*goal/got,0.,1.)
    return y.nav,y.calendar,b,hist
def run():
    matchedpath.mkdir(exist_ok=True)
    p=read_json(runpath/'protocol.json')
    p.update(strategy_id='Z8.J54-crypto-dose@0.1.0',variants={f'Z8.J54-static{j}@0.1.0':k for j,k in enumerate(primary,48)},
        data_visibility=dict(parent=verified(runpath),code=digest(Path(__file__))),
        scoring='事后剂量对照，不参与选优。按无和有HYPE两段分别把J01加密目标乘恒定比例，反解至同一实际平均加密敞口。初始用两段实际敞口比，按目标与实际之比更新两次，上限1，只取第三次，偏差超过权益0.1点不认作匹配。双成本独立，连续库存，保留原预算与未成交占用。')
    freeze(matchedpath,p)
    z=dict(np.load(runpath/'paths.npz'));ds=z['dates'].tolist()
    ix={(r['cost'],r['key']):i for i,r in enumerate(data(runpath,'metrics'))if r['scenario']=='normal'}
    g=lambda i:np.array([z['book'][i,l:h,6].mean()/size for _,l,h in spans[1:]])
    work=[(c,k,g(ix[c,k]),g(ix[c,j1])) for c,k in product(cost,primary)]
    stats=[];hist=[];nav=[];cal=[];book=[]
    with ProcessPoolExecutor(2,initializer=boot,initargs=(state(),))as pool:
        for task,(u,v,b,track)in zip(work,pool.map(dose_job,work)):
            c,k,goal,base=task;i=ix[c,k];hist.extend(track);nav.append(u);cal.append(v);book.append(b)
            for ph,l,h in spans:
                a=z['nav'][i,l:h+1];ref=u[l:h+1];s=z['book'][i,l:h];q=b[l:h]
                metrics=lambda x:gate.engine.nav_stats(x,ds[l:h+1])
                gap=(s[:,6]-q[:,6]).mean()/size
                stats.append(dict(cost=c,key=k,phase=ph,crypto=s[:,6].mean()/size,matched=q[:,6].mean()/size,gap=gap,ok=abs(gap)<=.001,
                    reserve_gap=(s[:,4]-q[:,4]).mean()/size,gross_gap=(s[:,8]-q[:,8]).mean()/size,
                    relative=(a[-1]/a[0])/(ref[-1]/ref[0])-1,calmar=metrics(a)['calmar']-metrics(ref)['calmar'],cash=(s[:,0]-q[:,0]).sum()))
    rowsave(matchedpath,'summary.csv',stats);rowsave(matchedpath,'steps.csv',hist)
    store(matchedpath/'dose.npz',dates=ds,nav=np.stack(nav),cal=np.stack(cal),book=np.stack(book))
    finish(matchedpath,dict(count=len(hist),forward=0));print(verified(matchedpath))
if __name__=='__main__':run()
