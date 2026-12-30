"""MS14. Month-specific policy interventions, restarting neither capital nor inventory."""
from .z8_msf_design import *
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

def schedules():
    return {'E%02d'%(i+1):v for i,v in enumerate(read_json(D/'protocol.json')['parameters']['events'])}

def early(c,months):
    affected=set(months)&{'2021-08','2021-10'}
    if not affected:return z.early(c,'10')
    if len(affected)==2:return z.early(c,'07')
    timeline=np.load(proxy.OUT/'market.npz')['ds']
    def judge(prices,tag):
        month=timeline[len(prices)-1][:7]
        return eng.score(prices,'14' if month in affected else 'price')
    bank=m.d.locally(eng.early_bank,score=judge)(c,'live','price',False)
    return m.d.locally(proxy.simulate,bank=bank)('R',c)

@lru_cache(10)
def mainpart(c,months,tilt):
    # A branch is selected only at the pre-existing monthly selection time.
    if not months:return raw(c,'D' if tilt else 'C')
    eng.boot()
    roster=['14'if t[:7] in months else 'price'for t in dates[CUT:]]
    u,cap,_=book.vectors(c,'02'if tilt else '01')
    f=h.form(cap)
    sector=eng.leg(c,'live')
    base=f(c,'normal',None,eng.inp(c)['base'],sector,roster,['base']*1301,None)
    v=f(c,'normal',None,u,sector,roster,['clip']*1301,base)
    expected=np.where(np.array(roster[:-1])=='14',raw(c,'A')['assets'],raw(c,'D')['assets'])
    np.testing.assert_array_equal(v['assets'],expected)
    return v

def change(c,months,tilt=True):
    # The proxy panel and frozen ledger have separate October 2021 checkpoints.
    post=tuple(sorted(d for d in months if d>='2022-01'))
    return eng.join(mainpart(c,post,tilt),early(c,months))

def compare(x,y,phase):
    l,r=spans[phase]
    s,t=[z.metric(p,l,r) for p in (x,y)]
    return dict(phase=phase,relative=s['multiple']/t['multiple']-1,cm=s['calmar'],otherCM=t['calmar'],dd=s['dd'],otherDD=t['dd'],
                cagr=s['cagr'],otherCAGR=t['cagr'],gross=s['gross'],otherGross=t['gross'])
def output(c,tag,months,x):
    before=get(c,'D')
    i=next(i for i,t in enumerate(dates)if t[:7] in months)
    np.testing.assert_allclose(x['nav'][:i+1],before['nav'][:i+1],rtol=1.e-11)
    np.testing.assert_allclose(x['cal'][days],x['nav'],rtol=1.e-11)
    np.testing.assert_allclose(x['rows'][:,:3].sum(1),np.diff(x['nav'])/x['nav'][:-1],atol=1.e-10)
    h.store(P/f'{c}-{tag}.npz',**x)
    edge=series(before)-series(x);cash=(before['rows']-x['rows'])[:,:3]*S
    inside=np.array([d[:7]in months for d in dates[:-1]])
    return dict(cost=c,tag=tag,months=' '.join(months),decision=dates[i],effect=float(sum(edge)),inMonths=float(sum(edge[inside])),
         after=float(sum(edge[~inside])),crypto=sum(cash[:,0]),semi=sum(cash[:,1]),third=sum(cash[:,2]),net=sum(cash.sum(1)),
         vsR=float(x['nav'][-1]/get(c,'R')['nav'][-1]-1),vsJLR=float(x['nav'][-1]/get(c,'JLR96')['nav'][-1]-1),
         **compare(x,get(c,'A'),'full'))
