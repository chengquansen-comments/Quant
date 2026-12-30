"""Three research loops on frozen MS102. No changes to the original ledger."""
from .z8_msy_next import *
from . import z8_msy_next as origin,z8_msy_audit as hist,z8_msy_proof as checks,z8_msupr_intraday as intra,z8_wx06_water as tape
from .z8_mta_policy import RuleA,permit
Y=ROOT/'z8-ms103-114_20261230'
CATY=ROOT.parent/'backtest_catalog'/Y.name
PLAN=Y/'00-plan'
labels={'103':'下个共同收盘释放未发出的预留','104':'新旧名义同时预留原压力缓冲','105':'释放未发预留并覆盖新增漂移','106':'合并成一份批准额度，保留实持与在途',
'107':'优先补基础目标，再考虑增强','108':'优先恢复同向存量，再考虑新建','109':'只优先恢复同向基础目标','110':'删除分层资格，按当前增强倍率倒数分配第一批',
'111':'双周期倒波动份额连续分配增强','112':'两周期分歧时暂停新增增强请求','113':'一致时按连续份额分配，分歧时留现','114':'复用252期倒波动份额，删除短周期票'}
newkeys=list(labels)
baselines=['102','69J','85','69L','R','JLR96']
bench={k:origin.vnames[k] for k in baselines}
vnames=bench|{k:'Z8.MS'+k+'@0.1.0'for k in newkeys}
benchcfg={'102':RuleA(),**{k:RuleA(**asdict(v))for k,v in origin.benchcfg.items() if k!='90'}}
models1={'103':RuleA(retire=True),'104':RuleA(buffer=True),'105':RuleA(retire=True,buffer=True),'106':RuleA(retire=True,buffer=True,compact=True)}
def dest(k):return Y/f'{int(k)-102:02d}-MS{k}'
def seal(p,label,parents,notes,ids=None):
    p.mkdir(exist_ok=True,parents=True)
    src={q.name:digest(q) for mask in ('z8_mta_*.py','z8_msy_*.py','z8_msx_*.py','z8_msz_*.py')for q in Path(__file__).parent.glob(mask)}
    src.update(read_json(extra.W/'protocol.json')['data_visibility']['code'])
    for k,v in src.items():assert digest(Path(__file__).with_name(k))==v
    freeze(p,dict(strategy_id='Z8.'+label,strategy_version='1.0.0',baseline=bench['102'],controls=bench,variants=ids or vnames,capital=S,costs=dict(main=.001,stress=.003),
        windows={q:[dates[l],dates[r],r-l] for q,(l,r) in spans.items()},parameters=notes,data_visibility=dict(code=src,parent={q.relative_to(ROOT).as_posix():verify(q) for q in parents},
        clock='z8-window@1.0.0，纽约共同日线和 UTC20 按原时点。前期预热，收盘前已完成数据、实持、在途和当时已知的净请求。盘中成交及其后收益只核算。'),
        execution='固定 75000 U，109期日级代理与1300期混合成交，保留原交接成本、加密345、半导体内部冻结逐腿分账、第三仓次开与原生94期独立模拟。统一净值复合。',scoring='生存约束在先，比较双成本共同收盘较低 Calmar、Sortino、年化与日历回撤。z2-robustness@1.0.0，全部已见历史。'))

