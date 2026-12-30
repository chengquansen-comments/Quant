"""MS115 to MS118. One precommitted four-round research loop."""
from .z8_mta_run import *
from . import z8_mta_run as pa,z8_mta_audit as ah,z8_mta_neighbor as an,z8_mta_proof as ap
from .z8_mtb_rule import RuleB,authorize,revise,due
Y=ROOT/'z8-ms115-118_20261230'
CATY=ROOT.parent/'backtest_catalog'/Y.name
PLAN=Y/'00-plan'
labels={'115':'收盘核对上期拟退出库存的未退数量','116':'仅按当前库存超过当期目标的部分预留退出风险','117':'合并上期未退数量与当期拟减量，同腿取严格者','118':'省去上期减量记忆，只用现有库存和原结转义务'}
newkeys=list(labels)
baselines=['109b','109','102','69J','85','R','JLR96']
bench={k:ap.allnames()[k]for k in baselines}
vnames=bench|{k:'Z8.MS'+k+'@0.1.0'for k in newkeys}
benchcfg={k:RuleB(**asdict(v))for k,v in ap.settings().items()if k in baselines}
models1={str(i):RuleB(guard_mode=mode) for i,mode in enumerate(('last','today','both','simple'),115)}
def dest(k):return Y/f'{int(k)-114:02d}-MS{k}'
def seal(p,label,parents,notes,ids=None):
    p.mkdir(exist_ok=True,parents=True)
    src={q.name:digest(q) for mask in ('z8_mtb_*.py','z8_mta_*.py','z8_msy_*.py','z8_msx_*.py','z8_msz_*.py')for q in Path(__file__).parent.glob(mask)}
    src.update(read_json(extra.W/'protocol.json')['data_visibility']['code'])
    for k,v in src.items():assert digest(Path(__file__).with_name(k))==v
    freeze(p,dict(strategy_id='Z8.'+label,strategy_version='1.0.0',baseline=bench['109b'],controls=bench,variants=ids or vnames,capital=S,costs=dict(main=.001,stress=.003),
        windows={q:[dates[l],dates[r],r-l] for q,(l,r) in spans.items()},parameters=notes,data_visibility=dict(code=src,parent={q.relative_to(ROOT).as_posix():verify(q) for q in parents},
        clock='z8-window@1.0.0，纽约共同日线和 UTC20 按原时点。前期预热，收盘前已完成数据、实持、在途和当时已知的净请求。盘中成交及其后收益只核算。'),
        execution='固定 75000 U，109期日级代理与1300期混合成交，保留原交接成本、加密345、半导体内部冻结逐腿分账、第三仓次开与原生94期独立模拟。统一净值复合。',scoring='生存约束在先，比较双成本共同收盘较低 Calmar、Sortino、年化与日历回撤。z2-robustness@1.0.0，全部已见历史。'))


