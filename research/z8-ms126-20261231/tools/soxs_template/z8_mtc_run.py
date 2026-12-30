"""MS119 / MS120. Independent removal of the third sleeve in the two exact parent ledgers."""
from .z8_mtb_run import *
from . import z8_mtb_run as oldb,z8_mtb_audit as older,z8_mtb_proof as bproof,z8_ms109b_official as official
from .z8_msu_audit_r2 import sheet
Y=ROOT/'z8-ms119-120_20261230'
CATY=ROOT.parent/'backtest_catalog'/Y.name
PLAN=Y/'00-plan';P=Y/'01-pairs';E=Y/'02-execution';U=Y/'03-rebuttal';A2=Y/'04-review'
pairs={'119':'109b','120':'118'}
roots=list(pairs.values());central=list(pairs)
branches={key+tail:(b,mode) for key,b in pairs.items()for tail,mode in [('','dual'),('c','cash'),('t','time')]}
bench={k:bproof.allnames()[k] for k in roots}
names=bench|{key:'Z8.MS'+key+'@0.1.0'for key in branches}
vnames=names
def basekey(k):return k if k in roots else branches[k][0]
def cfg(k):return oldb.saved(basekey(k))
@lru_cache(50)
def view(c,k):
    if k in roots:return older.data(c,k)
    return eng.load(P/f'{c}-{k}.npz')
def panel(c,k,s):
    if k in roots:return older.detail(c,k,s)
    return eng.load((P if s=='normal' else E)/f'{s}-{c}-{k}.npz')
def trace(k,c,s):
    if k=='109b':return an.W1/f'intra-{c}-{s}.npz'
    if k=='118':return bproof.T/f'intra-{c}-{s}.npz'if s=='stuck'else oldb.dest(k)/f'minute-{c}-{s}.npz'
    return (P if s=='normal'else E)/f'minute-{c}-{k}-{s}.npz'
def seal(p,label,parents,notes,ids=None):
    p.mkdir(exist_ok=True,parents=True)
    src={q.name:digest(q) for mask in ('z8_mtc_*.py','z8_mtb_*.py','z8_mta_*.py','z8_msy_*.py','z8_msx_*.py','z8_msz_*.py')for q in Path(__file__).parent.glob(mask)}
    src.update(read_json(extra.W/'protocol.json')['data_visibility']['code'])
    for k,v in src.items():assert digest(Path(__file__).with_name(k))==v
    freeze(p,dict(strategy_id='Z8.'+label,strategy_version='1.0.0',baseline=bench['109b'],controls=bench,variants=ids or vnames,capital=S,costs=dict(main=.001,stress=.003),
        windows={q:[dates[l],dates[r],r-l] for q,(l,r) in spans.items()},parameters=notes,data_visibility=dict(code=src,parent={q.relative_to(ROOT).as_posix():verify(q) for q in parents},
        clock='z8-window@1.0.0，纽约共同日线和 UTC20 按原时点。前期预热，收盘前已完成数据、实持、在途和当时已知的净请求。盘中成交及其后收益只核算。'),
        execution='固定 75000 U，109期日级代理与1300期混合成交，保留原交接成本、加密345、半导体内部冻结逐腿分账、第三仓次开与原生94期独立模拟。统一净值复合。',scoring='生存约束在先，比较双成本共同收盘较低 Calmar、Sortino、年化与日历回撤。z2-robustness@1.0.0，全部已见历史。'))



