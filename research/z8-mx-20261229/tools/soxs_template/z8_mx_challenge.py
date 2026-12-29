"""Controls of high-water marks, exposure, reference switches and rolling selection."""
from .z8_mx_run_r1 import *
from concurrent.futures import ProcessPoolExecutor
from . import z8_mx_engine as eng
from . import z8_jlr_net as netbase
Y=HOME/'05-check'
mains=['07','10']
@lru_cache(56)
def joint(c,k):return load(file(c,k))
def ret(x):return x['nav'][1:]/x['nav'][:-1]-1
def metric(x,l=0,h=N):
    v=x['nav'][l:h+1]
    cal=x['cal'][days[l]:days[h]+1]
    ann=(v[-1]/v[0])**(365.25/(days[h]-days[l]))-1
    common=max(1-v/np.maximum.accumulate(v))
    return dict(cagr=float(ann),dd=float(max(1-cal/np.maximum.accumulate(cal))),calmar=float(ann/common),gross=float(x['rows'][l:h,3].mean()),multiple=float(v[-1]/v[0]))
def maskset(k,b):
    filters=set()
    for c in COST:
        x=joint(c,k);y=joint(c,b)
        inc=np.diff(np.log(x['nav']/y['nav']))
        d=np.array([sum(inc[l:h])for l,h in blocks])
        order=[int(i)for i in np.argsort(-d)if d[i]>1.e-12]
        for n in (1,3):
            if len(order)>=n:filters.add(tuple(sorted(order[:n])))
    return sorted(filters)

def train(method):
    keys=[k for k in contest if k!='B']
    plan=['R']*N;steps=[]
    for i in range(504,N,126):
        l=0 if method=='expand'else max(0,i-505)
        end=min(i+126,N)
        def score0(k):return min(metric(joint(c,k),l,i-1)['calmar']for c in COST)
        picked=max(keys,key=score0)
        plan[i:end]=[picked]*(end-i)
        steps.append(dict(method=method,start=dates[l],until=dates[i-1],begin=dates[i],finish=dates[end],pick=picked,score=score0(picked)))
    return plan[CUT:],steps
def branch_policy(th,scenario,_):
    """Re-rank only at monthly selection, including on return to the parent."""
    assert scenario=='normal'
    class Liquid:
        leverage=1.5
        def __init__(self,*a):self.slot=-1
        def decide(self,i,old,cap,ceiling,bank,pnl,need,gross,profits):
            if not i or rt.ds[i][:7]!=rt.ds[i-1][:7]:
                self.slot=monthly('daily' if th[i]=='boost'else th[i])[i]
                self.strength=np.tanh(m.j.inputs().score[i,self.slot])if self.slot>=0 else 0.
            w=np.zeros(len(old));q=self.slot
            if q>=0:w[q]=min(ceiling,1.5*cap*self.strength if th[i]=='boost'else cap)
            self.info=dict(winner=rt.assets[q]if q>=0 else 'CASH',hot=False,cut=0.,pause=False,returning=0,refund=0.,growth=0.,rotation=0.,filled=0.,bank=bank,profit=pnl)
            return w
    return Liquid
def switched(c,plan):
    if 'B'not in plan:return post(c,plan)
    mask=np.array(plan)=='B'
    off=tuple((int(l),int(h))for l,h in np.flatnonzero(np.diff(np.r_[False,mask,False].astype(int))).reshape(-1,2))
    src=inspect.getsource(eng.engine)
    assert src.count('s,scale,coin_override=')==1
    src=src.replace('s,scale,coin_override=','s,scale,off=segments,coin_override=')
    ns=dict(vars(eng),segments=off,policy=branch_policy)
    exec(compile(src,'<joint intervention>','exec'),ns)
    def exposed(c,v):
        return rt.motor.industry8(c,'exact') if v=='exact'else leg(c,v)
    def recipe(p):return [('base'if a=='JLR'else a,v,t)for a,v,t in strategy(p)]
    return m.d.locally(eng.post,engine=ns['engine'],leg=exposed,strategy=recipe)(c,plan)
