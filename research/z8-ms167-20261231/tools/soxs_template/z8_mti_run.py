"""Historical research only. MS140–143 joint risk and staged recovery."""
from .z8_mth_review import *
from . import z8_mth_run as hist,z8_mth_review as audit139,z8_mti_model as bm
from .z8_mti_model import Budget
home=R/'z8-ms140-143_20261231';cat=home.parent.parent/'backtest_catalog'/home.name
plan=home/'00-plan';rawdir=home/'01-dynamic';fitdir=home/'02-matched';testdir=home/'03-risk';alt=home/'04-controls';roll=home/'05-walk'
standard='z8-risk-review@1.1.0'
refs=['129E','134C','124E','E','39S','JLR96']
@lru_cache(None)
def base_model(k):return Budget(**asdict(F.cfg(k)))
models={str(i)+tag:replace(base_model(p),mode=mode,net_only=tag=='B')for i,mode in [(140,'band'),(141,'curve'),(142,'stock')]for tag,p in [('A','129E'),('B','134C')]}
choices=list(models)
def names():return {k:diag(k)for k in choices+['143L','143H','143-expand','143-roll','143-withdraw','143-fixed']}|{k:diag(k+'-risk')for k in choices}
def freeze(p,tag,ps,detail):
    p.mkdir(exist_ok=True,parents=True)
    src={f.name:digest(f) for pat in ['z8_mti_*.py','z8_mth_*.py']for f in Path(__file__).parent.glob(pat)}
    src.update(read(audit139.out/'protocol.json')['data_visibility']['code'])
    z.freeze(p,dict(strategy_id='Z8.MS'+tag,strategy_version='0.1.0',baseline=ALLIDS['E'],controls=ALLIDS,variants=names(),capital=S,costs=dict(main=.001,stress=.003),windows={k:[dates[l],dates[r],r-l]for k,(l,r)in segments.items()},
      parameters=dict(protocol=standard,design={k:asdict(v)for k,v in models.items()},notes=detail),
      data_visibility=dict(inputs={str(v.relative_to(R)):z.verify(v)for v in ps},code=src,clock='沿用共同收盘和 UTC20 时钟，日线触发，分钟只做模拟成交和压力。前109期代理与MS109b相同，后1300期使用独立账本，固定两币上游为MS129E，不双重缩放。'),
      execution='固定75000 U，主压10／30基点及原费用、资金费、原第三仓与半导体 SV44-live/plainStep 内层。上游原本金权利和未完成义务保留。按动态后的名义调整核心申请和半导体收益、调拨费。净值逐期复合。历史模拟，无实盘权限。',
      scoring='同风险后双成本共同收盘Calmar取较低值，日历回撤，极端保护优先。等名义仅归因，独立前瞻不列入晋升，已见历史不改标，其他要求保留，禁止自动上线。'))
def finish(p,**kw):
    z.finish(p,dict(orders=False,production=False,forward=0,**kw))
    out=cat/p.name/'backtest_record.json';out.parent.mkdir(parents=True,exist_ok=True)
    z.write_frozen(out,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=z.verify(p))))
    print('sealed',p.name,flush=True)
def check(p):
    if not(p/'results.json').exists():return False
    meta=read(p/'protocol.json')['data_visibility']
    for f,h in meta['code'].items():assert digest(Path(__file__).with_name(f))==h,f
    for f,h in meta['inputs'].items():assert z.verify(R/f)==h,f
    assert read(cat/p.name/'backtest_record.json')['artifacts_sha256']==dict(protocol=digest(p/'protocol.json'),results=z.verify(p))
    return True
def failed(p,e):
    import traceback
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(protocol_sha256=digest(p/'protocol.json'),error=traceback.format_exc()[-2600:]))