def init():
    if (PLAN/'results.json').exists():valid(PLAN);return
    f=pa.CATY/'MTA.review.binding.json'
    assert digest(f)=='d6a011e06fcdca23a393e0060525afe6f5359603d975420c1838d457efe75596'
    for d,s in read_json(f)['seals'].items():assert valid(pa.Y/d)==s
    assert digest(pa.Y/'review.md')==read_json(f)['report']
    seal(PLAN,'MS115-118-plan',[pa.PLAN,an.W1,ah.A2,ap.T,pa.dest('109'),origin.dest('102'),INPUTS],dict(prior=digest(f),models={k:asdict(v)for k,v in (benchcfg|models1).items()},events=blocks,rounds=labels,
     thesis='未退出风险应限制新增，但不应用固定更严额度拖累所有恢复日。保留 MS109b 原资格与全部硬约束，不给未平卖单记现金。已知缺口包括2021-11、2024-02、2025-05，须同时检查其他日期。按已见历史审计，无新前瞻。',
     rule='四个版本相互独立。按七腿未退名义计算1.3压力，沿用两端许可率。有效上限=max(0.95,0.975-系数乘未退压力)，系数1，复核项邻档0.5及1.5。未退仅影响新增，同向基础优先、增强分步、老仓、第三仓、80与95硬保护、调拨及报价不动。115用前收盘持有量减去当时拟退数量，与本次同向实际库存数量比较，超额取前次拟减量为限。按当前已知标记计价。116按现有实持与目标同向重叠后的多余数量。117逐腿取115和116的较大值。118将上期数量替换为既有结转名义对当期目标的超额。原109期代理缺数量，115额外项为零，117只用当期。长窗 V7 按内部路径与外部缩放后模拟持仓，不视为实盘确认。跨日记忆只用于115、117；其余版本同步计算用于盲核对。仓龄目标、币种、资格、分步回补、长期预热均不变。',
     score='首筛为常规、加密半量、第三仓半量，1.3倍下四个日时点与分钟权益、含在途及旧义务、全买先行按日期取并集。先最少缺口，两档分别去重后求和；再看全窗、无与有HYPE段相对109b两档净年化、日历最大回撤、收盘Calmar、Sortino全守住的窗数，再按双成本较低Calmar、较低索提诺和精简优先。无自动换版。',
     audit='比较109b、109、102、69J、85，正式R与JLR96同窗。入选项另跑单次延迟、换仓阻塞、去布油、94期原生独立重开与1.1/1.3/1.5压力。匹配平均名义高侧缩小最多4步，容差0.001；另按仓归因。划分冻结14段、相邻合并与自然年；各成本撤最佳、前三及已知危机。126/252非重叠窗、扩展与滚动504训练隔一期按低Calmar每126期重选，6/8块PBO及DSR含累计族和失败。主验收对109b，另列对102。1.3无缺口及标准全部通过和独立前瞻方可建议晋升。'))
    coverage=[]
    for c in COST:
        for scene in ['normal','half','half3','stuck']:
            r=panel(c,'109b',scene)['approval']
            today=due(r[:,31:38],r[:,17:24])
            for kind,flag in [('rotation',today.sum(1)>1.e-9),('V7-exit',today[:,4:].sum(1)>1.e-9),('high',r[:,2]>.9),('joint',(r[:,2]>.9)&(today.sum(1)>1.e-9)),('guard',r[:,4]>.5)]:
                ix=np.flatnonzero(flag)
                coverage.append(dict(cost=c,case=scene,kind=kind,above=len(ix),below=len(r)-len(ix),post=sum(flag[LAUNCH-CUT:]),clusters=int(len(ix)>0)+sum(np.diff(ix)>21)))
    tab(PLAN/'support.csv',coverage)
    # Inventory unit tests include a flat price without exits, a partial fill at a
    # different mark, full progress, reversal and re-entry. No future returns.
    tests=[]
    for sign in [1.,-1.]:
        for size,price,left in [(10.,2.,6.),(8.,3.,4.),(4.,1.,0.),(0.,2.,0.),(-1.,3.,0.),(12.,1.,6.)]:
            q0=np.array([10.*sign]);i0=np.array([4.*sign])
            _,state=revise(q0,i0,q0,[0,0])
            q1=np.array([size*sign]);a0,_=revise(q1*price,i0,q1,state)
            assert abs(a0[0]-left*price)<1.e-10
            tests.append(dict(sign=sign,units=size,mark=price,expected=left*price,actual=a0[0]))
    tab(PLAN/'units.csv',tests)
    done(PLAN,baseline=bench['109b'])

def saved(k):return RuleB(**read_json(dest(k)/'protocol.json')['parameters']['config'])if k in newkeys else benchcfg[k]
@lru_cache(50)
def view(c,k):
    if k in baselines:return ah.data(c,k)
    return eng.load(dest(k)/f'{c}.npz')
def panel(c,k,s):
    if k=='109b':return eng.load(an.W1/f'{s}-{c}.npz')
    if k in baselines:return ah.detail(c,k,s)
    return eng.load(dest(k)/f'{s}-{c}.npz')
def rank(k):
    row=read_json(dest(k)/'results.json')['results']
    return (-row['breaches'],row['windows'],row['calmar'],row['sortino'],int(int(k)%4==2))
def choose(keys):return max(keys,key=rank)
def leaders():return [choose(newkeys)]
def measure(c,k,x):
    y=view(c,'109b');metrics=[]
    np.testing.assert_allclose(np.cumprod(1+x['rows'][:,:3].sum(1)),x['nav'][1:],rtol=1.e-10)
    np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-10)
    for ph,(l,r)in spans.items():
        row=a.stat(x,y,l,r);old0=a.stat(y,y,l,r)
        ok=all(row[f]+1.e-10>=old0[f]for f in ['calmar','sortino','cagr'])and row['dd']<=old0['dd']+1.e-10
        metrics.append(dict(key=k,id=vnames[k],cost=c,phase=ph,start=dates[l],end=dates[r],n=r-l,passed=int(ok),**row,
         **{b:row['multiple']/z.metric(view(c,b),l,r)['multiple']-1 for b in baselines}))
    return metrics

