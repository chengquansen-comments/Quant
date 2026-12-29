"""Follow-up after the first two runs. Independent acceleration and deceleration arms."""
from .z8_mh_carry import *
from . import z8_mh_carry as prev2
V=H/'05-speed'
groups={
  '34':(20,'credit','none'),'35':(20,'off','turn'),'36':(20,'credit','turn'),
  '37':(10,'credit','turn'),'38':(30,'credit','turn'),
  '39':(10,'off','turn'),'40':(30,'off','turn'),
  '41':(20,'credit','fade'),'42':(10,'credit','fade'),'43':(30,'credit','fade'),
  '44':(20,'off','fade'),'45':(10,'credit','none'),'46':(30,'credit','none')}
more={p+'-'+k:(p,*cfg)for p in parents for k,cfg in groups.items()}
extra={k:'Z8.MH'+k[-2:]+'-MX'+k[:2]+'@0.1.0'for k in more}
versions=names|extra
cohort=allarms+list(more)
@lru_cache(12)
def heat(c,n):
    nav=market(c)['x'][:,0]
    r=np.diff(np.log(nav));up=np.maximum(r,0.)**2;signal=np.zeros(len(nav));credit=signal.copy()
    for i in range(252,len(nav)):
        # 252 completed observations are required, no future quantiles or year switches.
        ratio=(up[i-n:i].mean()/max(1.e-14,up[i-252:i].mean()))**.5
        signal[i]=max(0.,1-1/max(1.,ratio))
        credit[i]=signal[i]*int(r[i-20:i].sum()>0 and r[i-10:i].sum()>0)
    return signal,credit
def velocity(c,label):
    n,flag,kind=groups[label]
    u,credit=heat(c,n)
    return credit if flag=='credit'else credit*0.,u*prepared(c)['v_'+kind]
def simulate(c,k,case='normal',scale=None,mask=(),wide=False,early=None):
    if k not in more:return execute(c,k,case,scale,mask,wide,early)
    return m.d.locally(prev2.execute,ribbon=velocity)(c,k,case,scale,mask,wide,early)
@lru_cache(80)
def history(c,k):
    if k in more:return eng.load(V/f'joint-{c}-{k}.npz')
    return get(c,k)
def archive(c,k):
    if k in controls:return late(c,k)
    f=V if k in more else B if k in additions else P
    return eng.load(f/f'{c}-{k}.npz')
def work3(c):
    for k in more:
        x=simulate(c,k);y=joined(c,k[:2],x)
        np.testing.assert_allclose(y['nav'][:CUT+253],history(c,k[:2])['nav'][:CUT+253],rtol=1.e-10)
        store(V/f'{c}-{k}.npz',**x);store(V/f'joint-{c}-{k}.npz',**y)
        print(c,k,time.strftime('%H:%M:%S'),flush=True)
def run3():
    check(B)
    counts=[]
    for c in COST:
        for n in [10,20,30]:
            for l,h in [(252,982),(982,1300)]:
                mask=heat(c,n)[0][l:h]>0
                counts.append(dict(cost=c,n=n,first=l,npos=int(sum(mask)),other=int(sum(~mask)),runs=runs(mask)))
    lock(V,'speed',dict(method='第二轮V7无条件于上涨恢复容易增加原先的深度回撤。用20期正部均方根与252期比较，仅按超出长期常态的比例恢复仓龄，已有减速保护也按相同比例生效。保留原6.25点上限和原风控。前252期不开，10/30敏感性，不以入篮切换。',cohort=more,plan=protocol,support=counts,
            focus=['07-36','10-36'],gates='沿用首轮双成本门槛。各轮全数入库，列原始最高与同时保住双币段和全窗的观察项。'),[I,P,B],versions)
    with ProcessPoolExecutor(2)as pool:list(pool.map(work3,COST))
    seal(V,n=len(COST)*len(more))
if __name__=='__main__':
    try:run3()
    except Exception as e:fail(V,e);raise
