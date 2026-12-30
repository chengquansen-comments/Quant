"""JX137–140. Causal target stress and incremental execution limits around the wood/fire parent."""
from .z8_jx136_diagnosis import *
from . import z8_jx136_diagnosis as base136,z8_jx137_guard as protected
import inspect
out=ROOT/'trial'
spec={}
def add(n,title,close='none',submit=False,wait=False,line=.85,step=.025):
    k=tag(n,title)
    spec[k]=dict(close=close,submit=submit,wait=wait,line=line,step=step)
    return k
budget=add(137,'budget','budget')
new=add(138,'new','new',True)
trim=add(138,'trim','budget',True)
queue=add(139,'settle',wait=True)
focus=add(140,'joint','budget',True,True)
main=[budget,new,trim,queue,focus]
submit=add(138,'submission',submit=True)
caps=[add(140,'new','new',True,True),add(140,'close','budget',False,True)]
near={}
for k in main:
    p=spec[k]
    near[k]=[add(int(k[5:8]),k.split('-')[1].split('@')[0]+v,**(p|({'step':q}if k==queue else {'line':l})))for v,l,q in [('L',.8,.0125),('H',.90,.05)]]
variants=list(spec)
default=dict(close='none',submit=False,wait=False,line=.85,step=.025)
# A causal JX109 shadow. Only the current close target and the current order's
# pre-fill risk approval are exposed to the candidate, never later fills or price marks.
def stack(a,b):
    return np.maximum(abs(a),abs(b))+np.where(a*b<0.,np.minimum(abs(a),abs(b)),0.)
def stress(x,v):
    return float(pressures((np.sign(-g.SEVERE)*x)[None,:],v,1.3,.45,.15)[0])
def cleared(held,add,f,eq):
    return (abs(held)+f*abs(add))*eq/size
@lru_cache(2)
def reference(c,mode):
    if mode=='replace':mode='normal'
    y=trial.engine(c,j109,mode)
    np.testing.assert_allclose(y.nav,prior(j109,c,mode)['nav'],rtol=1.e-10,atol=1.e-6)
    t=y.trace
    core=[q['goal_core'] for q in t]
    orders={}
    for i,d,f0,tier,eq,x,a,v,b,px,held,planned in y.source['bounds']:
        add=planned-du.settled.p.overlap(held,planned)
        # Use only the order's contemporaneous price, held units and approved fraction.
        Q=cleared(held,add,f0,eq)
        Q[4:]=stack(t[i]['pre_core'][4:],core[i][4:])
        assert (i,d)not in orders
        orders[i,d]=(px,Q,stress(Q,max(t[i]['prior'],t[i]['goal'])),f0)
    return core,orders