def init():
    if (PLAN/'results.json').exists():valid(PLAN);return
    f=origin.CATY/'MSY.binding.json'
    assert digest(f)=='7cc58388b7d647f1a924582b0a111778f38af31ad4663129d75fb638d86c6105'
    for d,s in read_json(f)['seals'].items():assert valid(origin.Y/d)==s
    seal(PLAN,'MS103-114-plan',[origin.PLAN,origin.dest('102'),hist.A2,checks.T,INPUTS],dict(prior=digest(f),models={k:asdict(v)for k,v in (benchcfg|models1).items()},events=blocks,rounds=labels,
     thesis='旧有压力高估可能来自未发出的仓龄申请。真实库存、反向旧腿、在途和第三仓义务继续取严。检验未发申请、压力缓冲、两核恢复和跨周期分配的独立增量。已知2024年11月，不以单日解决作结论。若付出更多深度回撤、过度集中或延迟失效则保留对照。',
     family='每组3优化1精简。103仅下期不再携带被仓龄扣下的未发申请，104用同一95%线同时给新增和存量留缓冲，105合并，106同时去除当期未批准预占。原生由实际库存与在途决定，不模拟虚拟释放。107至110沿用首组最好版本；107先满足当前目标除以本核增强倍率的增量，108先同向已有，109交集，110第一批为净新增除以增强倍率。均在原压力超限时先第一批再剩余，同批同比求解。111至114承接二组优选，增强份额为原63与252期倒波动比率的平均、二票一致否则零、前两者合并、仅252期比率，原资金份额及增强升降速率不变。双币、三币、无币、BTC、资金时钟沿用MS102，未新增单币决策。独立编号和参数逐轮先冻结，后三组不变更主协议。',
     score='每轮常规、加密半量、第三仓半量，合并日级四时点及分钟权益、含义务、全买先行1.3倍缺口，按共同区间去重，两成本求和。先少缺口，再多达标窗（全窗、无HYPE、有HYPE，两成本年化、日历回撤、共同Calmar、Sortino同时不劣102），再高双成本较低Calmar与较低Sortino，平局先精简。组一四项中选深查；二、三组含继承底座。未超母版不替换。界限扰动90%与97.5%（原5点缓冲加倍或减半），只查敏感性。另核查延迟、去布油、换仓受阻和原生94期、1.1/1.3/1.5倍冲击。所有相对收益与Calmar增量均对同场景。',
     audit='原14段与相邻合并、自然年、跨成本撤最佳及前三。按原参数重放总名义匹配（差≤0.001，高侧最多4次）。全部路径逐仓静态配平归因。126/252首尾非重叠窗、隔一期训练504后每126重选双成本低Calmar最优、扩展和滚动。按原标准6、8块去重累计PBO及DSR。主比较102，另列69J、85，R、JLR96。全年化、日历回撤、Calmar、Sortino跨三窗均守住且严于原标准，极端场景1.3无缺口且独立前瞻齐全才可建议晋升。'))
    rows=[]
    for c in COST:
        for s in ['normal','half','half3','stuck']:
            x=checks.panel(c,'102',s)if s!='stuck'else eng.load(checks.T/f'stuck-{c}.npz')
            t=x['approval'];pre=x['conservative'][:,4:];goal=x['goal'][:,4:]
            np.testing.assert_allclose(pre[:-1],x['decision'][1:,19:22],atol=1.e-10)
            gap=np.maximum(abs(t[:,17:24])-np.where(t[:,17:24]*t[:,31:38]>0,abs(t[:,31:38]),0.),0.)
            gap[:,:4]=np.maximum(0.,gap[:,:4]-t[:,38:42])
            both=(gap[:,:4].sum(1)>1.e-9)&(gap[:,4:].sum(1)>1.e-9)
            for label,mask in [('unissued',(abs(pre)-abs(goal)>1.e-9).any(1)),('both',both),('constrained',both&(t[:,4]>0)),*[(str(z0),t[:,2]>z0+1.e-10)for z0 in [.8,.85,.9,.95,.975,1.]]]:
                ix=np.flatnonzero(mask)
                rows.append(dict(cost=c,case=s,kind=label,above=len(ix),below=len(mask)-len(ix),clusters=int(len(ix)>0)+sum(np.diff(ix)>21),post=sum(mask[LAUNCH-CUT:])))
    tab(PLAN/'support.csv',rows);done(PLAN,baseline=bench['102'])

def saved(k):return RuleA(**read_json(dest(k)/'protocol.json')['parameters']['config'])if k in newkeys else benchcfg[k]
@lru_cache(50)
def view(c,k):
    if k in baselines:return origin.view(c,k)
    return eng.load(dest(k)/f'{c}.npz')
def panel(c,k,s):
    if k=='102'and s not in ('normal','half','half3'):return eng.load(checks.T/f'{s}-{c}.npz')
    if k in baselines:return origin.panel(c,k,s)
    return eng.load(dest(k)/f'{s}-{c}.npz')
def rank(k):
    row=read_json(dest(k)/'results.json')['results']
    return (-row['breaches'],row['windows'],row['calmar'],row['sortino'],int(int(k)%4==2))
def choose(keys):return max(keys,key=rank)
def leaders():
    prevkey=None;out=[]
    for i in range(0,12,4):
        if not (dest(newkeys[i+3])/'results.json').exists():break
        pool=([prevkey]if prevkey else [])+newkeys[i:i+4]
        prevkey=choose(pool);out.append(prevkey)
    return out
def measure(c,k,x):
    y=view(c,'102');metrics=[]
    np.testing.assert_allclose(np.cumprod(1+x['rows'][:,:3].sum(1)),x['nav'][1:],rtol=1.e-10)
    np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-10)
    for ph,(l,r)in spans.items():
        row=a.stat(x,y,l,r);old0=a.stat(y,y,l,r)
        ok=all(row[f]+1.e-10>=old0[f]for f in ['calmar','sortino','cagr'])and row['dd']<=old0['dd']+1.e-10
        metrics.append(dict(key=k,id=vnames[k],cost=c,phase=ph,start=dates[l],end=dates[r],n=r-l,passed=int(ok),**row,
         **{b:row['multiple']/z.metric(view(c,b),l,r)['multiple']-1 for b in baselines}))
    return metrics