def prepare():
    if check(plan):return
    official.identity()
    f=hist.cat/'MS139.binding.json';h=digest(f)
    assert h=='97ead7b0bebad6ead3eb86c72237d0d0b7daa204a6c557a919f2c6ef989b426c'
    paths0=[]
    for k,v in read(f)['seals'].items():
        src=hist.home/k;assert hist.check(src)and z.verify(src)==v
        paths0.append(src)
    assert all(standard in Path(path).read_text(encoding='utf8')for path in ['AGENTS.md','docs/进化计算引擎.md'])
    freeze(plan,'140-143-plan',paths0,dict(standard="自北京时间 2026-12-31 起，Z8 三仓晋升按 `z8-risk-review@1.1.0` 复核。以事前冻结的等风险对照和双成本共同收盘 Calmar 为主，主、压成本分别比较，排名取两档较低值。等名义敞口只作归因，保留测算与残差，不作为晋升否决项。独立前瞻从晋升条件中移除，不计分、不否决，也不将未观测结果记作通过。保留按时间滚动验证、历史样本标识、极端资金缺口和其余稳健性要求。既往报告不改写。",history=h,
      purpose='成交后能够扩张的风险来自账户总承载余量。旧仓未退出时降低双核心共用的基础放大，释放后缓慢恢复。压力与状态共同决策，不能借用未成卖单，第三仓不得提前使用被扣的风险。希望降低对少数行情贡献的依赖，若只有跌幅降低而双成本Calmar或集中度未改善则不足。',
      formula='每期在第三仓核准、原年龄与方向减速后，按同一标的两种方向、旧持与结转覆盖、在途新增和第三仓当前义务，用1.3倍分档压力估算存量 h 和加入本次有效需求后压力 p。140 使用 clip((p−0.8)/0.15)，141 使用 min(1,p/0.95) 的平方，142 使用 min(1,h/0.95) 与 min(1,p/0.95) 的乘积。以此从1.075扣减至多0.075。单期下降最多0.025，上调首步最多0.0125，连续上调0.025。不释放第三仓占用，不增加上限。校准后将整条基础曲线按训练倍率相对1.075同比缩放。',
      recovery='A 为纯动态加129E存量优先。B 另加134C的受限恢复，上一期加密减仓量与已成交净减部分取小，且组合当期存量压力必须低于上期。上限为真实减少的压力、已确认减仓压力、0.625个百分点三者取小，最多被拒部分25%。限当期。两币参考路径单独用129E，不重复消耗确认。实仓只能决定用量，不能赋予持有资格。',
      support='129E主压审批压力达到80%有221／220期，达到95%有39／33期。134C常规各11次放行，仅3／3次存量压力较前期下降。阈值沿用现有硬约束，不搜拐点。恢复只作稀疏检验。',
      selection='按原倍率及训练波动配平分别回放。只按截至2024-12-31前922收益期计算低Calmar。选择时先看常规原与配平1.3倍日级加分钟超限日总数，再要求双档训练误差均小于等于0.5%，再比较训练段原14组截断累计的前三正贡献是否两档均不超过60%，然后按配平低Calmar和低索提诺排序，同分优先A。锁定后不改选。2025起后487期和HYPE前后只验证，均为已见样本。',
      risk='对正式MS109b按训练净收益日波动率将高风险侧基准倍率从1.075向下最多4步，不低于0.8，割线斜率0.15至2。固定倍率重跑后段。对照MS124E、129E及134C使用MS139同口径。锁定方案叠加迟一期、加密半量、第三仓半量、阻塞、去油及常规两档原倍率和配平后1.1、1.3、1.5倍压力。1.3无资金缺口，1.5倍固定本金超限日不多于原129E。若未达到匹配容差记不足。',
      robust='锁定项按基础扣减强度0.75及1.25倍两个邻档，动态参数独立编号。按原14组及63期块与124E和正式版测集中度，并恢复相对固定父版最佳与前三段全部原委托。扩展和滚动训练504期、隔21期、每126期锁定相邻组合状态，双成本低Calmar选。历史既有627项加本轮去重6/8块PBO、DSR、126及252首尾、年度与延迟，原重大改善线20点或回撤5点，规则沿用。没有独立前瞻不扣分。禁止按验证期重新选优。'))
    support=[]
    for c in costs:
        v=full(c,'129E')['approval'][:,2]
        for limit in [.70,.75,.80,.85,.90,.95,.975]:
            ix=np.flatnonzero(v>=limit)
            support.append(dict(cost=c,line=limit,above=len(ix),below=len(v)-len(ix),groups=int(len(ix)>0)+sum(np.diff(ix)>21),pre=sum(ix<982),post=sum(ix>=982)))
    save(plan,'support',support);finish(plan)
