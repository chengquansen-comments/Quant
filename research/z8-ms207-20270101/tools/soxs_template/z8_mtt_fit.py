"""Training-only common risk benchmark. Keep the initialization and the verification clock fixed."""
from .z8_mtt_book_r1 import *
def vol(x,l=0,h=train):
    w=x['nav'][l:h+1]
    return float(np.std(w[1:]/w[:-1]-1.,ddof=1)*np.sqrt(252))
def worker(c):
    paths={k:load(fp(raw,c,k))for k in keys}
    out=[];cache={}
    for label,l in [('joint',0),('clean',cut)]:
        targets=[vol(paths[k],l)for k in cand]
        base=vol(paths[B],l)
        assert base>max(targets)
        goal=np.mean(targets)
        assert max(abs(np.array(targets)/goal-1.))<=.005
        trace=[(1.075,base/goal-1.)];best=(max(abs(np.array(targets)/base-1.)),1.075,'raw',base)
        for ix in range(4):
            if best[0]<=.005:break
            s,gap=trace[-1]
            slope=(1.+gap)/s
            if len(trace)>1:
                p,y=trace[-2];slope=np.clip((gap-y)/(s-p),.15,2.)
            lev=float(np.clip(s-gap/slope,.80,1.075))
            if any(abs(lev-v)<1.e-9 for v,_ in trace):break
            if lev not in cache:
                x,m=replay(c,j.intent(c,B),lev,guard=False)
                n=label+str(ix)
                storex(fit,c,B,x,m,n)
                cache[lev]=(x,n)
            x,n=cache[lev]
            v=vol(x,l);trace.append((lev,v/goal-1.))
            loss=max(abs(np.array(targets)/v-1.))
            if loss<best[0]:best=loss,lev,n,v
        for k,target in zip(cand,targets):
            out.append(dict(key=k,mode=label,cost=c,first=dates[l],last=dates[train],size=train-l,side=B,base=best[1],scale=1.075,file=best[2],matched=int(abs(target/best[3]-1.)<=.005),gap=target/best[3]-1.,vol=target,refVol=best[3],initial=base,steps=json.dumps(trace)))
        print(c,label,best,flush=True)
    return out
def info(c,mode):return next(r for r in table(fit,'scales')if r['cost']==c and r['mode']==mode)
def ref(c,mode,mm=False):
    if mode=='raw':return load(fp(raw,c,B,'normal-mm'if mm else 'normal'))
    key=info(c,mode)['file']
    if key=='raw':return ref(c,'raw',mm)
    return load(fp(fit,c,B,key+('-mm'if mm else '')))
def run():
    if sealed(fit):return
    assert sealed(raw)
    freeze(fit,[plan,raw],dict(rule='两项原倍率开发波动均低于正式，两个窗口分别按同成本两候选开发标准差算术均值找共同对照，最多四次割线，最小化两误差的较大值，各自均须在0.5%内。只调正式双核心基础倍率。拟合只看对应开发段，不用全窗Calmar。'))
    try:
        with ProcessPoolExecutor(2)as pool:rows=sum(pool.map(worker,costs),[])
        csvout(fit,'scales',rows);end(fit,matched=all(x['matched']for x in rows))
    except Exception:fail(fit);raise
if __name__=='__main__':run()