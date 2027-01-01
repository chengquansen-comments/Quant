"""MS131–135, isolated three-sleeve historical study."""
from .z8_mte_run import *
from . import z8_mte_run as parentRun,z8_mte_proof as parentProof,z8_mte_audit as parentAudit,z8_mtf_model as control
from .z8_mtf_model import Rule
home=R/'z8-ms131-135_20261231';cat=home.parent.parent/'backtest_catalog'/home.name
plan=home/'00-plan';d1=home/'01-fill';d2=home/'02-v7';d3=home/'03-cycle';d4=home/'04-lean';d5=home/'05-stress';dd=home/'06-replay'
stages=[d1,d2,d3,d4]
groups=[['131C','131V','131B'],['132T','132S','132X'],['133D','133W','133B'],['134E','134F','134C']]
new=sum(groups,[]);paths={k:d for d,keys in zip(stages,groups) for k in keys}
bench={'129E':'Z8.MS129E@0.1.0',**parentRun.bench}
tags=bench|{k:'Z8.MS'+k+'@0.1.0'for k in new}
explain=dict(zip(new,['仅加密减仓确认','仅半导体双重确认','两仓合并确认','五日趋势确认','只置换加密可选增强','置换且需趋势','三期未用额度','趋势反向时少批可选增强','三期与衰减联合','等价有限状态简化','取消连续加速','取消加速且仅加密确认']))
V=a.adapter0.B
def read(path):return json.loads(path.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,label,rows):
    assert rows,label
    z.write(p,label,rows)
def table(p,label):
    with (p/(label+'.csv')).open(encoding='utf-8-sig') as file:return list(csv.DictReader(file))