def adapt_cycle(c,choices,scene):
    parent,counts=engine0.hooks(c,choices,scene)
    modes=tuple(v.cycle for v in choices)
    def wrap(fn):
        txt=parent(fn)
        if all(v=='vote'for v in modes):return txt
        if fn.__name__=='budget_bind' and 'votes=(r>.5)'in txt:
            needle='                inc=p[\'cap\']*np.array([frac,1.-frac])'
            assert txt.count(needle)==1
            txt=txt.replace(needle,needle+f"""
                style={modes!r}[i]
                pair=r[::2]
                if style=='long':frac=pair[-1]
                if style in ('continuous','joint'):frac=np.mean(pair)
                inc=p['cap']*np.array([frac,1.-frac])
                if style in ('agree','joint') and (pair[0]-.5)*(pair[-1]-.5)<=0:inc.fill(0.)""")
        if fn is proxy.bank:
            needle="        vote[i]=np.mean([float(z>.5)+.5*float(z==.5) for z in ratios])"
            assert needle in txt
            # The early proxy uses scalar fractions. Before 252 observations the vote is never consumed.
            flags=('vote',)*j.start+modes
            txt=txt.replace(needle,needle+f"""
        if i<{len(flags)}:
            style={flags!r}[i]
            if style=='long':vote[i]=ratios[-1]
            if style in ('continuous','joint'):vote[i]=.5*(ratios[0]+ratios[-1])
            if style in ('agree','joint') and (ratios[0]-.5)*(ratios[-1]-.5)<=0:vote[i]=-1.""")
        if fn is proxy.simulate:
            lines=[x for x in txt.splitlines()if 'vote['in x and 'aim' in x]
            if lines:
                assert len(lines)==1
                txt=txt.replace(lines[0],lines[0]+"\n        if p.vote[i]<0:aim[:]=0.")
        return txt
    return wrap,counts
def entry(table):
    rules=NS(**(vars(cap)|dict(permit=permit,demand=funcs.claim)))
    inner=m.d.locally(engine0.engine,cap=rules,inputs=pack)
    layer={}
    for name,needle,repl in [('late','self.memory,guard.stress)','self.memory,guard.stress,self.net.copy())'),
        ('early','bonus,memory,guard.stress)',"bonus,memory,guard.stress,np.asarray(state['next_v7']))")]:
        src=inspect.getsource(getattr(adapter0,name))
        assert src.count(needle)==1
        src=src.replace(needle,repl)
        if name=='late':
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
    full,fn=entry({k:cfg})
    p=dest(k)
    if k=='103':
        test,_=entry(benchcfg)
        x0,y0,t0=test(c,'102')
        same(x0,view(c,'102'),'MS102-replay')
        f=panel(c,'102','normal')
        for col,val in (y0|t0).items():np.testing.assert_array_equal(val,f[col],err_msg=col)
        print(c,'MS102 parity passed',flush=True)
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
def setup(k):
    if k in models1:return ('102'if k!='106'else '105'),models1[k]
    if int(k)<=110:
        b=leaders()[0];return b,replace(saved(b),tier=['base','held','both','weight'][int(k)-107])
    b=leaders()[1];return b,replace(saved(b),cycle=['continuous','agree','joint','long'][int(k)-111])
def run():
    init()
    with ProcessPoolExecutor(2)as ex:
        for i,k in enumerate(newkeys):
            p=dest(k)
            if (p/'results.json').exists():valid(p);continue
            b,cfg=setup(k)
            print('testing',k,'from',b,flush=True)
            parents=[PLAN,origin.dest('102') if not i else dest(newkeys[i-1])]
            if b!='102'and dest(b)not in parents:parents.append(dest(b))
            seal(p,'MS'+k,parents,dict(config=asdict(cfg),hypothesis=labels[k],parent=b,mode='精简' if i%4==3 else '优化',decision='按主计划逐轮重放两成本三种成交与分钟压力，不改变已有入篮、报价、资金费和调拨。'))
            try:
                list(ex.map(play,COST,[k]*2,[cfg]*2))
                summarize(p,k)
            except Exception as exc:fail(p,exc);raise
            if i%4==3:print('leaders',leaders(),flush=True)
if __name__=='__main__':run()
