"""Post-screen matched comparisons and execution rejection tests."""
from .z8_jpl_layer import *
specs=cases|halves|middle|grid|flat
def path(k):
    return next(f for f,b in [(home,cases),(H,halves),(G,middle),(Y,grid),(Q,flat)]if k in b)
def arch(k,c):return read5(c,base)if k==base else dict(np.load(path(k)/f'{c}-{k}.npz'))
def sid(k):return folder('check-'+k.lower())
def mean0(y):return y['book'][:,8].mean()/size
def check1(k):
    plan=specs[k];f=sid(k)
    cond=dict(parents={c:digest(path(k)/f'{c}-{k}.npz') for c in cost},selection='首轮已见后，对保留主压年化及回撤的版本、严格减半对照再试执行。邻域不为择优，全部扣段并计原试验。',tests=['single','stuck','half','half3','exOil','native'],match='平均总名义较高的一侧缩小双核申请及V7净额，逐笔重放；最多四次仅按误差更新。主压各自容差0.10个百分点。原生独立94期。主压较低Calmar判断，禁止迁移。')
    seal(f,'check-'+k,{k:plan},cond);boot()
    log=[]
    for c in cost:
        y=arch(k,c);b=arch(base,c)
        left=mean0(y)>mean0(b);z,t,who=(y,b,k)if left else (b,y,base)
        scale=1.075
        for n in range(4):
            err=mean0(z)-mean0(t)
            if abs(err)<=.001:break
            scale=min(1.075,float(scale*(1-err/(z['book'][:,6:8].sum(1).mean()/size))))
            z=layer(c,plan,scale=scale) if left else sim5(c,base,scale=scale)
        err=mean0(z)-mean0(t)
        a,r=(z,b)if left else(y,z)
        t0=funds.core.stats(a,r,0,1300);u=funds.core.stats(r,r,0,1300)
        log.append(dict(key=k,cost=c,scaled=who,mult=scale,gap=err,ok=int(abs(err)<=.001),relative=t0['relative'],dd=t0['dd']-u['dd'],cm=t0['calmar']-u['calmar']))
        store(f/f'match-{c}.npz',nav=z['nav'],book=z['book'],cal=z['cal'])
    for s in [*tests,'native']:
        if s=='native':nt.prepare_native()
        for c in cost:
            z=layer(c,plan,s)
            a=read5(c,base,s)
            store(f/f'{s}-{c}.npz',**z)
            print(k,c,s,round(z['nav'][-1]/a['nav'][-1]-1,4),sum(z['limits'][:,4]>=1),flush=True)
    rowsave(f,'match.csv',log);finish(f,dict(orders=False,forward=0));print(verified(f))
if __name__=='__main__':check1(sys.argv[1])

