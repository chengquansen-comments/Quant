"""WX07 and WX08. Post-authorization risk caps and confirmation-dependent buy tranches. Research only."""
from .z8_wx06_water import (base,fixed,du,G,nt,regions,gate,j1,spans,cost,cases,coins,Path,read_json,verified,verify,digest,store,freeze,finish,rowsave,observe,flowdetail,data,R,cat,study,folder,size,np,inspect,product,ProcessPoolExecutor,lru_cache,registration,atomic_write,canonical,date)
from . import z8_wx06_water as six,z8_wx06_eval as old,z8_wx02_cycle as clocks
from types import SimpleNamespace
failed=R/'z8-wx07-08_20261226'
out=R/'z8-wx07-08-r2_20261226'
test=R/'z8-wx08-check_20261226'
native=R/'z8-wx08-baskets-r2_20261226'
final=R/'z8-wx08-eval_20261226'
labels={'L':'WX07 量与冲击','R':'WX07 纯压力对照','B':'WX08 按卖出确认放行','T':'WX08 仅等开盘对照','J':'WX07 与 WX08 联合'}
variants={};center=[];neighbors={}
for u in labels:
    for a,b in ([(20,0),(10,0),(30,0)]if u in 'LR' else [(0,50),(0,25),(0,75)]if u in 'BT' else [(20,50),(10,50),(30,50),(20,25),(20,75)]):
        k=u+str(a or b)+('-'+str(b)if u=='J'else '')
        variants[k]=(u,a,b)
    family=[k for k in variants if k[0]==u]
    center.append(family[0]);neighbors[family[0]]=family[1:]
names=['J01',*variants];main=['J01',*center]
ids={n:(j1 if n=='J01' else ('Z8.WX07-'if n[0] in 'LR'else 'Z8.WX08-')+n+'@0.1.0')for n in names}
panel=clocks.tape29.panel
fields='stress illiquid want haircut reserved_cut request_buy request_sell hold_first confirmed open_unlock withheld final_released first_fills'.split()
def inputs():
    a=data(panel,'volume');res=[]
    with np.load(clocks.f21.study/'inputs.npz')as z:
        ds=z['dates'].tolist();cut=z['cut']
    x=np.full((len(ds),4,2),np.nan)
    for j,s in enumerate(coins):
        source=[r for r in a if r['asset']==s]
        days=np.array([r['day']for r in source]);v=np.array([float(r['approx'])for r in source])
        log=np.log([float(r['contract_close'])for r in source])
        impact=np.r_[np.nan,abs(np.diff(log))/v[1:]]
        assert min(v)>0 and np.all(days[1:]>days[:-1])
        for t,i in enumerate(np.searchsorted(days,cut[j],side='right')-1):
            if i<22:continue
            assert days[i]<=cut[j,t]<=ds[t]
            x[t,j]=[(v[i-21:i]>v[i]).mean(),(impact[i-21:i]<impact[i]).mean()]
            res.append(dict(t=t,day=ds[t],asset=s,asof=days[i],low_volume=x[t,j,0],impact=x[t,j,1]))
    assert np.isnan(x[:982,3]).all() and np.isfinite(x[-1]).all()
    return x,res
