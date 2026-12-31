"""Risk-matching and validation replays. Rank using only observations through 2024."""
from .z8_mti_run import *
failedfit=fitdir
fitdir=home/'02-matched-r1'
def regular(c,k,d=rawdir,sc='normal'):return load(file(d,c,k,sc))
def course(c,k,d=rawdir,sc='normal'):return load(d/f'{c}-{k}-{sc}-minutes.npz')
def label(k):return cls(k)
def downside(x,m):
    p=pair.sheet(dict(x,nav=x['nav'][cut:]),1.3)
    stages={t:p[t]for t in ['equity','submission','fixed','decision']}
    stages.update({'minute_'+v:m['peak_'+v]for v in ['equity','pending','buy_first','tie_first']})
    return stages,np.maximum.reduce(list(stages.values()))
def baseline(c,s,sc='normal',force=False):
    if s==1.075 and not force:return F.stresspath(c,'E',sc)
    x,t=a.entry(a.settings())[1](c,'109b','exOil' if sc=='omit'else sc,scale=s)
    return {**x,**t,**z.engine9.splice(x,c)}
def compare_metrics(c,k,ref,x,y,kind):
    rows=[]
    for ph,(l,r) in segments.items():
        v=metric(x,y,l,r);w=metric(y,y,l,r)
        nd=(date.fromisoformat(dates[r])-date.fromisoformat(dates[l])).days
        count=int(sum(x['turn'][l:r]>1.e-10))
        rows.append(dict(cost=c,key=k,ref=ref,series=kind,phase=ph,start=dates[l],end=dates[r],vol=vol(x,l,r),refVol=vol(y,l,r),turnDays=count,annualTurnDays=count*365.25/nd,otherCM=w['calmar'],otherDD=w['dd'],otherCAGR=w['cagr'],otherSortino=w['sortino'],**v))
    return rows
def event_summary(x,y,l,r):
    delta=np.diff(np.log(x['nav']/y['nav']))
    delta[abs(delta)<1.e-12]=0.
    val={dates[i]:float(delta[max(i,l):min(j,r)].sum())for i,j in breaks if i<r and j>l}
    result=rb.concentration(val)
    pos=sorted([v for v in val.values() if v>0.],reverse=True)
    assert abs(sum(val.values())-delta[l:r].sum())<1.e-9
    return dict(**result,without1=np.expm1(sum(val.values())-sum(pos[:1])),without3=np.expm1(sum(val.values())-sum(pos[:3])))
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
        else:v=simulate(c,k,models[k],scale=s)[0]
        diff=vol(v)/target-1;steps.append([s,diff])
        if abs(diff)<best[0]:best=abs(diff),s,v,None
    gap,sz,h,_=best
    right=sz if side=='E'else 1.075
    left=sz if side==k else 1.075
    if left==1.075:
        q=x;mm=course(c,k);t=table(rawdir,f'{c}-{k}-normal-quotes')
    else:
        q,t,mm=simulate(c,k,models[k],scale=left,minute=True)
        compare_path(q,h)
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
    return [fit_one(c,k) for k in choices if (vol(regular(c,k))>=vol(full(c,'E')))==high]
def prep_standard(c):
    k=lead();_,value=scales(c,k)
    for sc in stages[1:]:storepath(testdir,c+'-'+sc+'-standard',baseline(c,value,sc))
def select():
    rows=both(fitdir,'fit');ranks=[]
    for k in choices:
        q=pick(rows,key=k)
        ranks.append(dict(key=k,hits=sum(int(r['hits'])for r in q),matched=min(int(r['matched'])for r in q),concentrated=int(any(int(r['positive'])<5 or not r['top3'] or float(r['top3'])>.60 for r in q)),low=min(float(r['calmar'])for r in q),sortino=min(float(r['sortino'])for r in q)))
    ranks.sort(key=lambda r:(r['hits'],-r['matched'],r['concentrated'],-r['low'],-r['sortino'],r['key'][-1]))
    save(fitdir,'train',ranks)
    return ranks[0]['key']
def lead():return read(fitdir/'results.json')['results']['selected']
def scales(c,k):
    row=only(table(fitdir,'fit-'+c),key=k)
    return float(row['scale']),float(row['reference'])
def ref_path(c,k):return load(fitdir/f'{c}-{k}-standard.npz')
def examine(c):
    k=lead();q=models[k];size,base=scales(c,k)
    saved={};args=[]
    for label,s,baseq in [('raw',1.075,1.075),('risk',size,base)]:
        for sc in stages:
            if (s,sc) in saved:x,mm=saved[s,sc]
            elif sc=='normal':
                path=rawdir if label=='raw' else fitdir
                x=regular(c,k,path);mm=course(c,k,path)
            else:
                x,logs,mm=simulate(c,k,q,scene='normal' if sc=='omit'else sc,scale=s,minute=True,omit=sc=='omit')
                persist(testdir,c,label,sc,x,logs,mm)
            saved[s,sc]=x,mm
            if sc=='normal' and label=='risk':ref=ref_path(c,k)
            elif baseq!=1.075:ref=load(testdir/f'{c}-{sc}-standard.npz')
            else:ref=F.stresspath(c,'E',sc)

            assert max(mm['submit_error'])<1.e-5 and max(mm['close_error'])<1.e-5
            p,v=downside(x,mm)
            for power in (1.1,1.3,1.5):
                arr=pair.sheet(dict(x,nav=x['nav'][cut:]),power)
                for key,seq in arr.items():
                    if key=='upper':continue
                    args.append(dict(key=k,cost=c,series=label,case=sc,mult=power,stage=key,peak=max(seq),hits=sum(seq>=1.),day=dates[cut+int(seq.argmax())]))
    save(testdir,'shocks-'+c,args)
def execute():
    assert check(plan)and check(rawdir)
    for folder,task,ps in [(fitdir,calibrate,[plan,rawdir]),(testdir,examine,[plan,rawdir,fitdir])]:
        if check(folder):continue
        freeze(folder,folder.name,ps,dict(failure=digest(failedfit/'failed_run.json'),fix='分开进程重建正式与动态策略，隔离模拟器缓存的报价分类回调，保持同一协议。',stage='以上游训练压力及配平低Calmar筛选，再用常态和配平控制覆盖六种执行环境。先天双核申请倍率须按同一侧重演。',selected=lead()if folder==testdir else '',comparators=['E','129E','134C','124E'],iteration='同 MS139，目标训练期相对误差0.5%，向下调高风险一侧。若候选波动较低，只调整正式对照，不把候选放大。每成本独立。'))
        try:
            if folder==fitdir:
                bycost={c:[]for c in costs}
                for side in [False,True]:
                    with ProcessPoolExecutor(2)as pool:
                        for c,part in zip(costs,pool.map(calibrate,[(c,side)for c in costs])):bycost[c]+=part
                for c,rr in bycost.items():
                    assert set(v['key']for v in rr)==set(choices)
                    save(fitdir,'fit-'+c,rr)
            else:
                if any(scales(c,lead())[1]!=1.075 for c in costs):
                    with ProcessPoolExecutor(2)as pool:list(pool.map(prep_standard,costs))
                with ProcessPoolExecutor(2)as pool:list(pool.map(examine,costs))
            finish(folder,selected=select()if folder==fitdir else lead())
        except Exception as e:failed(folder,e);raise
if __name__=='__main__':execute()