class Control(trial.Daily):
    def __init__(self,c,k,mode,schedule):
        self.c=c;self.case=mode;self.risk=np.zeros(3);self.last='';self.sequence=[];self.rules=[]
        for i in range(len(du.dates)):
            if schedule and i in schedule:k=schedule[i]
            self.sequence.append(trial.spec[wood5]if k!=j109 else dict(steps='',scope='',h=5,slow=10))
            self.rules.append(spec.get(k,default))
        self.shadow,self.orders=reference(c,mode)
        self.record={};self.calls={}
    def cap(self,i,actual,base,old,third,granted):
        rule=self.rules[i];raw=actual-1.
        before=base*np.repeat(actual,[4,3]);ref=self.shadow[i]
        # Only enhancements above the shadow's authorized per-sleeve notional can be withheld.
        g0=np.array([sum(abs(base[:4])),sum(abs(base[4:]))])
        matched=np.where(ref*base>0.,abs(ref),0.)
        refn=np.array([sum(matched[:4]),sum(matched[4:])])
        held=np.where(old*base>0.,abs(old),0.)
        hn=np.array([sum(held[:4]),sum(held[4:])])
        extra=np.minimum(raw,np.maximum(0.,g0*(1.+raw)-refn)/np.maximum(g0,1.e-10))
        original=raw.copy()
        lag=0.;withheld=0.;cutold=0.
        if rule['wait'] and max(extra)>1.e-10:
            # An original sender can release risk only by shrinking its marked inventory.
            for j in range(2):
                if extra[j]<1.e-10:continue
                other=1-j;sl=slice(0,4) if other==0 else slice(4,7)
                target=base[sl]*(1.+raw[other])
                outstanding=sum(np.maximum(0.,abs(old[sl])-np.where(target*old[sl]>0.,abs(target),0.)))
                retained=max(0.,hn[j]-max(refn[j],g0[j]))
                need=max(0.,extra[j]*g0[j]-retained)
                room=rule['step'] if outstanding<=1.e-9 else 0.
                blocked=max(0.,need-room)/max(g0[j],1.e-10)
                lag+=blocked*g0[j];raw[j]-=blocked;extra[j]-=blocked
        rd=rule['close']
        if rd=='new':
            extra=np.minimum(extra,np.maximum(0.,g0*(1.+raw)-hn)/np.maximum(g0,1.e-10))
        lo=raw-extra
        def pressure(bump):
            return stress(stack(old,base*np.repeat(1.+bump,[4,3])),third)
        peak=pressure(original)
        if rd!='none' and max(extra)>1.e-10 and pressure(raw)>rule['line']:
            # Incremental stress is piecewise linear between tier breaks. Bisect only
            # on the positive, same-direction discretionary increment.
            a0=0.;b0=1.
            if pressure(lo)<rule['line']:
                for _ in range(15):
                    mid=(a0+b0)/2.
                    if pressure(lo+extra*mid)<=rule['line']:a0=mid
                    else:b0=mid
            reduced=lo+extra*a0
            withheld=sum((raw-reduced)*g0)
            cutold=sum(np.maximum(0.,np.minimum(hn,g0*(1.+raw))-g0*(1.+reduced)))
            if rd=='new':assert cutold<1.e-8
            raw=reduced
        assert min(raw)>-1.e-9 and max(raw-original)<=1.e-9
        final=base*np.repeat(1.+raw,[4,3])
        self.record[i]=(stack(old[4:],final[4:]),third)
        return 1.+raw,dict(preRisk=peak,postRisk=pressure(raw),lagged=lag,refused=withheld,soldold=cutold)
    def limit_order(self,i,d,f0,held,add,eq,px):
        rule=self.rules[i];refpx,ref,baseRisk,shadow=self.orders[i,d]
        np.testing.assert_allclose(px,refpx,atol=1.e-9,rtol=1.e-10)
        oldv,third=self.record[i]
        def risk_of(f1):
            x=cleared(held,add,f1,eq);x[4:]=oldv
            return stress(x,third)
        proposed=risk_of(f0);result=f0
        limit=max(rule['line'],baseRisk)
        if rule['submit']and f0>0 and proposed>limit+1.e-9 and max(abs(add[:4]))>1.e-10:
            a=0.;b=f0
            if risk_of(0.)<limit:
                for _ in range(16):
                    u=(a+b)*.5
                    if risk_of(u)<=limit:a=u
                    else:b=u
            result=a
        assert 0<=result<=f0
        self.calls[i]=dict(request=f0,accepted=result,shadow=shadow,submitted=proposed,authorized=risk_of(result),riskCap=limit,restricted=(f0-result)*sum(abs(add[:4]))*eq/size)
        return result