def scaled(c,k,scale):
    assert 0 < scale <= 1.075
    if k=='B':late=netbase.settled(c,netbase.netset['JLR96'],'normal',scale)
    else:late=post(c,k,scale=scale)
    cr,v,t=spec[k]
    bank0=book.bank if k=='B'else early_bank(c,v,t,cr=='wide')
    source=inspect.getsource(book.simulate)
    assert source.count('1.075')==3
    env=dict(vars(book),bank=bank0,ratio0=scale,beg=j.start)
    exec(compile(source.replace('1.075','(ratio0 if i>=beg else 1.075)'),'<matched request>','exec'),env)
    early0=env['simulate']('B'if k=='B'else 'R',c)
    return join(late,early0)
def exposure(c,k,b):
    x=joint(c,k);y=joint(c,b)
    g=lambda o:float(o['rows'][:,3].mean())
    key,high,low=(k,x,y) if g(x)>g(y)else(b,y,x)
    track=[];scale=1.075;best=(abs(g(x)-g(y)),scale,high)
    for i in range(4):
        gap=g(high)-g(low)
        if best[0]<=.001:break
        scale=min(1.075,scale*(1.-gap/high['rows'][:,4:6].sum(1).mean()))
        high=scaled(c,key,scale)
        err=abs(g(high)-g(low))
        track.append([float(scale),float(err)])
        if err<best[0]:best=err,scale,high
    err,scale,high=best
    p,q=(high,low)if key==k else(low,high)
    store(Y/f'match-{c}-{k}-{b}.npz',nav=p['nav'],cal=p['cal'],ref=q['nav'],other=q['cal'],rows=p['rows'],refrows=q['rows'])
    return dict(key=k,ref=b,cost=c,shrunk=key,factor=float(scale),error=err,gross=g(p),refgross=g(q),track=track,
               relative=float(p['nav'][-1]/q['nav'][-1]-1),cm=metric(p)['calmar'],refcm=metric(q)['calmar'],dd=metric(p)['dd'],refdd=metric(q)['dd'])
def unit(c):
    boot()
    np.testing.assert_allclose(switched(c,['B']*1300)['nav'],anchored(c,'B')['nav'],rtol=1.e-10)
    matches=[];interventions=[]
    for k in mains:
        for b in ['R','B']:
            row=exposure(c,k,b);matches.append(row)
            print('match',c,k,b,round(row['error'],6),time.strftime('%H:%M:%S'),flush=True)
            for omit in maskset(k,b):
                assert 0 not in omit
                plan=[k]*1300
                for i in omit:
                    l,h=blocks[i]
                    plan[l-CUT:h-CUT]=[b]*(h-l)
                x=join(switched(c,plan),early(c,k))
                y=joint(c,b)
                start=blocks[omit[0]][0]
                np.testing.assert_allclose(x['nav'][:start+1],joint(c,k)['nav'][:start+1],rtol=1.e-10)
                name='omit-'+c+'-'+k+'-'+b+'-'+'-'.join(map(str,omit))+'.npz'
                store(Y/name,**x)
                interventions.append(dict(cost=c,key=k,ref=b,removed=omit,n=len(omit),file=name,**metric(x),relative=float(x['nav'][-1]/y['nav'][-1]-1),refcm=metric(y)['calmar']))
                print(name,flush=True)
    for method in ['expand','rolling']:
        plan,steps=train(method);x=join(switched(c,plan),early(c,'R'))
        np.testing.assert_allclose(x['nav'][:505],joint(c,'R')['nav'][:505],rtol=1.e-10)
        store(Y/f'{method}-{c}.npz',**x)
    writer.write_frozen(Y/f'{c}.json',dict(matches=matches,withdraw=interventions))
def process():
    checkcodes(P)
    plan={k+'-'+b:maskset(k,b)for k in mains for b in ['B','R']}
    folds={k:train(k)[1]for k in ['expand','rolling']}
    seal(Y,'controls',dict(focus=mains,withdraw=plan,folds=folds,logic='07和先验参选组最高10。对R及JLR96均按正贡献最大、前三段切回基准。保留组合库存、月选时钟、审批与成交，半导体和币种请求采用各自每日独立预热流，月度只在当月重选。等敞口缩高侧核心基础倍率，前109期也重算，最多4次。滚动备选为R及事前入围MX，留出一期，保持上游各自状态。'),[P,U])
    writer.write_frozen(Y/'schedule.json',folds)
    with ProcessPoolExecutor(2)as pool:list(pool.map(unit,COST))
    sealend(Y,schedule=folds)
if __name__=='__main__':
    try:process()
    except Exception as e:fail(Y,e);raise
