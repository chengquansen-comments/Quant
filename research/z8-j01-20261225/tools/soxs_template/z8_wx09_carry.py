"""WX09: carry unsold lots. WX10: continuous authorization at the order and enhancement layers."""
from .z8_wx07_risk_r2 import *
from . import z8_wx07_risk_r2 as prev,z8_wx08_eval_r2 as ref,z8_wx08_m_eval as archive,z8_wx08_calendar as clocktest
import json
out=R/'z8-wx09-10_20261226'
test=R/'z8-wx10-check_20261226'
native=R/'z8-wx10-baskets_20261226'
final=R/'z8-wx10-eval_20261226'
refs=['J01','B50','J20-50']
labels={'A':'仅跨日旧仓','C':'仅订单连续','D':'订单与增强连续','X':'跨日旧仓与双层连续','Y':'B50叠加跨日旧仓与双层连续','Z':'J20-50叠加跨日旧仓与双层连续'}
variants={};center=[];neighbors={}
for u in labels:
    family=[]
    for age,scale in ([(50,0),(25,0),(75,0)]if u=='A'else [(0,100),(0,105),(0,110)]if u in 'CD'else [(50,100),(25,100),(75,100),(50,105),(50,110)]):
        k=u+str(age or scale)+('-'+str(scale)if age and scale else '')
        variants[k]=(age,scale,int(u in 'DXYZ'),20 if u=='Z'else 0,50 if u in 'YZ'else 0)
        family.append(k)
    center.append(family[0]);neighbors[family[0]]=family[1:]
# Fully replay the 10% extra stress margin as a separate, predeclared comparison.
center+=['X50-110']
neighbors['X50-110']=['X50-105','X50-100']
main=refs+center;names=refs+list(variants)
ids={k:prev.ids[k]if k in refs else ('Z8.WX09-'if k[0]=='A'else 'Z8.WX10-')+k+'@0.1.0'for k in names}
params0={**variants,'J01':(0,0,0,0,0),'B50':(0,0,0,0,50),'J20-50':(0,0,0,20,50)}
more_fields='prior_value old_value age old_hold extra_hold age_left old_settled orig_fraction fraction requested_inc before_pressure approved_pressure boost0 boost post_cap age_amt next_old'.split()
def protocol():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    v=read_json(prev.out/'protocol.json')
    for n,h in v['data_visibility']['code'].items():assert digest(Path(__file__).with_name(n))==h,n
    for n,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/n)==h,n
    p=dict(strategy_id='Z8.WX09-10',strategy_version='0.1.0',capital=size,windows=v['windows'],costs=v['costs'],variants=ids,baseline=j1,controls=[ids[k]for k in refs])
    p['parameters']=dict(primary=center,labels=labels,neighbors=neighbors,settings=params0,scenarios=cases,spans=spans,events=regions,split=982,limits=gate.LIMITS,fields=fields,extra=more_fields,shock=G.SEVERE.tolist(),
       support='事前按WX08卖单未成且下次同币仍卖的锚价近似。J01主成本旧仓与新增同日，前后段30/13天；压力27/13天。原订单分档主11/0天、压10/0天，增强25/0天。强冲击附近稀疏，保留分步跨日减量和确认后放行，连续额度只用于已有硬约束，不以孤立胜负择阈值。',
       question='前次减仓未成且同币仍有退出义务时，滚动占用新增额度能否阻断风险累积。消除25点跳档会否因更充分使用风险额度而扩大损失。两机制分别、联合以及在B50和J20-50之上验证。原始日线和价格规则不变。若仅靠减少平均名义、牺牲收益或少数事件改善，不推荐替换。',
       WX09='在每次08时执行前核对上一委托窗口同币实际未平数量，只保留当前仍计划减掉的重叠量。按老批次优先核减，跨一次未成占用50%、两次75%、三次87.5%，一般为1-(1-h)^龄，h另测25/75%。总占用以新增请求为限。并用B50时两限制取严，不相加。仅在原开盘改单时按已确认卖出老批次数量更新，未确认者延至下个日级决策，目标已回升消除卖出需求时不重复冻结。当前持仓本身继续全额参与保证金风控，禁止重复借出。',
       WX10='原风险检查使用满额、75%、50%、25%、0。C只把订单新增额度改为连续，D同时连续化上游增强，X叠加A，Y、Z再分别叠加B50和联合。保持资产维持保证金分档、原风险85%上限、名义上限、旧仓占用、增强步长、费用和第三仓预留；上游维持原1.10倍全不利冲击；订单按原冲击100%及105/110%敏感性，后两者同时要求原冲击合格。逐腿先对旧仓加拟新增进行检查，未平卖出不给信用。满足约束的新增比例取连续最大可行值（28轮二分，向下截断），存量已越界不新增。无强制扩仓或收缩既有卖单。分档是交易所维持保证金，保持不变。',
       tests='主压完整组合、前后982/318、同仓平均敞口匹配、同预留现金、虚拟无HYPE、第三仓四个单项替换及全换、原生94期固定与复利。主规格含原冲击与X50-110，延迟一天、薄量、穿价5bp、半成交、自身轮换受阻、统一采用WX08已冻结的J01和B50两套受阻日。按实际成交时序记账，计重叠金额时间，强冲击1.10倍和极端1.25倍模拟不足及新增先成。日期分组与同一风险期不重复声称独立。五行、周期与势能作诊断。',audit='按正式J01对每个主规格逐一撤销13段、年度、前三段双成本交叉、前三单日；非重叠126/252首尾，扩展和504滚动从631起每126期隔一日训练，按两成本较低共同Calmar最高在主规格与对照中选择。6/8块PBO，纳入WX01/06/07/08已还原同窗路径，DSR、累计试验敏感性和63/126连续块5000次。比较三对照，归因及相对配对按相同日历。无稀疏豁免，已见历史。')
    p['execution']=v['execution']+' 收盘可见的信号和额度决定目标。交易分批只在已有08时及开盘时段内按成交确认核减，四币同一规则。长窗V7与第三仓代理；原生第三仓机制不改。'
    p['scoring']='正式J01双成本Calmar均改善；年化提高20点且日历最大回撤不升，或年化不降且回撤降5点。全套z2-robustness@1.0.0。另要求两成本强冲击峰值和预警日不增加且至少一项改善，极端不足日不能增加，配对受阻场景若出现新增危险须单列。未全过不晋级，独立前瞻零。'
    p['data_visibility']=dict(parents={d.name:verified(d)for d in [prev.out,ref.final,archive.final,clocktest.challenge,prev.native]},features=digest(prev.out/'features.npz'),code={Path(f).name:digest(Path(f))for f in [__file__,prev.__file__,fixed.__file__,du.guard.__file__,du.settled.__file__,gate.__file__,du.__file__,G.__file__]})
    return p