def init():
    if (PLAN/'results.json').exists():valid(PLAN);return
    reg=official.identity()
    assert reg['strategy']==bench['109b'] and bproof.lead()=='118'
    file=oldb.CATY/'MTB.binding.json'
    assert digest(file)=='2fdac12e845319fb34e2c66eb1ccd39a8b500e2577ed567b87681427fe9c4f1b'
    for n,v in read_json(file)['seals'].items():assert valid(oldb.Y/n)==v
    seal(PLAN,'MS119-120-plan',[oldb.PLAN,oldb.dest('118'),bproof.T,older.A2,ap.T,an.W1,INPUTS],
         dict(parent=bench,spec={k:asdict(cfg(k))for k in roots},active=digest(official.ACTIVE),prior=digest(file),
         variants=branches,groups=blocks,design='独立比较MS109b与MS118各自原三仓及移除第三仓的两仓。两仓除去第三仓选择、持仓、损益、预留、资金义务和交易费，不分配固定份额，留在统一核心；15%增强仍按原票数、步长和各版本压力限制，第三仓未占用时允许申请。主窗首日两母版第三仓为零。前期用于预热。原账户登记和检阅不动。',
         controls='c 为同预留现金，按母版当日已核准预留保留现金，关闭第三仓订单，不收虚构手续费或利息。t 为解除预留但只在母版原来零预留的决策日可申请增强。两项为已知母版路径的归因，不具部署含义。原三仓到 c、到 t、到两仓依次拆分第三仓交易与占用义务、释放预留、增强资格三步。另按冻结两核原贡献直接置零第三仓净损益作会计核对。全盘按相同日线、成交、资金费和调拨重算。',
         thesis='取消增强仓可减少换仓义务，释放资金也可能放大双核同跌。测试净收益、尾损和回撤能否改善；分类删除无连续邻档，不能作为参数验证通过。按原双成本低Calmar首要排序，主窗与入篮前后逐档核对年化、日历最大回撤、Calmar、Sortino。已见历史，无独立前瞻。', 
         stress='两仓与各自母版同情景比较。完整1300期常规、加密半量、延迟、另查原生94期。第三仓半量、第三仓阻塞和去布油对无第三仓只作无效性核对，检查两核内部换仓新增先行和分钟旧义务。1.1/1.3/1.5倍冲击。完整主窗含109期代理与交接成本。',
         robust='原14段、相邻危机合并、逐年、126/252非重叠首尾、去最佳和前三正段按原决策切回并保留未平持仓。高平均总名义一方按其实际双核倍率调低至差不超0.001最多四次，未达标明示，另做对齐平均名义的静态归因。每126期按扩展及滚动504训练、隔一期，在每对中选较低Calmar较高者，保留跨段库存。累计同窗去重6/8分块PBO和DSR，失败与归因保留。不自动晋升。'),names)
    done(PLAN,pairs=pairs)
