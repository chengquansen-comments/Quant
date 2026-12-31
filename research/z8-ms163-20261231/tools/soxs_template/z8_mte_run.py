"""MS126-130 research only. One allocation decision per shared close."""
from .z8_mtd_run_r1 import *
from . import z8_mtd_run_r1 as base124,z8_mtd_audit_r1 as baseAudit,z8_mtd_proof_r1 as baseProof,z8_mte_model as policy
from .z8_mte_model import Proposal
home=R/'z8-ms126-130_20261231';cat=home.parent.parent/'backtest_catalog'/home.name
plan=home/'00-plan';d1=home/'01-cover';d2=home/'02-size';d3=home/'03-priority';d4=home/'04-lean';d5=home/'05-stress';dd=home/'06-replay'
stages=[d1,d2,d3,d4]
groups=[['126D','126R'],['127N','127Q'],['128P','128T','128B'],['129E','129O','129S']]
new=sum(groups,[]);paths={k:d for d,keys in zip(stages,groups) for k in keys}
bench={'124E':'Z8.MS124E@0.1.0',**base124.bench}
tags=bench|{k:'Z8.MS'+k+'@0.1.0'for k in new}
explain=dict(zip(new,['按应退库存压力预留','按应退与新增的相对压力预留','两票分歧时限制新增总名义','按申请开方分配增强','退出中的核心不抢基础优先','仅递减该核心可选增强','优先与增强衰减合并','精简审批等价实现','统一基础缺口优先','一次按比例批准新增']))
def read(path):return json.loads(path.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,label,rows):
    assert rows,label
    z.write(p,label,rows)
def table(p,label):
    with (p/(label+'.csv')).open(encoding='utf-8-sig') as file:return list(csv.DictReader(file))
def seal(p,stage,parents,details,models):
    p.mkdir(exist_ok=True,parents=True)
    source={q.name:digest(q)for q in [p for pat in ['z8_mtd_*.py','z8_mte_*.py']for p in Path(__file__).parent.glob(pat)]}
    for mod in [z,z.engine9,ce,math0,rights,a,oldb,official,a.adapter0,a.engine0,a.guard,z.rb,pair]:
        f=Path(mod.__file__);source[f.name]=digest(f)
    for mod in ['bzw36_room','bzw31_ticket','bzw17_peak','bzw20_check_r1','mta_policy','profit_engine_r1','jlv_ledger','jx43_guard','durable_run','msupr_intraday','msz_capital']:
        f=Path(__file__).with_name('z8_'+mod+'.py');source[f.name]=digest(f)
    z.freeze(p,dict(strategy_id='Z8.MS'+stage,strategy_version='0.1.0',baseline=bench['124E'],controls=bench,variants=tags|{k:'Z8.MS'+k+'@0.1.0'for k in models if k not in tags},
        capital=S,costs=dict(main=.001,stress=.003),windows={k:[dates[l],dates[r],r-l]for k,(l,r)in spans.items()},
        parameters=dict(models={k:asdict(q)for k,q in models.items()},details=details),
        data_visibility=dict(inputs={str(t.relative_to(R)):z.verify(t)for t in parents},code=source,clock='纽约共同收盘与原加密日切按冻结124E时点。只用已完成日线、上期申请及此刻已知库存和义务。分钟仅用于估值和既定委托模拟。'),
        execution='z8-window@1.0.0。首109期保留母版代理，原账本1300期逐日成交与回收，保留BNO信号及上市后BZ成交和资金费，7.5万U固定执行，净值连乘。不开实盘。',
        scoring='按预注册各轮筛选窗双成本较低共同收盘Calmar及日历回撤，独立报告留后、分段、原生、成交与失败。z2-robustness@1.0.0。已见历史，禁止自动晋升。'))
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

def parent(c,k='124E',s='normal'):
    if k=='124E':return baseProof.stresspath(c,k,s)
    if k=='39S'and s=='normal':return load(file(base124.d1,c,k))
    if k=='39S':return baseProof.stresspath(c,k,s)
    return base124.parent(c,k,s)
def file(p,c,k,s='normal'):return p/(c+'-'+k+'-'+s+'.npz')
def load(p):return a.eng.load(p)
@lru_cache(80)
def data(c,k):
    if k in bench:return parent(c,k)
    return load(file(paths.get(k,d5),c,k))
def cfg(k):
    if k=='124E':return Proposal()
    return Proposal(**read(paths.get(k,d5)/'protocol.json')['parameters']['models'][k])
def leaders():return [read(p/'results.json')['results']['selected']for p in stages if (p/'results.json').exists()]
def stage_models(n):
    if n==0:return {'126D':Proposal(safety='amount'),'126R':Proposal(safety='ratio')}
    p=cfg(leaders()[n-1])
    if n==1:return {'127N':replace(p,enhancement='neutral'),'127Q':replace(p,enhancement='root')}
    if n==2:return {'128P':replace(p,queue='clean'),'128T':replace(p,overlap=True),'128B':replace(p,queue='clean',overlap=True)}
    return {'129E':replace(p,reduced=True),'129O':replace(p,reduced=True,queue='organic'),'129S':replace(p,reduced=True,queue='proportional')}
