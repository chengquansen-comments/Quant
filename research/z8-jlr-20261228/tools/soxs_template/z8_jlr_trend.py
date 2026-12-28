"""A common, single per-asset transition table for the JM8 normal allocation."""
from .z8_jlr_core import *
from collections import deque
TRENDS={'link':(2.,2,'all',True),'fast':(1.5,2,'all',True),'slow':(2.5,2,'all',True),
        'pulse':(2.,1,'all',True),'five':(2.,5,'all',True),'price':(2.,2,'price',True),
        'clear':(2.,2,'clear',True),'simple':(2.,2,'all',False),'risk':(2.,2,'split',True),
        'tail':(2.,2,'split',True),'div':(2.,2,'div',True)}
def signals(daily,shape):
    z,wait,kind,rotation=TRENDS[shape]
    latch=[False]*2;until=[-1]*2;
    hist=deque();warning=False;stop=-1;repair=0;result={}
    for i,(day,r) in enumerate(daily.items()):
        on=r['state']=='normal';w=[]
        for j,a in enumerate(r['legs']):
            if not on:latch[j]=False;until[j]=-1
            strong=a['z']>z and (kind=='price' or a['expand'])
            latch[j]=on and (strong or (latch[j]and a['z']>0))
            turn=bool(latch[j]and a['div'])
            issue=turn if kind=='div'else turn or a['weak'] or a['break']
            # A single cooling timer. Consecutive warnings do not create duplicate reductions.
            if on and issue:until[j]=i+wait
            cold=on and i<until[j]
            if cold and kind=='clear':latch[j]=False
            amount=.25 if cold else 1.5 if latch[j] else .7
            if kind=='split'and turn:amount=0.
            w.append(amount if on else 0.)
        if not ((on and any(w))or (r['state']=='spot_only' and r['spot'])):stop=-1;repair=0
        elif stop>=0:
            repair=repair+1 if r['recovered']else 0
            if i-stop>=20 or repair>=2:stop=-1;repair=0
        elif r['warning']and not warning:stop=i
        warning=r['warning']
        if not on:result[day]=dict(block=stop>=0);continue
        if stop>=0:w=[0.,0.]
        total=sum(w);btc=False
        if rotation and total>0:
            now,prior=r['logs']
            ret=sum(a*(x-y) for a,x,y in zip(w,now,prior))/total
            _,btc=jm.kr.route(hist,day,ret-r['btc10'],ret,['noAbsolute'])
        result[day]=dict(block=stop>=0,parent=w,target=[.85*total,0.,0.]if btc else[0.,*w])
    return result
def run():
    daily=jm.data0()[0];rows=[];dates=list(daily)
    for threshold in [0.,1.5,2.,2.5]:
        for j0 in range(2):
            for ph,l,h in spans:
                mask=[v['state']=='normal' and v['legs'][j0]['z']>threshold for t,v in daily.items() if d34[l]<=t<d34[h]]
                rows.append(dict(leg=j0,threshold=threshold,phase=ph,**count(mask)))
    freeze0(C,'trend',{'JLR-C-'+k:v for k,v in TRENDS.items()},dict(support=rows,source={str(f.relative_to(R)):verify(f)for f in (jm.A,jm.I,jm.O)},rule='延续母版正常档突破、过中线才持有、共同止险、BTC相对分位。弱势、放量破位或背离统一为一个冷却状态，失效后只恢复当日许可。首版冷却两期，破坏持续则延长。split在背离当日退出。tail保留原两档尾损。其他状态沿用母版directM与355。ETH、SOL同一张表。原高位上限及影子尾损删减属于风险反证。沿用已有BTC轮换，不改阈值。'))
    one=jm.kr.normal(daily,['shared','noAbsolute','noMin','noRetreat'])
    for c in cost:
        checks=jm.build_caps(one,c)
        cap={t:min([r]+[checks[k][t]for k in ['rsi','day','three']],key=lambda x:sum(x.values())) for t,r in checks['plan'].items()}
        w=jm.make(c,'directM',one,cap)
        np.testing.assert_allclose(w[:,:4],coins(c,'simpleM'),rtol=0.,atol=1e-10)
    log=[]
    for k in TRENDS:
        s=signals(daily,k)
        assert s==signals(dict(list(daily.items())[:-120]),k)|dict(list(s.items())[-120:])
        for c in cost:
            plan=jm.paths(s)[1]
            if k=='tail':
                lim=jm.build_caps(s,c)
                plan={t:min([r,lim['day'][t],lim['three'][t]],key=lambda x:sum(x.values()))for t,r in plan.items()}
            w=jm.make(c,'directM',s,plan)[:,:4];f=f'{c}-{k}.npz';store(C/f,w=w)
            delta=(abs(w-coins(c,'simpleM')).max(1)>1.e-10)
            log.append(dict(key=k,cost=c,file=f,pre=delta[:982].sum(),post=delta[982:1300].sum()))
        print(k,flush=True)
    rowsave(C,'support.csv',rows);rowsave(C,'index.csv',log);finish(C,dict(orders=False,forward=0));print(verified(C))
if __name__=='__main__':run()