def events(c):
    grid=schedules();rows=[]
    # Validate both cross corners without assuming that identical NAV means identical positions.
    for tilt,k in [(False,'A'),(True,'B')]:
        result=change(c,tuple(d for g in grid.values()for d in g),tilt)
        for n,x in result.items():np.testing.assert_array_equal(x,get(c,k)[n])
    for k,v in grid.items():
        x=change(c,v)
        rows.append(output(c,k,v,x))
        print(c,k,time.strftime('%H:%M:%S'),flush=True)
    tab(P/f'{c}-events.csv',rows)
    return [r['tag']for r in sorted(rows,key=lambda r:-r['effect']) if r['effect']>1.e-10]

def confirm(job):
    c,sets=job;grid=schedules();challenge=[];matching=[]
    for idx,mask in enumerate(sets):
        months=tuple(d for k in mask for d in grid[k]);tag='U%02d'%(idx+1)
        if len(mask)==1:x=eng.load(P/f'{c}-{mask[0]}.npz')
        else:x=change(c,months)
        challenge.append(dict(groups=' '.join(mask),**output(c,tag,months,x)))
        print(c,tag,mask,flush=True)
    p=get(c,'D');q=get(c,'A')
    for phase in ('full','pre','post'):
        l,r=spans[phase]
        g=lambda v:float(v['rows'][l:r,3].mean())
        k,high,low=('02',p,q) if g(p)>g(q)else ('01',q,p)
        best=abs(g(high)-g(low)),1.075,high
        alpha=1.075;record=[]
        for i in range(4):
            if best[0]<=.001:break
            alpha=float(min(1.075,alpha*(1-(g(high)-g(low))/high['rows'][l:r,4:6].sum(1).mean())))
            high=ms.scaled(c,k,alpha);gap=abs(g(high)-g(low));record.append([alpha,gap])
            if gap<best[0]:best=gap,alpha,high
        gap,alpha,high=best
        a0,b0=(high,low)if k=='02'else(low,high)
        matching.append(dict(cost=c,shrink=k,scale=alpha,gap=gap,ok=gap<=.001,attempts=record,**compare(a0,b0,phase)))
        h.store(P/f'{c}-matched-{phase}.npz',nav=a0['nav'],ref=b0['nav'],cal=a0['cal'],refcal=b0['cal'],rows=a0['rows'],other=b0['rows'])
        print(c,'match',phase,gap,flush=True)
    tab(P/f'{c}-matched.csv',matching);tab(P/f'{c}-confirm.csv',challenge)
def run():
    check(D)
    grid=schedules()
    versions=id0|{'Z8.MS14-'+k+'@1.0.0':v for k,v in grid.items()}
    versions['Z8.MS14-Union@1.0.0']='按两个成本档各自最大及前三正事件取并集，另联撤所有布油分歧段，配置按事件组编号记录。'
    lock(P,'14',[D,ms.P,h.J,ms.D,z.U,z.P,z.ten.RUN],dict(selection='移除MS02的105期选标，改用MS01同期短步长选标。三币倾斜全程保留。所有未成交余量与资金义务继续记账。按相邻月份合并，逐事件重放，比较独立贡献与交互。',events=grid,
        criteria='先核四格交叉角，再将正贡献排名最大及前三切回并对两档做交叉检查。等敞口只缩总名义更高一侧，四轮0.001，失败保留。'),versions)
    with ProcessPoolExecutor(2)as pool:
        best=list(pool.map(events,COST))
        masks={tuple(sorted(t[:u])) for t in best for u in [1,3] if len(t)>=u}
        oil={r['month']for r in rec(D/'disagreements.csv') if 'BNO'in (r['ms01'],r['ms02'])}
        masks.add(tuple(k for k,v in grid.items()if oil.intersection(v)))
        masks=sorted(masks)
        writer.write_frozen(P/'selection.json',dict(best=best,withdraw=masks,oil=sorted(oil)))
        list(pool.map(confirm,[(c,masks) for c in COST]))
    close(P,episodes=len(grid),joint=len(masks))
if __name__=='__main__':
    try:run()
    except Exception as e:fail(P,e);raise