def design():
    if check(plan):return
    official.identity()
    f=base124.cat/'MS125.binding.json'
    assert digest(f)=='ca3c047db9d7add8696a8d9694b8aa7164393a3ccf4df906f490d51014599e1a'
    for name,h in read(f)['seals'].items():
        assert base124.check(base124.home/name)and z.verify(base124.home/name)==h
    assert baseProof.lead()=='124E'and asdict(base124.cfg('124E'))==asdict(Model(sweep=1.,lean=True,enhancement='demand'))
    seal(plan,'126-130-plan',[base124.plan,base124.d4,base124.d5,baseProof.dd,baseAudit.audit,z.o39,z.drill40,a.T],dict(prior=digest(f),family=explain,groups=groups,
      purpose='降低未退出库存与新增同时存在时的合并压力，检验等敞口后能否提高收益。保持原持有资格及报价、原分步调拨。稀疏情景仅限新增，绝不视未成交为现金。若效果来自少数危机、迟一期或等名义反转、触发额外缺口则不支持晋升。',
      methods='第一轮 126D 用实际与结转逐腿应退名义较大值估算1.3压力，最多降2.5点。126R 预留2.5点乘应退压力占应退与新增压力之比。联合上限从原97.5%下降，未平和在途仍全量入账。第二轮 127N 在两票分歧时保留比例但将额外申请名义限于原均分总量，127Q 对分歧时的申请开方分配。第三轮 128P 只在一仓有应退时让另一仓同向基础优先，128T 在自身应退与新增同时存在时按应退占比抑制可选新增增强，128B 联合。第四轮 129E 精简为原入选路径等价计算，129O 全部基础请求优先，129S 删除排序仅余同比例审批。全部沿用MS124E多周期投票，75%第三仓申请上限，未用部分回收，原始持有方向与库存独立。没有加大风险敞口上限。',
      ranking='只用设计段截至2024-12-31，首109期保持历史代理。各轮按两成本常规和加密半量在决策、提交、固定、收盘、分钟持有、旧义务、买入先行1.3达到100%的日期并集数优先；再比两档最差日历回撤增加，随后比双成本较低收盘Calmar与逐仓等名义后相对母版较差Calmar增量的保守值，最后按低Sortino。第一组只在两项保护机制间选复核对象，第二、三组保留上轮参选；精简后额外两项需无更多缺口，低Calmar保留99.5%，双档年化下降不超过0.5点、回撤恶化不超过0.1点，否则保留等价版。简化优先单比例再基础。后487期只复核，不改选。',
      validation='第五轮锁定一项，不加优化。正式MS109b保留原油代理，39S与124E用BNO信号及BZ上市后合约成交、费用。两成本重算常态、单次延迟、双侧半量、旧仓阻塞、去油，压力1.1/1.3/1.5倍。对124E和39S、正式MS109b按相同日净名义高侧倍率下调至平均差0.001，至多四次。对照固定同一预留现金。预留强度邻档0.5/1.5，仅改压力留量，绝不超过原许可。原14事件和63期块撤最佳与前三，分年、126/252两端、504训练隔一期每126滚动和扩展，累计去重六八块PBO、DSR、库存独立性。双成本提升年化20点或减少回撤5点为重大改善线；全窗与前后年化、日历回撤、Calmar、Sortino需守住，风险及原稳健性门槛含独立前瞻严格保留。已见历史，禁止自动晋升。'),stage_models(0))
    rows=[]
    for c in costs:
        x=parent(c);v=x['approval']
        due=policy.exit_load(v[:,31:38],np.column_stack((v[:,31:35],v[:,42:45])),v[:,17:24])
        inc=abs(v[:,17:24])-policy.base.cap.same(v[:,31:38],v[:,17:24])
        inc[:,:4]=np.maximum(0.,inc[:,:4]-v[:,38:42])
        for level in [0.,.8,.85,.90,.925,.95,.97]:
            flag=(inc.sum(1)>1.e-9)&(v[:,2]>=level)
            ix=np.flatnonzero(flag)
            rows.append(dict(cost=c,level=level,yes=sum(flag),other=len(v)-sum(flag),withExit=sum(flag&(due.sum(1)>1.e-9)),clusters=int(len(ix)>0)+sum(np.diff(ix)>21),pre=sum(flag[:982]),post=sum(flag[982:])))
    save(plan,'support',rows);finish(plan)
