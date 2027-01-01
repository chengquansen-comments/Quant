"""90 additional mechanism experiments in two financing modes. Frozen before reading new outcomes."""
from .z8_jms108_test_r1 import *
from . import z8_jms111x_rules as rules,z8_jms108_design as old,z8_jms108_heritage_r1 as lineage
from .z8_jms108_cross import legacy,MX
new=R/'z8-jms111-100loops_20270101'
plan,screen,book,short,challenge,audit=[new/n for n in ('00-plan','01-applications','02-full','03-rank','04-validation','05-audit')]
def name(i):return f'{i:02}'
newopts={k+name(i):(k,i)for i in range(11,101)for k in 'FI'}
family={**{k:v[:2]for k,v in config.items()},**newopts}
names={**ids,**{k:'Z8.JMS111-'+k+'@1.1.0'for k in newopts},**{'state'+str(i):f'Z8.JMS109-S{i}@1.1.0'for i in range(11,101)}}
for k in newopts:
    for t0 in 'LH':names[k+t0]='Z8.JMS111-'+k+t0+'@1.1.0'
def seal(folder,role,links,note,script):
    setup=read(D/'protocol.json')
    setup.update(strategy_id='Z8.JMS111-'+role,strategy_version='1.1.0',variants=names)
    files=[Path(__file__),Path(script),Path(rules.__file__),source/'z8_jms108_run.py',source/'z8_jms108_model.py',source/'z8_jms108_test_r1.py']
    setup['data_visibility']=dict(source={f.name:digest(f)for f in files},links={str(p.relative_to(R)):verify(p)for p in links},engine=digest(M/'protocol.json'))
    setup['parameters']=dict(family=family,axes=rules.axes,filters=rules.filters,steps='每期+1/8、-1/4，宽度1/3，邻档1/4及5/12。BTC和成分币共享硬风险，承接原生BTC只补差。',groups=breaks,detail=note)
    folder.mkdir(exist_ok=True,parents=True);z.freeze(folder,setup)
def dataset():
    tape,_,groups,opens=rows()
    return rules.profile(tape,groups,opens,dates[-1])
def make():
    if (screen/'results.json').exists():return check(screen)
    for y in [D,I,P,V]:check(y)
    prof=dataset();feat=features()
    rows0=[];support=[]
    for c in costs:
        w,cap,ds=data(c);x,raw=rules.curve(ds,feat,prof,w)
        for i in range(11,101):
            for ph,l,h in [('train',0,train-cut),('late',train-cut,1300),('trio',982,1300)]:
                n=raw[l:h,i-11]
                support.append(dict(cost=c,phase=ph,loop=i,on=int(sum(n)),off=int(sum(~n)),runs=int(sum(np.diff(np.r_[0,n].astype(int))>0)),otherRuns=int(sum(np.diff(np.r_[0,~n].astype(int))>0))))
    if not (plan/'results.json').exists():
        seal(plan,'extend100',[D,I,P,V,M,JA,lineage.L],dict(reason='用户追加到累计100轮。保留首十轮全部。已见前十轮后段，后续锁定为历史外推。9类不同经济假设×10类市场条件，固定顺序与规则，不联合寻找最优周期。',
         rules='按完整代码定义。趋势强弱统一用周期对数涨幅除日收益平方和的根。回调、上行波动、20日突破、5日修复、相对成分中位、下行保护、低点与多周期。过滤为无、牛、熊、防守、成分下行多数、相对多数领先、5日成员走弱、下行波动收缩、站回20日且非普涨、成员分化扩大。成员同权独立预热。无合格成员相对条件关闭。',
         comparison='复用JMS108五期事后空间。各轮F和I均独立完整执行。按原首922期双成本训练波动标准差，只降高侧0.8到1.075，最多4步，容差0.5%。固定后487期。逐步保留两模式等风险开发低Calmar领先者，相同时依次取主压中较差增量、原低Calmar、较低换手。主表按Calmar，另列匹配、风险和逐项否决。复用相同逐位输入的不重复路径，不计新证据。',
         verify='全部保留实际成交、库存、资金费、在途审批、完整账本；大族筛查保留原分钟成交，仅对两模式锁定代表和正式版追加分钟级压力峰值，原倍率和配平倍率六情景；其余未测峰值不视为通过。14组、126及252首尾、逐年、HYPE前后、两模式邻域、受益段撤回、去Q2及整体额外延迟、旧仓与部分成交；两模式与全族扩展及滚动504观察、21期间隔、126更新。历史族与本地族分别六八块PBO、DSR，根标准保持。重选含原型；无晋升。',support=support),__file__)
        csvout(plan,'coverage',support);done(plan,loops=100,appended=90)
    seal(screen,'signals',[plan,I,U,K,Q],dict(summary='预热和交易资格同原型，先用同窗标记收益减增量费用检查申请空间，标签严禁用于输入。'),__file__)
    tape,_,panel,opens=rows()
    for per in permutations(range(3)):
        other=rules.profile(tape,[panel[i]for i in per],[opens[i]for i in per],dates[-1])
        assert prof==other
    assert rules.profile(tape,panel+[panel[0]],opens+['9999-01-01'],dates[-1])==prof
    for end in ['2024-12-31','2025-09-04','2026-05-15']:
        assert rules.profile(tape,panel,opens,end)=={k:v for k,v in prof.items()if k<=end}
    for n in (0,1,2):
        smaller=rules.profile(tape,panel[:n],opens[:n],dates[-1])
        if n==2:assert all(prof[d]==smaller[d]for d in prof if d<'2025-09-05')
        assert all(np.isfinite(q[0]).all()for q in smaller.values())
    seen={};sigs={}
    for c in costs:
        w,cap,ds=data(c);x,raw=rules.curve(ds,feat,prof,w)
        gain=load(Q/f'main-{c}.npz')['gain'][-1300:]
        group={}
        for k,(kind,i)in newopts.items():
            g=x[:,i-11]
            v=m.allocate(w,g,cap,kind)
            group[k]=v;assert not v[:982,3].any()
            ix=[0,3,2,1]
            np.testing.assert_allclose(v[:,ix],m.allocate(w[:,ix],g,cap,kind),atol=1e-12,rtol=0)
            delta=(v-w)[:-1];mask=delta[:,0]>1e-10
            extra=abs(np.diff(delta,axis=0,prepend=np.zeros((1,4)))).sum(1)
            extra[-1]+=abs(delta[-1]).sum()
            pnl=(delta*gain).sum(1)-extra*(.001 if c=='main'else .003)
            rows0.append(dict(cost=c,key=k,loop=i,mode=kind,method=rules.description(i),n=sum(mask),runs=sum(np.diff(np.r_[0,mask].astype(int))>0),early=sum(mask[:982]),post=sum(mask[982:]),btc=delta[:,0].mean(),maxChange=max(abs(delta.sum(1))),estimatedSimple=sum(pnl),trade=extra.sum()))
        z.store(screen/f'{c}.npz',gates=x,**group)
        for k,v in {**{k:pack(c)[k]for k in [B,*config]},**group}.items():sigs[c,k]=hashlib.sha256(v.tobytes()).hexdigest()
    aliases={}
    for k in [B,*family]:aliases[k]=seen.setdefault(tuple(sigs[c,k]for c in costs),k)
    save(screen,'aliases.json',aliases);csvout(screen,'support',rows0)
    done(screen,permutations=6,unique=len(seen),aliases=aliases)
if __name__=='__main__':
    try:make()
    except Exception:fail(screen if (screen/'protocol.json').exists()else plan);raise
