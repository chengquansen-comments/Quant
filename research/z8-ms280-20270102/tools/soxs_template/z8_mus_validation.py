"""Frozen development-only scaling and ordered execution checks."""
from .z8_mus_plan_r3 import *
from .z8_jms108_design import csvout,table
def get(p):
    with np.load(p)as f:return {k:f[k]for k in f.files}
def file(folder,c,k,tag='raw'):
    return folder/(c+'-'+k+'-'+tag+'.npz')
def calmar(nav,l,r):
    v=nav[l:r+1]
    return (float(v[-1]/v[0])**(365.25/(days[r]-days[l]))-1.)/np.max(1.-v/np.maximum.accumulate(v))
def match(batch):
    seal(D)
    if (M/'results.json').exists():return seal(M)
    freeze(M,[P,D],dict(metric='开发期813期共同净收益样本年化波动，目标正式同一成本。保持EM和BTC，统一调节双核心。相同条件下共用校准。'))
    try:
        # All 18 candidates, without using non-development returns for selection.
        base={c:b.vol(get(file(D,c,F)),cut) for c in costs}
        groups={k:models[k][1:]for k in models}
        traces={};keys={}
        def record(c,k,folder,tag):
            x=get(file(folder,c,k,tag));g=groups[k];kt=(c,g)
            if kt not in traces:keys[kt]=k;traces[kt]=[]
            traces[kt].append((float(x['base']),b.vol(x,cut)/base[c]-1.,folder.name,k,tag))
        for c in costs:
            for k in models:record(c,k,D,'raw')
        for it in range(1,7):
            jobs=[]
            for (c,g),rows in traces.items():
                order=sorted(rows,key=lambda s:abs(s[1]))
                level,err=order[0][:2]
                if abs(err)<=.0025:continue
                slope=.8
                if len(order)>1:
                    u,v=order[1][:2]
                    slope=float(np.clip((v-err)/(u-level),.18,1.8))
                y=float(np.clip(level-err/slope,.65,1.60))
                if any(abs(y-x[0])<1.e-8 for x in order):continue
                jobs.append((M,c,keys[(c,g)],'normal',False,y,'fit'+str(it)))
            if not jobs:break
            batch(jobs)
            for folder,c,k,_,_,_,tag in jobs:record(c,k,folder,tag)
        out=[];trace=[]
        for c in costs:
            for k,g in groups.items():
                rows=traces[c,g]
                level,err,folder,src,tag=min(rows,key=lambda x:abs(x[1]))
                x=get(file(HOME/folder,c,src,tag))
                q=get(file(D,c,k))
                out.append(dict(cost=c,key=k,target=base[c],raw=b.vol(q,cut),level=level,error=err,passed=int(abs(err)<=.005),
                    folder=folder,src=src,tag=tag,devCM=calmar(q['nav'],cut,train),riskDevCM=calmar(x['nav'],cut,train),
                    lateVol=b.vol(x,train,N),lateRef=b.vol(get(file(D,c,F)),train,N)))
                for a,e,f,s,t in rows:trace.append(dict(cost=c,key=k,level=a,error=e,folder=f,src=s,tag=t))
        csvout(M,'fit',out);csvout(M,'trace',trace)
        finish(M,focus=primary,passed=sum(r['passed'] for r in out))
    except Exception:fail(M);raise

def fit(c,k):
    return next(x for x in table(M,'fit') if x['cost']==c and x['key']==k)
def normal(c,k,mode):
    if mode=='raw':return get(file(D,c,k))
    r=fit(c,k)
    return get(file(HOME/r['folder'],c,r['src'],r['tag']))
def source(c,k,mode,sc):
    if k==F:
        folder=b.home/('06b-pressure' if sc=='single' else '06-pressure')
        return get(file(folder,c,F,sc+'-raw'))
    return get(file(T,c,k,mode+'-'+sc))
def execute(batch):
    seal(M)
    if (T/'results.json').exists():return seal(T)
    freeze(T,[D,M,b.home/'06b-pressure',b.pressC],dict(control='正式原倍率同风险使用冻结主压八环境。延迟使用修订交接。用户点名单项、联合均为事前固定对照。'))
    try:
        jobs=[]
        for sc in scenes:
            for mode in ['raw','risk']:
                for k in primary[1:]:
                    for c in costs:
                        level=models[k][0] if mode=='raw' else float(fit(c,k)['level'])
                        jobs.append((T,c,k,sc,True,level,mode+'-'+sc))
        batch(jobs)
        for c in costs:
            for k in primary:
                for mode in ['raw','risk']:
                    v=source(c,k,mode,'normal')
                    q=normal(c,k,mode)
                    for f in ['nav','cal','core','goal','order','rows']:
                        np.testing.assert_allclose(q[f],v[f],atol=1.e-9,rtol=1.e-11,err_msg=str((k,c,mode,f)))
        finish(T,paths=len(jobs),reuse=16,minutes=2723100)
    except Exception:fail(T);raise
def run(stage,batch):
    if stage in ('match','all'):match(batch)
    if stage in ('execute','all'):execute(batch)