class Allocation(base124.Ledger):
    def permission(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
        i,prev,request=memory
        rule=self.seq[i]
        if rule.safety=='off':return super().permission(cfg,held,pending,carry,goal,owed,boost,memory,stress,net)
        if i==0:self.lines=[];self.quotes=[]
        assert i==len(self.lines)
        out=policy.approve(rule,self.masked,cfg,held,pending,carry,goal,owed,boost,prev,request,stress,net)
        self.lines.append(np.r_[prev,request,math0.book_mask(prev,request,goal),held*goal>0.,out[2][3]])
        return out
def simulate(c,k,model,scene='normal',scale=None,route=None,minute=False,omit=False,parking=None):
    seq=[model]*1300 if route is None else route
    assert len(seq)==1300
    pol=Combined(seq,omit,parking);log=Allocation(seq)
    old=z.engine9.hooked;orig=inspect.getsource
    def inspect_policy(fn):
        s=orig(fn)
        if fn is a.adapter0.late:
            needle='            f=super().apply(i,raw,share,r,common,fv)'
            assert s.count(needle)==1
            s=s.replace(needle,"""            intent=raw.copy()
            if not self.native and i<982:intent[:4]=common[:4]*share
            self.memory=(i,getattr(self,'priorIntent',np.zeros(7)),intent)
            self.priorIntent=intent.copy()
"""+needle)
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
    with patch.object(a.adapter0,'ce_callback',log.category,create=True),patch.object(inspect,'getsource',inspect_policy),patch.object(a,'entry',active),patch.object(z.engine9,'hooked',hook),patch.object(a.tape,'flowdetail',observe):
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
    pack={**x,**t,**full,'rights':lines,'room':cap,'ticket':flags}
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
def worker(c,n,models):
    folder=stages[n]
    if n==0:
        for s in ['normal','half']:
            x,log,mm=simulate(c,'124E',cfg('124E'),scene=s,minute=True)
            compare_path(x,parent(c,'124E',s))
            frozen=load(baseProof.mfile(c,'124E',s))
            for q in frozen:np.testing.assert_array_equal(frozen[q],mm[q])
            persist(folder,c,'124E',s,x,log,mm)
    for k,q in models.items():
        for s in ('normal','half'):
            x,log,mm=simulate(c,k,q,scene=s,minute=True)
            if k=='129E':compare_path(x,source(c,leaders()[-1],s))
            persist(folder,c,k,s,x,log,mm)
def source(c,k,s):
    if k in bench:return parent(c,k,s)
    return load(file(paths[k],c,k,s))
def minutes(c,k,s):
    p=baseProof.mfile(c,k,s) if k in ('124E','39S') else paths[k]/f'{c}-{k}-{s}-minutes.npz'
    return load(p)
def pressure(x):
    return pair.sheet(dict(x,nav=x['nav'][cut:]),1.3)
def score(k):
    met={c:oldb.a.stat(data(c,k),parent(c),0,train)for c in costs}
    counts=[];penalties=[];margin=[]
    for c in costs:
        buffer=np.zeros(N-cut,bool)
        for sc in ('normal','half'):
            x=source(c,k,sc);mm=minutes(c,k,sc)
            p=pressure(x)
            for tag in ['fixed','equity','decision','submission']:buffer|=p[tag]>=1.
            for tag in ['equity','buy_first','pending']:buffer|=mm['peak_'+tag]>=1.
        counts.append(int(sum(buffer[:train-cut])))
        penalties.append(met[c]['dd']-oldb.a.stat(parent(c),parent(c),0,train)['dd'])
        b0=oldb.a.matched(data(c,k),parent(c),0,train)
        margin.append(min(b0['delta'],met[c]['excessCM']))
    return dict(key=k,hits=sum(counts),ddPenalty=max(0.,max(penalties)),worst=min(margin),low=min(t['calmar']for t in met.values()),sortino=min(t['sortino']for t in met.values()),
            main=met['main']['cagr'],stress=met['stress']['cagr'],ddMain=met['main']['dd'],ddStress=met['stress']['dd'])
def rank(r):return (-r['hits'],-round(r['ddPenalty'],10),r['worst'],r['low'],r['sortino'])
def execute():
    design()
    with ProcessPoolExecutor(2)as pool:
        for n,d in enumerate(stages):
            if check(d):continue
            choices=stage_models(n)
            b=leaders()[-1] if n else '124E'
            seal(d,str(126+n),[plan,*stages[:n]],dict(parent=b,intent={k:explain[k]for k in choices}),choices)
            try:
                list(pool.map(worker,costs,[n,n],[choices,choices]))
                rows=[score(k)for k in [b,*choices]]
                if n<3:chosen=max(rows[int(not n):],key=rank)['key']
                else:
                    def ok(t):
                        return t['hits']<=rows[0]['hits']and t['low']>=.995*rows[0]['low']and all(t[v]>=rows[0][v]-.005 for v in ('main','stress'))and all(t[v]<=rows[0][v]+.001 for v in ('ddMain','ddStress'))
                    chosen=next((q['key']for q in rows[2:]if ok(q)),'129E')
                save(d,'design',rows)
                finish(d,selected=chosen,base=b)
                print(chosen,flush=True)
            except Exception as exc:failed(d,exc);raise
if __name__=='__main__':execute()