def rebuild(c,k,s='normal',scale=None,switch=None,intraday=False):
    b=basekey(k)
    mode='original'if k in roots else branches[k][1]
    if switch is None:switch=np.full(N,mode!='original',bool)
    assert len(switch)==N
    if mode in ('cash','time'):
        assert s=='normal'and all(switch)
        reserved=view(c,b)['rows'][:,7]
    else:reserved=np.zeros(N)
    offset=N-94 if s=='native'else CUT
    flags=tuple(map(bool,switch[offset:]))
    res=tuple(float(v) if mode=='cash'else 0. for v in reserved[offset:])
    elig=tuple(bool(v<=1.e-10)for v in reserved[offset:])
    counter0={}
    def activate(c0,choices,scene):
        prior,used=pa.adapt_cycle(c0,choices,scene)
        def wrap(fn):
            code=prior(fn)
            if mode=='original':return code
            def before(x,y):
                nonlocal code
                assert code.count(x)==1,(fn.__name__,x,code.count(x))
                code=code.replace(x,y+'\n'+x)
            if fn.__name__=='bind' and 'prevlegs=np.zeros(7)'not in code and 'desired=par' in code and 'gate.pace('in code:
                counter0['bind']=1
                before('        cap=min(B*ceiling[i],ceiling_room)',f'        if {flags!r}[i]:ceiling_room=0.')
                if mode=='cash':
                    before('        t0=i-int(late)',f'        reserve=passive={res!r}[i]')
            if fn.__name__=='budget_bind' and 'votes=(r>.5)'in code:
                counter0['budget']=1
                before("        j=state['plan']",f"        if {flags!r}[i]:free={res!r}[i]<=1.e-10 and state['prior']<=1.e-10")
                if mode=='time':
                    assert 'if free and not zero:'in code
                    code=code.replace('if free and not zero:',f'if free and not zero and {elig!r}[i]:')
            if fn is proxy.simulate:
                counter0['early']=1
                off=tuple(map(bool,switch[:CUT]))
                before('        cap=min(.5,spare,cap+(.025 if cap<=1e-10 else .05))',f'        if i>=first and {off!r}[i-first]:spare=0.')
                before('        aim=.15*np.array([p.vote[i],1-p.vote[i]]) if free else np.zeros(2)',
                    f'        if i>=first and {off!r}[i-first]:\n            reserve=max(sum(old3),{tuple(map(float,reserved[:CUT]))!r}[i-first])\n            free=warm and {tuple(bool(v<=1.e-10)for v in reserved[:CUT])!r}[i-first] and reserve0<=1.e-10' if mode=='cash'else
                    f'        if i>=first and {off!r}[i-first]:free=free and {tuple(bool(v<=1.e-10)for v in reserved[:CUT])!r}[i-first]')
            return code
        return wrap,used
    full,late=m.d.locally(oldb.entry,adapt_cycle=activate)({k:cfg(k)})
    collect=[];original=tape.flowdetail
    def tap(y):
        result=original(y);collect.append(intra.capture(y));return result
    with patch.object(tape,'flowdetail',tap if intraday else original):
        if s=='normal':v,x,extra0=full(c,k,scale=scale)
        else:v=None;x,extra0=late(c,k,s,scale=scale)
    if mode!='original':
        assert 'bind'in counter0 and 'budget'in counter0 and (s!='normal'or'early'in counter0),counter0
        if all(switch):
            assert np.max(abs(x['decision'][:,22]))<1.e-10
            if s=='normal':
                assert np.max(abs(v['rows'][:,6]))<1.e-10
                np.testing.assert_allclose(v['rows'][:,7],reserved if mode=='cash'else 0.,atol=1.e-10,rtol=0)
                assert np.max(abs(v['rows'][:,2]))<1.e-10
            if s=='native':assert max(abs(x['raw'][:,2]))<1.e-8
            else:
                for t in ['prior','third']:assert max(abs(x[t]))<1.e-10
                assert np.max(abs(x['book'][:,5]))<1.e-8
    mm=None
    if intraday:
        assert len(collect)==1
        mm=intra.finish(c,x,collect[0])
        np.testing.assert_allclose(guard.pressures(x['core'],x['decision'][:,22],1.3,.45,.15),mm['end_stress'],atol=1.e-8)
        assert max(mm['submit_error'])<1.e-5 and max(mm['close_error'])<1.e-5
    return v,x|extra0,mm
def primary(c):
    for k in central:
        b=pairs[k]
        v,x,_=rebuild(c,b)
        same(v,view(c,b),'verify '+b)
        orig=panel(c,b,'normal')
        for n,arr in orig.items():np.testing.assert_array_equal(arr,x[n],err_msg=n)
        print('parent verified',b,c,flush=True)
        for q in (k,k+'c',k+'t'):
            v,x,mm=rebuild(c,q,intraday=q==k)
            h.store(P/f'{c}-{q}.npz',**v)
            h.store(P/f'normal-{c}-{q}.npz',**x)
            if mm:h.store(trace(q,c,'normal'),**mm)
            print(c,q,a.stat(v,view(c,b),0,N)['calmar'],flush=True)
def replay():
    init()
    if (P/'results.json').exists():valid(P);return
    seal(P,'MS119-120-pairs',[PLAN,an.W1,oldb.dest('118')],dict(inputs=names,method='逐字段复现原版，关闭第三仓全部请求，核心权益、成本、库存重算，检查两仓无预留和零第三仓损益。现金组保留原预留，时机组按原可增强日。'),names)
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(primary,COST))
        done(P,paths=12)
    except Exception as exc:fail(P,exc);raise
if __name__=='__main__':replay()