def routed_simulator(size,fixed,controller):
    # Source-bound instrumentation. Leave the historical replay and registered parameters untouched.
    src=inspect.getsource(du.settled.replay)
    def change(a,b):
        nonlocal src
        assert src.count(a)==1,a
        src=src.replace(a,b)
    change('    SEED=seed','''    SEED=float(size)
    details=[];coinp=[];closing_target=[];budget=[];indexes=[SEED];limits_hit=[]''')
    change('        nominal=abs(test)*eq','''        nominal=abs(test)*eq''')
    change('        total=nav[-1]','''        total=nav[-1]
        if fixed:
            external=SEED-total
            cash+=external
            liquid0+=external
            total=SEED''')
    change('        hold.append(v7)','''        hold.append(v7)
        budget.append(common*initial)
        anchor0=a[t-1,:,3] if t else price
        closing_target.append(common*initial/anchor0)''')
    change('            f=fraction(held,planned-keep,eq,day)','''            pre=len(capacity)
            f=fraction(held,planned-keep,eq,day)
            f=guard_increment(i,day,f,held,planned-keep,eq,px)
            unconstrained=(planned-held)*eq/px
            after=(keep+f*(planned-keep)-held)*eq/px
            by_tier=int(len(capacity)!=pre)''')
    change('            request[(abs(request*px)<minimum)', '''            before_min=request.copy()
            request[(abs(request*px)<minimum)''')
    change('            events.append((day,kind,float(f)', '''            limits_hit.append((i,day,float(f),by_tier,eq,unconstrained.copy(),after.copy(),before_min,request.copy(),px.copy(),held.copy(),planned.copy()))
            events.append((day,kind,float(f)''')
    change('                oid=len(orders)','''                oid=len(orders)
                touched=False;deep=False;first_fill=0.''')
    change('                    for h in np.flatnonzero(vol*participation>=lot[j]):','''                    if stressmode=='depth_free' and j<4:
                        vol=np.where(vol>0,(remain+lot[j])/participation,0.)
                    if j<4:
                        touched=touched or bool(np.any(bars[:,1]<limit if buy else bars[:,2]>limit))
                        deep=deep or bool(np.any(vol>0))
                    for h in np.flatnonzero(vol*participation>=lot[j]):''')
    change('                        remain-=amount','''                        if begin==submit:first_fill+=amount
                        remain-=amount''')
    change('                orders.append([day,kind,int(j)', '''                details.append((i,day,j,buy,int(reduce[j]),flat[j],float(r),float(anchor[j]),filled,notional,remain,touched,deep,first_fill))
                orders.append([day,kind,int(j)''')
    change('        legs.append(part)','''        coinp.append(pieces[:4].copy())
        legs.append(part)''')
    change("allocation.observe(i,total,closing,part.copy())","allocation.observe(i,total,SEED if fixed else closing,part.copy())")
    change('        daily.append(float(closing));daily_t.append(turn/start)','''        daily.append(float(indexes[-1]*closing/SEED if fixed else closing))
        daily_t.append(turn/start)
        if day in common_days:indexes.append(daily[-1])''')
    change('    for day,at,closing,bal,saved,v in days:', '''    common_days=set(dates[1:])
    for day,at,closing,bal,saved,v in days:''')
    change('        start=closing','        start=SEED if fixed and day in common_days else closing')
    change('    return dict(legs=np.stack(legs),nav=nav,calendar=daily,','''    rawlegs=np.stack(legs);flows=np.asarray(contributions)
    idx=np.asarray(indexes)
    assert len(idx)==len(nav) and min(idx)>0.
    base=SEED if fixed else nav[:-1]
    np.testing.assert_allclose(rawlegs.sum(1),nav[1:]-base,rtol=0,atol=1.e-5)
    np.testing.assert_allclose(np.diff(idx)/idx[:-1],rawlegs.sum(1)/base,rtol=0,atol=1.e-10)
    if not fixed:np.testing.assert_array_equal(nav,idx)
    weight=(idx[:-1]/base)[:,None]
    contributions=flows*weight
    return dict(legs=rawlegs*weight,nav=idx,calendar=daily,raw=rawlegs,balances=nav,coinp=np.array(coinp),requests=details,
                bounds=limits_hit,chosen=np.array(budget),goals=np.array(closing_target),rawflow=flows,''')
    env=dict(vars(du.settled),size=size,fixed=fixed,guard_increment=controller.limit_order)
    exec(compile(src,'<J30 accounting>','exec'),env)
    return env['replay']

def runpath(c,k,mode='normal',schedule=None):
    controller=Control(c,k,mode,schedule)
    gf=locally(protected.bind,review=controller,execution_case={'half3':'half','block3':'blocked'}.get(mode,'normal'),volatility=inputs().sd.copy(),symidx={s:j for j,s in enumerate(names)},policy_at=lambda i:parent128.no_policy,omit_oil=False)
    facade=SimpleNamespace(simulator=lambda amount,fixed:routed_simulator(amount,fixed,controller))
    proxy=locally(src53.bind,Recipe=first96.Rule,localguard=SimpleNamespace(bind=gf),fix=facade)
    y=proxy(c,flow,'normal'if mode in ('half3','block3','replace')else mode)
    assert len(y.trace)==len(controller.calls)
    for i,q in enumerate(y.trace):q.update(controller.calls[i])
    return y

