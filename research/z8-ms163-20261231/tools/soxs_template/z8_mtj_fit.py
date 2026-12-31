"""Second round: training-only risk scale and frozen finalist."""
from .z8_mtj_run_r1 import *
trialsJ=trials
def fit_one(c,k):
    x=regular(c,k);y=full(c,'E')
    hi,lo,side=(x,y,k) if vol(x)>=vol(y) else (y,x,'E')
    target=vol(lo);s=1.075;diff=vol(hi)/target-1;steps=[[s,diff]]
    best=abs(diff),s,hi,None
    for i in range(4):
        if best[0]<=.005:break
        slope=(1.+diff)/s
        if i:
            s0,old=steps[-2];slope=np.clip((diff-old)/(s-s0),.15,2.)
        s=float(np.clip(s-diff/slope,.8,1.075))
        if any(abs(s-w[0])<1.e-9 for w in steps):break
        if side=='E':v=baseline(c,s)
        else:
            v,orders,mm=simulate(c,k,arms[k],scale=s,minute=True)
        diff=vol(v)/target-1;steps.append([s,diff])
        if abs(diff)<best[0]:best=abs(diff),s,v,((orders,mm) if side==k else None)
    gap,sz,h,chosen=best
    right=sz if side=='E'else 1.075
    left=sz if side==k else 1.075
    if left==1.075:
        q=x;mm=course(c,k);t=table(rawdir,f'{c}-{k}-normal-quotes')
    else:
        q=h;t,mm=chosen
    ref=h if side=='E' else y
    persist(fitdir,c,k,'normal',q,t,mm)
    storepath(fitdir,f'{c}-{k}-standard',ref)
    stages,pressure=downside(q,mm)
    _,p0=downside(x,course(c,k))
    tr=metric(q,ref,0,train);con=event_summary(q,ref,0,train)
    return dict(cost=c,key=k,matched=int(gap<=.005),scale=left,reference=right,side=side,gap=gap,trials=steps,
        hits=sum(p0[:train-cut]>=1)+sum(pressure[:train-cut]>=1),peak=max(pressure[:train-cut]),calmar=tr['calmar'],sortino=tr['sortino'],
        top3=con['top3'],positive=con['positive'],diff=tr['excessCM'],win=int(tr['excessCM']>0),vol=vol(q),baseVol=vol(ref))
def calibrate(pairing):
    c,high=pairing
    if not high:
        ref=baseline(c,1.075,force=True)
        np.testing.assert_allclose(ref['nav'],full(c,'E')['nav'],rtol=1.e-9,atol=1.e-10)
    return [fit_one(c,k) for k in trialsJ if (vol(regular(c,k))>=vol(full(c,'E')))==high]
def select():
    rows=both(fitdir,'fit');ranks=[]
    for k in trialsJ:
        q=pick(rows,key=k)
        ranks.append(dict(key=k,hits=sum(int(r['hits'])for r in q),matched=min(int(r['matched'])for r in q),concentrated=int(any(int(r['positive'])<5 or not r['top3'] or float(r['top3'])>.60 for r in q)),low=min(float(r['calmar'])for r in q),sortino=min(float(r['sortino'])for r in q)))
    ranks.sort(key=lambda r:(r['hits'],-r['matched'],r['concentrated'],-r['low'],-r['sortino'],trialsJ.index(r['key'])))
    save(fitdir,'train',ranks)
    return ranks[0]['key']
def lead():return read(fitdir/'results.json')['results']['selected']
def scales(c,k):
    row=only(table(fitdir,'fit-'+c),key=k)
    return float(row['scale']),float(row['reference'])
def ref_path(c,k):return load(fitdir/f'{c}-{k}-standard.npz')

def run():
    assert check(rawdir)and check(plan)
    if check(fitdir):return
    freeze(fitdir,'145',[plan,rawdir],dict(title='两成本训练配平和筛选',calibration='只对训练波动高侧调整，倍率0.8至1.075，最多四次，不看留后选优。正式与候选模拟器在不同进程，防止缓存污染。'))
    try:
        bycost={c:[]for c in costs}
        for side in [True,False]:
            todo=[c for c in costs if any((vol(regular(c,k))>=vol(full(c,'E')))==side for k in trialsJ)]
            if not todo:continue
            with ProcessPoolExecutor(len(todo))as pool:
                for c,part in zip(todo,pool.map(calibrate,[(c,side)for c in todo])):bycost[c]+=part
        for c in costs:
            assert set(t['key']for t in bycost[c])==set(trialsJ)
            save(fitdir,'fit-'+c,bycost[c])
        chosen=select()
        end(fitdir,'按训练期压力、配平、贡献集中度和低Calmar排序，锁定'+chosen+'，后续不按验证段改选。',selected=chosen)
    except Exception as err:failed(fitdir,err);raise
if __name__=='__main__':run()