def frontier(feasible):
    if feasible(1.):return 1.
    if not feasible(0.):return 0.
    lo,hi=0.,1.
    for i in range(28):
        mid=(lo+hi)*.5
        if feasible(mid):lo=mid
        else:hi=mid
    return lo
def edit(src):
    src=prev.edit(src)
    def rep(a,b):
        nonlocal src
        assert src.count(a)==1,a
        src=src.replace(a,b)
    rep('            unconstrained=(planned-held)*eq/px','''            f=wxgate(i,held,planned-keep,eq,f)
            unconstrained=(planned-held)*eq/px''')
    rep('wxsold(i,amount*anchor[j])','wxsold(i,j,amount,anchor[j])')
    rep('                orders.append([day,kind,int(j)', '''                if j<4 and not buy:wxfinish(i,j,filled,anchor[j])
                orders.append([day,kind,int(j)''')
    rep('elif cap<1 and (cap>0 or rotate):','elif cap<1 and (cap>0 or (rotate if wxblocked is None else wxblocked[i])):')
    return src
sim0=lru_cache(None)(fixed.locally(prev.instrument.__wrapped__,edit=edit))
@lru_cache(None)
def upper_source():
    s=inspect.getsource(du.guard.bind)
    key='        actual=allowed+bump*capacity'
    assert s.count(key)==1
    env=dict(vars(du.guard))
    exec(s.replace(key,'        capacity=wxupper(i,capacity,allowed,bump,carry,eq,reserve,common)\n'+key),env)
    return env['bind']
def engine(sim,upper):
    bind=fixed.locally(upper_source(),wxupper=upper)
    budget=fixed.locally(du.budget_bind,guard=SimpleNamespace(bind=bind))
    mod=SimpleNamespace(**(vars(du)|dict(budget_bind=budget)))
    g24=SimpleNamespace(**(vars(fixed.guard24)|dict(du=mod)))
    return fixed.locally(fixed.run_engine,simulator=sim,guard24=g24)
def remaining(queue,amt):
    rest=[]
    for age,q in queue:
        take=min(q,amt);amt-=take
        if q>take+1.e-10:rest.append((age,q-take))
    assert amt<1.e-7
    return rest
def roll(queue,want):
    result=[]
    for age,q in queue:
        matched=min(q,want);want-=matched
        if matched>1.e-10:result.append((age+1,matched))
    if want>1.e-10:result.append((0,want))
    return result