def protocol():
    note=failed/'failed_run.json'
    if not note.exists():base.write_frozen(note,dict(protocol_sha256=digest(failed/'protocol.json'),error='分批买入上限变量误覆盖旧账本的预算序列，首次同步买卖后停止。更换局部变量名，按同协议全部重放。',parts={q.name:digest(q)for q in (failed/'parts').glob('*.npz')}))
    p=six.setup()
    p['data_visibility']['prior_failure']=digest(note)
    p.update(strategy_id='Z8.WX07-08-r2',variants=ids,controls=[j1,ids['R20'],ids['T50']])
    p['data_visibility'].update(upstream={v.name:verified(v)for v in [six.out,old.final,panel,clocks.f21.study]},script=digest(Path(__file__)))
    p['parameters']=dict(primary=center,labels=labels,neighbors=neighbors,settings=variants,scenarios=cases,events=regions,split=982,spans=spans,limits=gate.LIMITS,fields=fields,shock=G.SEVERE.tolist(),
      question='相同J01上限、日级时钟与345价格。L在原目标和已持风险较高且退出条件差时提前回收部分加密敞口，R去掉流动性。B只分批放行与计划卖出重叠的加密买入，T去掉成交确认。J共同执行。若压力下降仅因降仓、收益不保、危机或首次确认集中，不升级。',
      support='冻结前WX06主成本强冲击45/50/55%及以上，前306/262/199天，43/43/48段，后98/88/64天，14/16/17段。85%前14天6段、后0；压前16天8段、后0。主同步卖买前255后102，首段未全卖67/27，卖单部分成交1/7。仅按连续强度和步进，85%是继承预警线，不用单点择时。',
      WX07='日级已完成UTC20，使用原JF21决策可见日及JF29日线。逐币取当天近似名义量小于过去21天的比例、当天绝对对数变动/近似名义量高于过去21天的比例，两者均值。缺历史的腿记中性，按旧仓与当前原加密目标较大值加权。风险取上次结账库存与现目标逐腿较大绝对名义，对核心权益用既有分档、所有方向不利、1.1倍严重冲击评估。50%到85%线性爬坡乘流动性和上限10/20/30%，R统一以0.5作对照。每日最多减或回5个原目标百分点，目标为零严格清仓。上限作用于获批加密目标，未留给第三仓二次用。五行、周期和势能仅作解释。',
      WX08='仅针对加密净买卖同日并存，按日授权、原始指令数量与锚价，不突破J01融资和分档限制。首挂暂缓买卖名义较小者的25/50/75%，按买单比例分配，首挂仅放行余下部分，向下取整并检查最小额。若有既定开盘改单，B仅将延后额度按开盘前已卖数量对应锚价占全部卖出请求的比例解锁，T全解锁。原未成的允许买额可续挂，已成交扣除，未确认延至下个共同日按实际库存重算。没有新的盘中信号或执行时点。不能将待卖金额用作新增本金，按既有完整买入预算先过安全限制。J在L后加B。V7与第三仓规则不变。',
      audit='同一正式J01双成本、982/318期及全期，虚拟无HYPE、第三仓5套替换、94期原生固定及复利。保留资金费、全程库存与相同预留现金剔除第三仓净收益对照。各仓分开匹配平均敞口。正常、额外一共同日延迟、减半成交、旧仓卡住、薄量、穿价5bp。13段及年度逐段切回，前三双成本交叉，首尾126/252，631起扩展及504期隔一决策每126期走步择较低双成本共同Calmar最高。6/8块PBO，全族含WX01/WX06路径，DSR及历史2611次敏感性。区块63/126各5000次种子31075。无保险例外。',risk='WX06相同压力。区分首挂前、逐笔、新增先成的上界。核心压力85/100%计数，额外1.25倍固定冲击压力作为极端敏感性。非强平概率。')
    p['execution']='J01三仓历史共同日线决策，日线按共同收盘当时可见的UTC20日线截断，分钟只模拟成交。加密次北京08时及原美股开盘余单，24小时到期，1%/0.5%参与率，原345价格不变。V7日级代理，第三仓开盘代理，原生短窗另列。延迟时信号和可见日均顺延一共同决策，安全预算始终依据实际库存。'
    p['scoring']='双成本相对J01，年化提高20点且日历回撤不升，或年化不降且回撤降低5点。两成本共同Calmar均提高，完整z2-robustness@1.0.0。单列安全性，要求强冲击预警天数及峰值均不升且至少一项改善，旧仓积压场景不能以加大缺口冒充改善。无前瞻，禁止晋级。'
    return p
@lru_cache(None)
def feat():
    with np.load(out/'features.npz')as a:return np.nan_to_num(a['x'],nan=.5).mean(2)
def edit(src):
    def change(a,b):
        nonlocal src
        assert src.count(a)==1,a
        src=src.replace(a,b)
    change('        v7=common[4:]*initial','''        wxcap(i,carry,common,initial)
        v7=common[4:]*initial''')
    change('            for j,r in enumerate(request):','''            # Sells and buys share a clock. Only confirmed sell lots strictly before o may change the second-stage cap.
            wx=wxstage(i,request,anchor,reduce,submit,o,len(a))
            orderlist=sorted(range(len(request)),key=lambda j:int(request[j]>0)) if wx else range(len(request))
            for j in orderlist:
                r=request[j]''')
    change('                for begin,end,dep in stages:\n                    if remain<lot[j]*.5:break','''                delayed_buy=wx and j<4 and buy
                for begin,end,dep in stages:
                    if delayed_buy:
                        wxroom=wxallow(i,j,begin==submit,r,filled,lot[j],minimum[j],px[j],anchor[j])
                        remain=wxroom
                        if remain<lot[j]*.5:continue
                    if remain<lot[j]*.5:break''')
    change('                        if begin==submit:first_fill+=amount','''                        if wx and j<4 and not buy and begin==submit and begin+2+int(h)<o:
                            wxsold(i,amount*anchor[j])
                        if begin==submit:first_fill+=amount''')
    return src
@lru_cache(None)
def instrument(size,fix):
    s=inspect.getsource(fixed.simulator)
    tag='    env=dict(vars(du.settled)'
    assert s.count(tag)==1
    env=dict(vars(fixed),edit=edit)
    exec(s.replace(tag,'    src=edit(src)\n'+tag),env)
    return env['simulator'](size,fix)