def entry(table):
    rules=NS(**(vars(cap)|dict(permit=authorize,demand=funcs.claim)))
    inner=m.d.locally(engine0.engine,cap=rules,inputs=pack)
    layer={}
    for name,needle,repl in [('late','self.memory,guard.stress)','self.memory,guard.stress,self.net.copy(),self.q_at_close)'),
        ('early','bonus,memory,guard.stress)',"bonus,memory,guard.stress,np.asarray(state['next_v7']))")]:
        src=inspect.getsource(getattr(adapter0,name))
        assert src.count(needle)==1
        src=src.replace(needle,repl)
        if name=='late':
            anchor='        def apply(self,i,raw,share,r,common,fv):'
            assert src.count(anchor)==1
            src=src.replace(anchor,"""        def start(self,i,total,snap,common):
            self.q_at_close=snap[0].copy()
            return super().start(i,total,snap,common)
"""+anchor)
            line='            self.beta=beta;self.original=target[4:].copy()'
            assert src.count(line)==1
            src=src.replace(line,"""            if rules[i].retire and not self.native:
                # Suppress only the shadow of the unissued age haircut for NEXT close.
                assert min(abs(self.net)-abs(new[4:]))>=-1.e-9
                self.net=new[4:].copy()
                self.upper[-1][4:7]=self.net
"""+line)
        else:
            line='        previous=beta.copy()'
            assert src.count(line)==1
            src=src.replace(line,"        if rules[t].retire:state['next_v7']=new[4:].tolist()\n"+line)
        ns=dict(vars(adapter0));exec(compile(src,'<MS103 '+name+'>','exec'),ns);layer[name]=ns[name]
    run=tuple(m.d.locally(getattr(engine0,k),engine=inner,models=table,cap=rules,adapter=NS(**layer),hooks=adapt_cycle)for k in ('late','early'))
    fn=m.d.locally(ext.late,endpoints=lambda:run)
    return m.d.locally(ext.full,late=fn,endpoints=lambda:run),fn

def simulation(c,k,s,fn,full=None):
    journal=[];prior=tape.flowdetail
    def hook(y):
        v=prior(y);journal.append(intra.capture(y));return v
    with patch.object(tape,'flowdetail',hook):
        if full is None:x,t=fn(c,k,s)
        else:
            x0,x,t=full(c,k);h.store(dest(k)/f'{c}.npz',**x0)
    assert len(journal)==1
    mm=intra.finish(c,x,journal[0])
    np.testing.assert_allclose(guard.pressures(x['core'],x['decision'][:,22],1.3,.45,.15),mm['end_stress'],atol=1.e-8)
    assert max(mm['submit_error'])<1.e-5 and max(mm['close_error'])<1.e-5
    return x,t,mm
def play(c,k,cfg):
    full,fn=entry({k:cfg});p=dest(k)
    if k=='115':
        test,_=entry(benchcfg)
        x0,y0,t0=test(c,'109b')
        same(x0,view(c,'109b'),'MS109b')
        f=panel(c,'109b','normal')
        for col,val in y0.items():np.testing.assert_array_equal(val,f[col],err_msg=col)
        print(c,'parent reproduced',flush=True)
    for s in ['normal','half','half3']:
        x,t,mm=simulation(c,k,s,fn,full if s=='normal'else None)
        h.store(p/f'{s}-{c}.npz',**x,**t)
        h.store(p/f'minute-{c}-{s}.npz',**mm)
        log=x['conservative'][:,4:]
        np.testing.assert_allclose(x['decision'][1:,19:22],log[:-1],atol=1.e-10)
        if cfg.retire:np.testing.assert_allclose(log,x['goal'][:,4:],atol=1.e-10)
def summarize(p,k):
    rows=[];risks=[];breaches=0
    for c in COST:
        rows+=measure(c,k,view(c,k));mask=np.zeros(N-CUT,bool)
        for s in ('normal','half','half3'):
            x=panel(c,k,s);mm=eng.load(p/f'minute-{c}-{s}.npz')
            for tag,v in (sheet(x,1.3)|{name:mm['peak_'+name]for name in ('equity','pending','buy_first')if name!='equity'}|{'minute':mm['peak_equity']}).items():
                if tag=='upper':continue
                mask|=v>=1
                risks.append(dict(key=k,cost=c,case=s,stage=tag,peak=max(v),hits=sum(v>=1),day=dates[CUT+int(np.argmax(v))]))
        breaches+=int(sum(mask))
    tab(p/'metrics.csv',rows);tab(p/'risk.csv',risks)
    summary=dict(breaches=breaches,windows=sum(all(v['passed']for v in rows if v['phase']==f)for f in ('full','pre','post')),
        **{f:min(float(v[f])for v in rows if v['phase']=='full')for f in ['cagr','calmar','sortino']})
    print('review',k,summary,flush=True);done(p,**summary)
def run():
    init()
    with ProcessPoolExecutor(2)as ex:
        for i,k in enumerate(newkeys):
            p=dest(k)
            if (p/'results.json').exists():valid(p);continue
            cfg=models1[k]
            print('testing',k,flush=True)
            parents=[PLAN,an.W1 if not i else dest(newkeys[i-1])]
            seal(p,'MS'+k,parents,dict(config=asdict(cfg),hypothesis=labels[k],parent='109b',mode='精简'if i==3 else '优化',decision='按冻结主协议完整回放并复核，三个单项及联合对照按同一母版起算。'))
            try:
                list(ex.map(play,COST,[k]*2,[cfg]*2))
                summarize(p,k)
            except Exception as exc:fail(p,exc);raise
    print('selected',leaders(),flush=True)
if __name__=='__main__':run()