def execute(c,k,case='normal',sch=None,native=None,continuous=False,alt=None,blocked=None):
    start=0 if native is None else du.dates.index(native[1][0])
    count=len(du.dates if native is None else native[1])-1
    active=k;plan=[]
    for t in range(count):
        active=(sch or {}).get(t,active);plan.append(params0[active])
    A=np.zeros((count,len(fields)));P=np.zeros((count,len(more_fields)));L=np.zeros((count,4,6))
    level=0.;X=prev.feat()
    if not np.any(du.control[c]['dyn25'][:,3]):X=X.copy();X[:,3]=.5
    Q=[[] for j in range(4)];live=[[]for j in range(4)]
    early=np.zeros(4);prices=np.zeros(4);power=basehold=0.
    shocks={k:G.SEVERE*(k/100) for k in (100,105,110)}
    limits=np.array([t[0][-1]for t in du.settled.TABLE])
    def pressure(pos,shock,money):
        return G.stress(pos[None,:],shock,money,du.settled.TABLE)[0]
    def upper(i,original,allowed,bump,carry,eq,reserve,common):
        v=original
        if plan[i][2] and v<1. and np.any(bump>0):
            balance=eq*(1.-reserve);mass=abs(carry)/balance
            def good(z):
                x=np.maximum(mass,abs(common)*np.repeat(allowed+z*bump,[4,3]))
                if reserve>1.e-9 and x.sum()*(1-reserve)+reserve>.90+1.e-9:return False
                try:return pressure(x*np.sign(-G.SEVERE),G.SEVERE*1.1,balance)<=.85
                except ValueError:return False
            v=frontier(good)
            assert v>=original-1.e-8 and (v<=0 or good(v))
        P[i,12:14]=original,v
        return v
    def gate_order(i,held,add,eq,original):
        scale=plan[i][1];v=original
        if scale and np.any(add):
            def good(f):
                test=held+f*add
                if np.any(abs(test)*eq*np.maximum(1.,1.+shocks[scale])>limits):return False
                try:
                    if pressure(test,G.SEVERE,eq)>.85:return False
                    return scale==100 or pressure(test,shocks[scale],eq)<=.85
                except ValueError:return False
            v=frontier(good)
            assert 0<=v<=1 and (v==0 or good(v))
            if v<1-1.e-8:assert not good(v+1.e-8)
        P[i,7:12]=original,v,abs(add).sum()*eq,pressure(held,G.SEVERE,eq),pressure(held+v*add,G.SEVERE,eq)
        return v
    def cap(i,carry,w,initial):
        nonlocal level
        u='J';a=plan[i][3]
        if not a:level=0.;return
        mx=np.maximum(abs(carry)/initial,abs(w))
        pressure=G.stress((mx*np.sign(-G.SEVERE))[None,:],1.1*G.SEVERE,initial,du.settled.TABLE)[0]
        f=mx[:4];obs=X[start+max(0,i-int(case=='delay'))]
        liq=float(f@obs/f.sum())if f.sum()>1.e-12 else .5
        want=max(0.,min(1.,(pressure-.50)/.35))*a*.01*(.5 if u=='R'else liq)
        level+=max(-.05,min(.05,want-level))
        A[i,:5]=pressure,liq,want,level,sum(abs(w[:4]))*level*initial
        w[:4]*=1-level
    def charge(fills):
        return sum(prices[j]*q*(1.-(1.-power)**age) for j in range(4) for age,q in remaining(live[j],fills[j]) if age>0)
    def stage(i,r,px,red,t,o,n):
        nonlocal power,basehold
        power=plan[i][0]/100.;early[:]=0;prices[:]=px[:4]
        for j in range(4):
            wanted=max(0.,-r[j]);before=sum(q for a,q in Q[j])
            live[j]=roll(Q[j],wanted);Q[j]=[]
            oldamt=sum(q for age,q in live[j]if age>0)
            maxage=max([0]+[a for a,q in live[j]])
            L[i,j,:4]=before,oldamt,maxage,wanted
            P[i,0]+=before*px[j];P[i,1]+=oldamt*px[j];P[i,2]=max(P[i,2],maxage)
            P[i,15]+=sum(age*q*px[j]for age,q in live[j])
            assert abs(oldamt-min(before,wanted))<1.e-7
        buy=r[:4].clip(min=0)@px[:4];sell=(-r[:4]).clip(min=0)@px[:4]
        A[i,5:7]=buy,sell
        basehold=min(buy,sell)*(plan[i][4]/100.)
        oldhold=min(buy,charge(early))if power and P[i,1]>0 else 0.
        P[i,3:6]=oldhold,max(0.,oldhold-basehold),oldhold
        hold=max(oldhold,basehold)
        if hold<=0:return False
        A[i,7]=hold
        if not t<o<min(n,t+1440):A[i,10]=hold
        return True
    def sold(i,j,q,px):
        A[i,8]+=q*px;early[j]+=q
        L[i,j,4]+=q
        P[i,6]+=max(0.,min(q,L[i,j,1]-(early[j]-q)))*px
    def finish_sale(i,j,filled,price):
        Q[j]=remaining(live[j],filled);left=sum(q for a,q in Q[j])
        L[i,j,5]=left;P[i,16]+=left*price
        assert abs(left+filled-L[i,j,3])<1.e-7
    def allow(i,j,first,r,filled,lot,minimum,px,anchor):
        buy,sell,hold,done=A[i,5:9]
        assert 0<=done<=sell+1.e-5
        adjusted=hold/buy
        if not first:
            locked=min(buy,charge(early))
            block=max(locked,basehold*(1-min(1.,done/sell)))
            A[i,9]=max(0.,hold-block);A[i,10]=block
            P[i,5]=locked
            adjusted=block/buy if P[i,3]>1.e-12 else adjusted*(1.-min(1.,done/sell))
            A[i,12]+=filled*anchor
        limit=np.floor(max(0.,(1.-adjusted)*r-filled)/lot+1.e-9)*lot
        limit=min(limit,max(0.,r-filled))
        if limit*px<minimum-1.e-8:limit=0.
        assert filled+limit<=r+1.e-8
        if not first:A[i,11]+=(filled+limit)*anchor
        return limit
    def sim(amt,fix):
        return fixed.locally(sim0(amt,fix),wxcap=cap,wxstage=stage,wxsold=sold,wxallow=allow,wxfinish=finish_sale,wxgate=gate_order,wxblocked=blocked)
    fn=engine(sim,upper)
    y=fn(c,j1,size,case,native=native,fixed=not continuous,alt=alt)
    np.testing.assert_allclose(L[1:,:,0],L[:-1,:,5],atol=1.e-8)
    np.testing.assert_allclose(A[:,7],A[:,9]+A[:,10],atol=1.e-6)
    assert np.all(A[:,7]<=A[:,5]+1.e-6)and np.all(A[:,11]<=A[:,5]-A[:,10]+1.e-5)
    assert np.all(P[:,3]<=P[:,1]+1.e-5)
    if native is not None:return y
    raw=du.control[c][fixed.spec[j1][0]]
    np.testing.assert_array_equal(y.intent,raw if case!='delay' else np.vstack([raw[:1],raw[:-1]]))
    y.stage=A;y.roll=P;y.lots=L
    return y