def execute(c,k,case='normal',sch=None,native=None,continuous=False,alt=None):
    start=0 if native is None else du.dates.index(native[1][0])
    params=[];active=k
    for i in range(len(du.dates)):
        active=(sch or {}).get(i,active);params.append(variants.get(active,('',0,0)))
    count=len(du.dates if native is None else native[1])-1
    A=np.zeros((count,len(fields)));level=0.;X=feat()
    if not np.any(du.control[c]['dyn25'][:,3]):X=X.copy();X[:,3]=.5
    def cap(i,carry,w,initial):
        nonlocal level
        u,a,b=params[start+i]
        if not a:level=0.;return
        mx=np.maximum(abs(carry)/initial,abs(w))
        pressure=G.stress((mx*np.sign(-G.SEVERE))[None,:],1.1*G.SEVERE,initial,du.settled.TABLE)[0]
        f=mx[:4];obs=X[start+max(0,i-int(case=='delay'))]
        liq=float(f@obs/f.sum())if f.sum()>1.e-12 else .5
        want=max(0.,min(1.,(pressure-.50)/.35))*a*.01*(.5 if u=='R'else liq)
        level+=max(-.05,min(.05,want-level))
        A[i,:5]=pressure,liq,want,level,sum(abs(w[:4]))*level*initial
        w[:4]*=1-level
    def stage(i,r,px,red,t,o,n):
        u,a,b=params[start+i]
        buy=r[:4].clip(min=0)@px[:4];sell=(-r[:4]).clip(min=0)@px[:4]
        A[i,5:7]=buy,sell
        if min(buy,sell)<=0 or not b:return False
        hold=min(buy,sell)*(b/100.)
        A[i,7]=hold
        if not t<o<min(n,t+1440):A[i,10]=hold
        return True
    def sold(i,value):A[i,8]+=value
    def allow(i,j,first,r,filled,lot,minimum,px,anchor):
        u,a,b=params[start+i]
        buy,sell,hold,done=A[i,5:9]
        assert 0<=done<=sell+1.e-5
        adjusted=hold/buy
        if not first:
            unlock=1. if u=='T' else min(1.,done/sell)
            A[i,9]=hold*unlock;A[i,10]=hold*(1-unlock)
            adjusted*=1.-unlock
            A[i,12]+=filled*anchor
        limit=np.floor(max(0.,(1.-adjusted)*r-filled)/lot+1.e-9)*lot
        limit=min(limit,max(0.,r-filled))
        if limit*px<minimum-1.e-8:limit=0.
        assert filled+limit<=r+1.e-8
        if not first:A[i,11]+=(filled+limit)*anchor
        return limit
    def sim(amt,fix):return fixed.locally(instrument(amt,fix),wxcap=cap,wxstage=stage,wxsold=sold,wxallow=allow)
    fn=fixed.locally(fixed.run_engine,simulator=sim)
    y=fn(c,j1,size,case,native=native,fixed=not continuous,alt=alt)
    assert np.all(A[:,7]<=A[:,5]+1.e-7)and np.all(A[:,9]<=A[:,7]+1.e-7)
    if native is not None:return y
    raw=du.control[c][fixed.spec[j1][0]]
    np.testing.assert_array_equal(y.intent,raw if case!='delay' else np.vstack([raw[:1],raw[:-1]]))
    y.stage=A
    return y
def peaks(y):
    a=y.source
    pre=np.array([r[10]for r in a['bounds']]);money=np.array([r[4]for r in a['bounds']])
    g=lambda s:G.stress(pre,G.SEVERE*s,money,du.settled.TABLE)
    return np.stack([g(1),g(1.1),g(1.25)],axis=1)
heavy=fixed.locally(flowdetail,G=SimpleNamespace(SEVERE=G.SEVERE*1.25,stress=G.stress))
def full(task):
    c,k,s=task;y=execute(c,k,s)
    d=observe(y,c);o,p,b=flowdetail(y);hi=heavy(y)[1][:,:2];first=peaks(y)
    d.update(sales=o,peaks=p,bought=b,stage=y.stage,chosen=y.source['chosen'],first=first,severe=hi)
    assert np.all(first[:,1]<=p[:,2]+1.e-9) and np.all(p[:,2]<=p[:,3]+1.e-9)
    assert np.all(first[:,2]<=hi[:,0]+1.e-9)
    np.testing.assert_allclose(o[:,:,:,1].sum(1),d['flow'][:,1:,0],atol=1.e-6)
    np.testing.assert_allclose(y.stage[:,5:7],np.column_stack([d['order'][:,0,0],d['order'][:,1:,0].sum(1)]),atol=1.e-6)
    if k=='J01':
        with np.load(old.path(k,c,s))as z:
            for name in ['nav','cal','book','sales','bought','peaks','chosen']:np.testing.assert_allclose(d[name],z[name],atol=1.e-8,rtol=1.e-11)
    dest=out/'parts'/f'{c}-{k}-{s}.npz';store(dest,**d)
    prior=failed/'parts'/dest.name
    if prior.exists():
        with np.load(prior)as z:
            for field in d:np.testing.assert_array_equal(d[field],z[field])
    return dict(cost=c,key=k,scenario=s,file=dest.name,sha256=digest(dest),error=y.source['error'])
def run():
    (out/'parts').mkdir(parents=True,exist_ok=True)
    p=protocol();freeze(out,p);print('frozen',digest(out/'protocol.json'),flush=True)
    x,rows=inputs();rowsave(out,'feature.csv',rows);store(out/'features.npz',x=x)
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