def seal(p,stage,parents,details,models):
    p.mkdir(exist_ok=True,parents=True)
    source={q.name:digest(q)for q in [p for pat in ['z8_mtd_*.py','z8_mte_*.py','z8_mtf_*.py']for p in Path(__file__).parent.glob(pat)]}
    for mod in [z,z.engine9,ce,math0,rights,a,oldb,official,a.adapter0,a.engine0,a.guard,z.rb,pair]:
        f=Path(mod.__file__);source[f.name]=digest(f)
    for mod in ['bzw36_room','bzw31_ticket','bzw17_peak','bzw20_check_r1','mta_policy','profit_engine_r1','jlv_ledger','jx43_guard','durable_run','msupr_intraday','msz_capital']:
        f=Path(__file__).with_name('z8_'+mod+'.py');source[f.name]=digest(f)
    z.freeze(p,dict(strategy_id='Z8.MS'+stage,strategy_version='0.1.0',baseline=bench['124E'],controls=bench,variants=tags|{k:'Z8.MS'+k+'@0.1.0'for k in models if k not in tags},
        capital=S,costs=dict(main=.001,stress=.003),windows={k:[dates[l],dates[r],r-l]for k,(l,r)in spans.items()},
        parameters=dict(models={k:asdict(q)for k,q in models.items()},details=details),
        data_visibility=dict(inputs={str(t.relative_to(R)):z.verify(t)for t in parents},code=source,clock='纽约共同收盘与原加密日切按冻结129E时点。只用已完成日线、截至当前的净减仓及内层成交、上期申请及此刻已知库存和义务。分钟仅用于估值和既定委托模拟。'),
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
    if k in ('129E','124E','39S','E'):return parentProof.stresspath(c,k,s)
    return parentRun.parent(c,k,s)
def file(p,c,k,s='normal'):return p/(c+'-'+k+'-'+s+'.npz')
def load(p):return a.eng.load(p)
@lru_cache(80)
def data(c,k):
    if k in bench:return parent(c,k)
    return load(file(paths.get(k,d5),c,k))

def cfg(k):
    if k=='124E':return Rule(**asdict(parentRun.cfg(k)))
    if k=='129E':return Rule(**asdict(parentRun.cfg(k)))
    return Rule(**read(paths.get(k,d5)/'protocol.json')['parameters']['models'][k])
def leaders():return [read(p/'results.json')['results']['selected']for p in stages if (p/'results.json').exists()]
def stage_models(n):
    if n==0:return {k:Rule(source=t)for k,t in zip(groups[0],['coin','semi','both'])}
    p=cfg(leaders()[n-1])
    if n==1:return {'132T':replace(p,trend=True),'132S':replace(p,allocation='swap'),'132X':replace(p,allocation='swap',trend=True)}
    if n==2:return {'133D':replace(p,duration=3),'133W':replace(p,temper=True),'133B':replace(p,duration=3,temper=True)}
    return {'134E':replace(p,leaner=True),'134F':replace(p,simple=True,leaner=True),'134C':replace(p,simple=True,leaner=True,source='coin')}
@lru_cache(2)
def receipts(c):
    evidence=np.zeros((1300,3));events=np.zeros(1300,int)
    for row in table(V,c+'-late-orders'):
        q=sum(v['signed_quantity']for v in json.loads(row['execution']))
        assert abs(q-float(row['filled']))<1.e-8 and row['day']>row['signal']
        if not q or row['day']>=dates[-1]:continue
        i=dates.index(row['day'])-cut
        assert i>0
        j=['SOXS','SOXL','SPY'].index(row['asset'])
        evidence[i,j]+=q;events[i]+=1
    return evidence,events
def design():
    if check(plan):return
    official.identity()
    f=parentRun.cat/'MS130.binding.json'
    assert digest(f)=='27595e28860b3943444a68444acafae98caf8413d01ac5bb7dbbfa99c2bab372'.replace(' ','')
    for name,h in read(f)['seals'].items():
        assert parentRun.check(parentRun.home/name)and z.verify(parentRun.home/name)==h
    assert cfg('129E')==Rule()
    for c in costs:receipts(c)
    seal(plan,'131-135-plan',[parentRun.plan,parentRun.d4,parentRun.d5,parentProof.dd,parentAudit.audit,V],dict(prior=digest(f),family=explain,groups=groups,
      purpose='检验旧仓实际减仓后能否恢复受限 V7 趋势申请并保留防守和等敞口收益。若只在单一短窗、迟一期或配平后失效，或重现资金缺口，否决晋升。MS124E 收益母版、MS129E 防守母版独立对照。全部历史已经使用，独立前瞻零。无真实交易。',
      support='冻结母版核对。加密数量净减且与原申请重合主压542/541期，与同向V7被拒新增同现13/14期，后段5/4期，前后相隔超过21期仅8组。扩到三期有31/33期，五期33/34期。稀疏，仅分步恢复，不凭行情针对单次事件选界。',
      clock='截至共同收盘已有的加密净减数量与上一期计划减量取小，按上一期价格估算。V7 组合代理数量还要求同一工具内层有已完成反向净成交，按成交日可见，不用未来未成或取消。仅作为风险授权凭据，原承诺与全部库存仍照旧。延迟一期为原引擎单移，库存按当期。五日方向只用当期与历史已完成的工具价格。',
      methods='131C/V/B 仅加密、仅 V7、合并。先算129E，再按减量压力只恢复续持 V7 尚被拒部分。首次最多缺口1/4、风险0.625点，连续确认加倍，仍不得超过母版97.5%和当前审批前申请。132T要五期价格方向支持，132S用已批未发的加密可选增强等名义置换并沿用129E原压力线，132X联合。133D未用额度最多留三期，先到先扣不可重复，133W出现释放且五期反向少批V7可选新增，133B联合。134E有限状态等价重写，134F去掉连续加速，134C再仅认加密。不替换资格、仓龄、持仓上限、第三仓回收和报价。无确认不得松上限。',
      ranking='前922期截至2024年底筛选。两成本常规和加密半量日级四项加分钟持有、在途、买入先行、同分钟先买压力达到100%日期并集优先，再小化双档最大回撤增幅，再最大化相对124E逐仓静态等名义和原Calmar增量中较弱值、低Calmar、低索提诺。第一轮从有实际变化的新路径中选安全代表，无变化则整组比较。二三轮保留上轮。第四轮要求双成本无新增缺口，低Calmar至少99.5%，年化至多降0.5点、回撤至多加0.1点，优先134C、134F、134E。锁定后段不改选。',
      validation='第五轮全组合常态、单移、双半量、阻塞、去油，1.1/1.3/1.5冲击，1.3全无缺口，1.5固定本金去重不比129E更多。对两母版、39S、正式MS109b降低高名义侧重演，倍率初始1.075，下限0.85，最多六次，仅选名义差最小，0.01个百分点容差，分段不重拟合。未达到标不足。恢复步长半倍、1.5倍。事件14段和63期块撤最大及前三并保留供给历史，逐年、126/252首尾、滚动与扩展504隔一期每126换，累计族六八块PBO与DSR。分段和全窗主压对124E年化回撤Calmar索提诺不劣，重大改善仍为年化增加20点或回撤下降5点。沿用既有稳健性门槛及独立前瞻，不自动晋升。'),stage_models(0))
    finish(plan)
class Allocation(base124.Ledger):
    def snapshot(self,i,total,snap):
        if not i:
            self.lines=[];self.quotes=[];self.water=control.Water();self.snap=[]
        assert i==len(self.snap) and abs(total-S)<1.e-6
        self.snap.append(np.stack([snap[0].copy(),snap[1]/total]))
    def permission(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
        i,prev,request=memory
        assert i==len(self.lines)
        s=self.snap[i]
        assert np.max(abs(s[0]*s[1]-held))<1.e-9
        out=self.water.apply(self.seq[i],s,self.proof[i],self.masked,cfg,held,pending,carry,goal,owed,boost,prev,request,stress,net)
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
    with patch.object(a.adapter0,'watch',log.snapshot,create=True),patch.object(a.adapter0,'ce_callback',log.category,create=True),patch.object(inspect,'getsource',inspect_policy),patch.object(a,'entry',active),patch.object(z.engine9,'hooked',hook),patch.object(a.tape,'flowdetail',observe):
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
    pack={**x,**t,**full,'rights':lines,'room':cap,'ticket':flags,'release':np.stack(log.water.notes),'snapshots':np.stack(log.snap),'proof7':log.proof}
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
            x,log,mm=simulate(c,'129E',cfg('129E'),scene=s,minute=True)
            compare_path(x,parent(c,'129E',s))
            frozen=load(parentProof.mfile(c,'129E',s))
            for q in frozen:np.testing.assert_array_equal(frozen[q],mm[q])
            persist(folder,c,'129E',s,x,log,mm)
    for k,q in models.items():
        for s in ('normal','half'):
            x,log,mm=simulate(c,k,q,scene=s,minute=True)
            if k=='134E':compare_path(x,source(c,leaders()[-1],s))
            persist(folder,c,k,s,x,log,mm)
def source(c,k,s):
    if k in bench:return parent(c,k,s)
    return load(file(paths[k],c,k,s))
def minutes(c,k,s):
    p=parentProof.mfile(c,k,s) if k in ('129E','124E','39S') else paths[k]/f'{c}-{k}-{s}-minutes.npz'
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
            for tag in ['equity','buy_first','pending','tie_first']:buffer|=mm['peak_'+tag]>=1.
        counts.append(int(sum(buffer[:train-cut])))
        penalties.append(met[c]['dd']-oldb.a.stat(parent(c),parent(c),0,train)['dd'])
        b0=oldb.a.matched(data(c,k),parent(c),0,train)
        margin.append(min(b0['delta'],met[c]['excessCM']))
    return dict(key=k,changed=sum(np.sum(abs(data(c,k)['goal'][:train-cut]-parent(c,'129E')['goal'][:train-cut]).max(1)>1.e-10)for c in costs),hits=sum(counts),ddPenalty=max(0.,max(penalties)),worst=min(margin),low=min(t['calmar']for t in met.values()),sortino=min(t['sortino']for t in met.values()),
            main=met['main']['cagr'],stress=met['stress']['cagr'],ddMain=met['main']['dd'],ddStress=met['stress']['dd'])
def rank(r):return (-r['hits'],-round(r['ddPenalty'],10),r['worst'],r['low'],r['sortino'])
def execute():
    design()
    with ProcessPoolExecutor(2)as pool:
        for n,d in enumerate(stages):
            if check(d):continue
            choices=stage_models(n)
            b=leaders()[-1] if n else '129E'
            seal(d,str(131+n),[plan,*stages[:n]],dict(parent=b,intent={k:explain[k]for k in choices}),choices)
            try:
                list(pool.map(worker,costs,[n,n],[choices,choices]))
                rows=[score(k)for k in [b,*choices]]
                if n<3:
                    pool0=rows if n else [q for q in rows[1:] if q['changed']] or rows[1:]
                    chosen=max(pool0,key=rank)['key']
                else:
                    def ok(t):
                        return t['hits']<=rows[0]['hits']and t['low']>=.995*rows[0]['low']and all(t[v]>=rows[0][v]-.005 for v in ('main','stress'))and all(t[v]<=rows[0][v]+.001 for v in ('ddMain','ddStress'))
                    chosen=next((q['key']for q in reversed(rows[2:])if ok(q)),'134E')
                save(d,'design',rows)
                finish(d,selected=chosen,base=b)
                print(chosen,flush=True)
            except Exception as exc:failed(d,exc);raise
if __name__=='__main__':execute()