def full(task):
    c,k,s=task;y=execute(c,k,s)
    d=observe(y,c);o,p,b=flowdetail(y);hi=heavy(y)[1][:,:2];first=peaks(y)
    d.update(sales=o,peaks=p,bought=b,stage=y.stage,chosen=y.source['chosen'],roll=y.roll,oldlots=y.lots,first=first,severe=hi)
    assert np.all(first[:,1]<=p[:,2]+1.e-9) and np.all(p[:,2]<=p[:,3]+1.e-9)
    assert np.all(first[:,2]<=hi[:,0]+1.e-9)
    np.testing.assert_allclose(o[:,:,:,1].sum(1),d['flow'][:,1:,0],atol=1.e-6)
    np.testing.assert_allclose(y.stage[:,5:7],np.column_stack([d['order'][:,0,0],d['order'][:,1:,0].sum(1)]),atol=1.e-6)
    if k in refs:
        with np.load(ref.path(k,c,s))as z:
            for name in ['nav','cal','book','sales','bought','peaks','chosen','stage']:np.testing.assert_allclose(d[name],z[name],atol=1.e-7,rtol=1.e-11)
    dest=out/'parts'/f'{c}-{k}-{s}.npz';store(dest,**d)
    return dict(cost=c,key=k,scenario=s,file=dest.name,sha256=digest(dest),error=y.source['error'])
def run():
    (out/'parts').mkdir(parents=True,exist_ok=True)
    p=protocol();freeze(out,p);print('frozen',digest(out/'protocol.json'),flush=True)
    jobs=[(c,k,s)for k in names for c in cost for s in (cases if k in main else ['normal'])]
    results=[]
    with ProcessPoolExecutor(5,initializer=base.boot,initargs=(base.prepare(),))as pool:
        for i,r in enumerate(pool.map(full,jobs)):
            results.append(r)
            if i%12==0:print(i,len(jobs),r['key'],flush=True)
    rowsave(out,'index.csv',results)
    finish(out,dict(paths=len(results),max_error=max(t['error']for t in results),forward=0))
    print(verified(out))
if __name__=='__main__':run()