class Allocation(FR.Allocation):
    def snapshot(self,i,total,snap):
        if i==0:
            self.ref=not hasattr(self,'series')
            if not self.ref:
                self.reference=np.asarray(self.series)
                assert len(self.reference)==982
            self.series=[];self.current=1.;self.rise=False;self.mass=0.
        super().snapshot(i,total,snap)
    def rule(self,i):
        p=self.seq[i]
        # The two-coin reference book is the same MS129E for every new candidate.
        return base_model('129E')if self.ref and p.mode!='fixed'else p
    def factor(self,gate,i,common,share,raw):
        assert not gate.native
        r=self.rule(i)
        c=gate.carry5.copy()
        if i:c[4:]=gate.net
        request=common*share
        g,self.rise,base,p,wish=bm.schedule(r,gate.pos,gate.pending,c,request,gate.owed,a.guard.stress,self.current,self.rise)
        self.current=g;self.partial=(base,p,wish,g)
        return g
    def permission(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
        i,prev,request=memory
        assert i==len(self.lines)
        s=self.snap[i]
        assert np.max(abs(s[0]*s[1]-held))<1.e-9
        rule=self.rule(i)
        cand,mass,projected,free=bm.confirmation(rule,i,self.mass,self.water.prev,s,self.proof[i],held,pending,carry,goal,owed,stress)
        assert abs(mass-self.partial[0])<1.e-8
        self.mass=mass
        out=self.water.apply(cand,s,self.proof[i],self.masked,cfg,held,pending,carry,goal,owed,boost,prev,request,stress,net)
        q=self.water.notes[-1]
        if rule.net_only:
            assert q[9]<=free+1.e-8
            if free==0:assert max(q[20:27])<1.e-10
        self.series.append([*self.partial,projected,free,q[9],q[24:27].sum(),owed,abs(pending).sum()])
        self.lines.append(np.r_[prev,request,math0.book_mask(prev,request,goal),held*goal>0.,out[2][3]])
        return out
def simulate(c,k,model,scene='normal',scale=None,route=None,minute=False,omit=False,parking=None):
    seq=[model]*1300 if route is None else route
    assert len(seq)==1300
    pol=Combined(seq,omit,parking);log=Allocation(seq);log.proof=receipts(c)[0]
    old=z.engine9.hooked;orig=inspect.getsource
    def inspect_policy(fn):
        s=orig(fn)
        if fn is a.adapter0.late:
            anchor='        def apply(self,i,raw,share,r,common,fv):'
            assert s.count(anchor)==1
            s=s.replace(anchor,"""        def start(self,i,total,snap,common):
            watch(i,total,snap)
            return super().start(i,total,snap,common)
"""+anchor)
            needle='            f=super().apply(i,raw,share,r,common,fv)'
            assert s.count(needle)==1
            s=s.replace(needle,"""            intent=raw.copy()
            if not self.native and i<982:intent[:4]=common[:4]*share
            self.memory=(i,getattr(self,'priorIntent',np.zeros(7)),intent)
            self.priorIntent=intent.copy()
            kappa=dynamic(self,i,common,share,raw)
            if kappa!=1.:
                common*=kappa
                raw=raw*kappa
"""+needle)
            token='            self.beta=beta;self.original=target[4:].copy()'
            assert s.count(token)==1
            s=s.replace(token,token+"\\n            r['vratio']*=kappa".replace('\\n','\n'))
            needle='            target=common*share'
            assert s.count(needle)==1
            s=s.replace(needle,needle+"\n            r['ce_class']=ce_callback")
        if fn.__name__=='replay' and "category='sell' if not buy" in s:
            mark='                remain=abs(r)'
            assert s.count(mark)==1
            s=s.replace(mark,"                category=allocation.last['ce_class'](i,j,buy,category,qty[j],kind)\n"+mark)
        return s
    def hook(fn,source,layer):
        s=old(fn,source,layer)
        if '        raw=bz.order(i,raw,old,recipe,cap)' in s:
            tok='        cap=min(B*ceiling[i],ceiling_room)'
            assert s.count(tok)==1
            s=s.replace(tok,'        B=bz.policy.room_limit(i,ceiling_room,B*ceiling[i])\n        cap=min(B,ceiling_room)')
            tok='        reserve+=passive'
            assert s.count(tok)==1
            s=s.replace(tok,"        passive=bz.policy.adjust(i,prior,deploy,eq,cap,reserve,passive)\n"+tok)
        return s
    def shape(c0,choices,sc):
        raw,hits=a.adapt_cycle(c0,choices,sc)
        modes=tuple(r.enhancement for r in seq)
        def updated(fn):
            s=raw(fn)
            if fn.__name__=='budget_bind' and 'votes=(r>.5)'in s:
                tok="                inc=p['cap']*np.array([frac,1.-frac])"
                assert s.count(tok)==1
                s=s.replace(tok,"                from tools.soxs_template.z8_mte_model import budget as mix_budget\n"+f"                inc=p['cap']*mix_budget({modes!r}[i],r,gross)")
                log.hits+=1
            return s
        return updated,hits
    events=[];original=a.tape.flowdetail
    def observe(y):
        v=original(y)
        if minute:events.append(a.intra.capture(y))
        return v
    active=a.m.d.locally(a.entry,permit=log.permission,adapt_cycle=shape)
    with patch.object(a.adapter0,'dynamic',log.factor,create=True),patch.object(a.adapter0,'watch',log.snapshot,create=True),patch.object(a.adapter0,'ce_callback',log.category,create=True),patch.object(inspect,'getsource',inspect_policy),patch.object(a,'entry',active),patch.object(z.engine9,'hooked',hook),patch.object(a.tape,'flowdetail',observe):
        v=z.engine9.run(c,k,'BNO','fund',pol,scene,scale)
    full,x,t,layer=v
    assert len(log.lines)==len(pol.log)==len(pol.track)==1300 and log.hits
    lines=np.stack(log.lines)
    assert np.max(abs(lines[:-1,7:14]-lines[1:,:7]))<1.e-10
    assert np.min(x['goal']*lines[:,7:14])>=-1.e-10 and np.max(abs(x['goal'])-abs(lines[:,7:14]))<1.e-8
    if model.cycle!='stock' and route is None:assert log.quotes
    z.capital(x,scene)
    np.testing.assert_allclose(full['nav'][1:]/full['nav'][:-1]-1,full['rows'][:,:3].sum(1),atol=1.e-10)
    np.testing.assert_allclose(full['cal'][days],full['nav'],rtol=1.e-10)
    np.testing.assert_allclose(full['rows'][109:,2]*S,x['book'][:,3]+x['book'][:,16],atol=1.e-8)
    cap=np.array([[r['room'],r['actualCap'],r['order'],r['deployed'],r['reserve'],r['back']]for r in pol.track])
    np.testing.assert_allclose(cap[:,4],x['book'][:,4]/S,atol=1.e-10)
    np.testing.assert_allclose(cap[:,3],x['third'],atol=1.e-9)
    assert np.max(cap[:,1]-cap[:,0])<1.e-9
    flags=np.array([[z.assets.index(r['asset'])if r['asset']in z.assets else -1,z.assets.index(r['lead'])if r['lead']in z.assets else -1,r['retained'],r['refund'],r['held'],r['debt']]for r in pol.log])
    pack={**x,**t,**full,'rights':lines,'room':cap,'ticket':flags,'release':np.stack(log.water.notes),'snapshots':np.stack(log.snap),'proof7':log.proof,'budget':np.asarray(log.series),'projection':log.reference}
    extra=None
    if minute:
        assert len(events)==1
        extra=a.intra.finish(c,x,events[0])
        np.testing.assert_allclose(a.guard.pressures(x['core'],x['decision'][:,22],1.3,.45,.15),extra['end_stress'],atol=1.e-8)
        assert max(extra['submit_error'])<1.e-5 and max(extra['close_error'])<1.e-5
    return pack,log.quotes,extra

def compare_path(x,b):
    for field in ['nav','cal','turn','rows','goal','core','book','decision','limits','prior','third','approval']:
        np.testing.assert_array_equal(x[field],b[field],err_msg=field)
def persist(p,c,k,sc,x,journal,minute):
    z.store(file(p,c,k,sc),**x)
    if journal:save(p,f'{c}-{k}-{sc}-quotes',journal)
    if minute:z.store(p/f'{c}-{k}-{sc}-minutes.npz',**minute)
def raw_work(c):
    for k in ['129E','134C',*choices]:
        q=base_model(k) if k in CAND else models[k]
        x,t,mm=simulate(c,k,q,minute=True)
        if k in CAND:
            compare_path(x,full(c,k))
            ref=load(F.mfile(c,k,'normal'))
            for v in mm:np.testing.assert_array_equal(mm[v],ref[v])
        else:
            assert np.array_equal(x['projection'][:,3],np.ones(982))
            assert np.min(x['budget'][:,3])>=1./1.075-1.e-10
            assert max(x['budget'][:,3])<=1.
            assert np.max(np.abs(np.diff(x['budget'][:,3])))<=.025/1.075+1.e-10
        persist(rawdir,c,k,'normal',x,t,mm)
        print('done',c,k,flush=True)
def start():
    prepare()
    if check(rawdir):return
    freeze(rawdir,'140-142',[plan],dict(primary=choices,parity=['129E','134C'],baseline='E',scope='母版全窗逐字段、分钟压力与成交校验，原倍率动态执行。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(raw_work,costs))
        finish(rawdir)
    except Exception as err:failed(rawdir,err);raise
if __name__=='__main__':start()