def worker(t):
    c,k,mode=t;y=runpath(c,k,mode)
    z=fix.diagnostics(y,c,size);b=z['book']
    core=np.column_stack((z['hold'][:,:4,0],y.source['chosen'][:,4:]))/size
    tr=y.trace;val=lambda n:np.array([q[n]for q in tr])
    assert max(val('slots'))<=3 and min(val('reserve')-val('prior'))>=-1.e-9
    np.testing.assert_allclose(val('old_full'),val('prior')+val('returned'),atol=1.e-10)
    np.testing.assert_allclose((val('bank')+val('profit'))*size,np.r_[0.,np.cumsum(val('third'))[:-1]],atol=1.e-5)
    np.testing.assert_allclose(g.stress(core,g.SEVERE,size,TABLE),b[:,22],atol=1.e-10)
    old=val('pre_core');goal=val('goal_core')
    live=b[:,5]/size
    # Turnover envelope includes both sides of a reversal. Correlated assets receive no offset.
    stacked=np.maximum(abs(old),abs(goal))+np.where(old*goal<0.,np.minimum(abs(old),abs(goal)),0.)
    stacked*=np.sign(-g.SEVERE)
    keep=sum(val(n)for n in 'lagged refused restricted'.split())>1.e-10
    stress=[];vectors=[]
    for name,shock,drop,mm in scenes:
        for label,weights,v in [('close',core,live),('overlap',stacked,val('opening_overlap'))]:
            signal=pressures(weights,v,shock,drop,mm)
            hit=signal>=1.
            stress.append(dict(cost=c,key=k,scenario=mode,test=name,clock=label,peak=signal.max(),date=tr[int(signal.argmax())]['day'],days85=sum(signal>.85),days100=sum(hit),episodes=sum(np.diff(np.r_[0,hit].astype(int))>0),keep_days=sum(keep),keep_peak=max(signal[keep],default=0.),keep85=sum(keep&(signal>.85)),keep100=sum(keep&hit)))
            vectors.append(signal)
    log=[]
    if mode=='normal' or k in [focus,wood5]:
        for i,q in enumerate(tr):
            log.append(dict(cost=c,key=k,scenario=mode,held=','.join(s for s in names if q[s+'_qty']>1.e-10)or'CASH',**{n:q[n]for n in 'signal day winner equity room reserve prior old_full budget goal actual_usd returning bank profit cratio vratio resize fee third turn short pushed release age_hold hold retained request_usd head blocked returned skip rate opening_overlap live_nominal slots fire preRisk postRisk lagged refused soldold request accepted shadow submitted authorized riskCap restricted'.split()}))
    return ({n:z[n]for n in ('nav','cal','book')},log,stress,np.stack(vectors))


def pack(job):
    c,mode,group=job;items=[]
    for k in group:
        v=worker((c,k,mode))
        if k in (wood5,j109):
            prev=prior(k,c,mode)
            for n in ('nav','book','cal'):np.testing.assert_allclose(v[0][n],prev[n],atol=1.e-6,rtol=1.e-9)
            np.testing.assert_allclose(v[3],prev['pressure'],atol=1.e-10)
        items.append((k,c,mode,v))
    return items
def run():
    out.mkdir(parents=True,exist_ok=True)
    with catalog_lock(out):
        jobs=[(c,mode,([wood5,j109]+variants if mode in ['normal','delay']else [wood5,*main]))for mode in modes for c in cost]
        p=read_json(base136.out/'protocol.json')
        p.update(strategy_id='Z8.JX137-140',variants=spec,baseline=wood5,controls=references,parameters=dict(primary=main,neighbors=near,jobs=jobs,events=m.groups(),scenes=scenes,
            why='冻结1.3倍严重压力、85%原保护线，80/90%相邻压力作对照。JX132五期转配日85%上侧8段下侧34段，80及90%上侧9及6段。原2.5点迁移，邻域1.25与5。禁止用两次越界日选门槛。'),
            execution='固定75000、原纽约共同日及UTC20完成后的日线决策，原345和第三仓次开，单边10/30基点。JX109以当次可见的收盘目标及下单前分档允许量作为因果对照。137按旧新仓逐腿不抵销，1.3倍压力和第三仓45%下跌15%维持率，按剩余压力连续缩减超出JX109的转配。138只限新增与同时撤已有超额两组，均在原有报单时点把新增加密的风险压在85%和JX109同刻原批准风险较高者内。仅在原下单前缩小数量，不能新建买卖点、放大订单或阻止减仓。139迁出方仍有未退出旧仓时不批新转入，放行后每期最多加2.5个本金点。140联合。基础仓目标保留，极端压力限制可先缩减增强。沿用原压力场景。布油对照仅关闭第三仓新增动作。',
            scoring='首要检验正常、延迟、薄量、半成、阻断、积压、占用费及撤布油下是否相对JX109没有新增达到100%的压力日，分收盘及新先成旧未平。85%预警、超额损失另报。双成本增量均保留至少八成作为观察标准，仍执行原J01与JX109及木火5期、年化20点或减回撤5点、匹配、延迟、PBO、DSR、126/252、邻域、季度滚动、撤最大及前三、独立前瞻。',data_visibility=dict(parent=checked(base136.out),code={Path(n).name:digest(Path(n))for n in [__file__,protected.__file__,trial.__file__,fix.fixedlib.__file__,du.settled.__file__]},tiers=digest(g.TIERS)))
        freeze(out,p)
        state=prepare();items=[]
        with ProcessPoolExecutor(2,initializer=boot,initargs=(state,))as pool:
            for i,a in enumerate(pool.map(pack,jobs)):
                items.extend(a);print(i+1,len(items),flush=True)
                if i==1:store(out/'normal.npz',dates=du.dates,nav=np.stack([u[3][0]['nav']for u in items]),keys=[u[0]for u in items],costs=[u[1]for u in items])
        collect(items,out)
        seal(out,dict(count=len(items),forward=0));print(checked(out))
if __name__=='__main__':run()
