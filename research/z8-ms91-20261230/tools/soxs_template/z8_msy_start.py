"""MS91-102. Three four-round loops. Independent research, no live routing."""
from .z8_msx_run import *
from . import z8_msx_run as ext,z8_msx_trail as x90,z8_msx_review as extra,z8_msx_audit as prev,z8_msx_minute as micro
from .z8_msy_policy import Config,approve
Y=ROOT/'z8-ms91-102_20261230'
CATY=ROOT.parent/'backtest_catalog'/Y.name
PLAN=Y/'00-plan'
labels={'91':'把 V7 次日净义务提前到全部联合审批','92':'有待退库存时按其压力收紧，最多五点','93':'用加密旧库存漂移代替额外待退扣减','94':'用同一个风险上限折算全部存量，取消单独缓冲参数',
'95':'半导体上冲失速才减速，已转负时交原防守','96':'加密底部恢复只保留第一步，保留原趋势倾斜','97':'合并上冲减速与底部单步','98':'在本组领跑方案上删去半导体减速的跨日记忆',
'99':'上行倾斜只调当日一档，取消跨日偏移','100':'第三仓按一个剩余需求向量连续归还','101':'合并当日倾斜与单向量归还','102':'本组最优路径上撤掉币间额外上行倾斜'}
newkeys=list(labels)
baselines=['69J','69L','85','90','R','JLR96']
bench={k:x90.registry[k]for k in baselines}
vnames=bench|{k:'Z8.MS'+k+'@0.1.0' for k in newkeys}
models1={str(i):Config(policy=tag)for i,tag in enumerate(('net','exit','float','one'),91)}
benchcfg={'69J':Config(),'69L':Config(joint=False,ceiling=.9),'85':Config(policy='both',joint=False,ceiling=.9),'90':Config(policy='together',joint=False,ceiling=.9)}
def dest(k):return Y/f'{int(k)-90:02d}-MS{k}'
def seal(p,label,parents,notes,ids=None):
    p.mkdir(exist_ok=True,parents=True)
    src={q.name:digest(q) for mask in ('z8_msy_*.py','z8_msx_*.py','z8_msz_*.py')for q in Path(__file__).parent.glob(mask)}
    src.update(read_json(extra.W/'protocol.json')['data_visibility']['code'])
    for k,v in src.items():assert digest(Path(__file__).with_name(k))==v
    freeze(p,dict(strategy_id='Z8.'+label,strategy_version='1.0.0',baseline=bench['69J'],controls=bench,variants=ids or vnames,capital=S,costs=dict(main=.001,stress=.003),
        windows={q:[dates[l],dates[r],r-l] for q,(l,r) in spans.items()},parameters=notes,data_visibility=dict(code=src,parent={q.relative_to(ROOT).as_posix():verify(q) for q in parents},
        clock='z8-window@1.0.0，纽约共同日线和 UTC20 按原时点。前期预热，收盘前已完成数据、实持、在途和当时已知的净请求。盘中成交及其后收益只核算。'),
        execution='固定 75000 U，109期日级代理与1300期混合成交，保留原交接成本、加密345、半导体内部冻结逐腿分账、第三仓次开与原生94期独立模拟。统一净值复合。',scoring='生存约束在先，比较双成本共同收盘较低 Calmar、Sortino、年化与日历回撤。z2-robustness@1.0.0，全部已见历史。'))
def init():
    if (PLAN/'results.json').exists():valid(PLAN);return
    binding=ext.CAT/'MSX.binding.json'
    q=read_json(binding)
    assert q['html']=='47c313f3ef111a535f8138b72d8f0f9e231537326ab9e3358b86473f355e8191'
    assert digest(ext.CAT/'MSX.html')==q['html']
    for k,v in q['seals'].items():assert valid(ext.H/k)==v
    seal(PLAN,'MS91-102-plan',[extra.W,ext.A,ext.P,source.P,source.I],dict(prior=digest(binding),models={k:asdict(v)for k,v in (benchcfg|models1).items()},events=blocks,rounds=labels,
     thesis='双核风险错配优先核实可用本金，始终不提前释放预期卖款。第二组检验趋势末段与修复机会成本，第三组检验资金流转和上行倾斜的状态是否多余。否定证据包括跨期收益反转、额外风险缺口、撤关键段及延迟后落后。',
     family='按三组各三项机制与一项精简逐轮回测后复核。首组基于69J共同审批，91把净义务计入新增之前，92额外留出待退名义的压力至多5点，93改为只对已持与在途加密涨10%计费，94改用原95%上限的倒数折算全部已占用量。二组按首组入选权限独立做95与96，97联合，98精简三者中首选。三组按前轮入选独立做99与100，101联合，102精简组内领先版。各组冻结子协议。每组保留独立基准及传入底座，不强制换代。优先移除新增状态，不能通过事后调参否定原判据。',
     score='组内排序先看常规与两种半量的1.3倍固定、结算权益、决策、提交日期缺口少，再看全窗与HYPE前后相对69J双成本净年化不降、日历回撤不深、Calmar与Sortino不降的整窗数，再按双成本较低 Calmar、较低 Sortino 排序。每组四条均衡量；从第二组起传入路径也参加排序。不得把进入复核当晋升。首组若全未过仍以风险较低者研究。通用PBO独立用低Calmar排名，含淘汰和近邻。邻档以选中权限的95%改原90%、100%压力边界仅作敏感性，100%无安全余量绝不用于正式。若存在第三仓衰减另测相邻权重。禁止新增信号时点。',
     audit='主比较69J，另看69L、85、90、正式R和JLR96。完全沿用上一轮14段及相邻合并、年度，126/252首尾非重叠，DSR，6/8块PBO。扩展与滚动504期隔一期、每126期取较低Calmar最大者作历史选模诊断。入选追加去最佳和前三回放、同敞口重演（差距0.001，至多4步）、延迟、阻塞、去布油、原生、分钟上界，1.1/1.3/1.5压力。晋升必须不新增也不遗留1.3缺口、独立前瞻及标准全部达标。样本不足明示。'))
    tab(PLAN/'support.csv',rec(ext.D/'coverage.csv'))
    done(PLAN,prior=bench)
def saved(k):return Config(**read_json(dest(k)/'protocol.json')['parameters']['config']) if k in newkeys else benchcfg[k]
def parent_view(c,k):
    if k in baselines:return x90.nav(c,k)
    return eng.load(dest(k)/f'{c}.npz')
def view(c,k):return parent_view(c,k)
def panel(c,k,s):
    if k in baselines:return extra.panel(c,k,s)
    return eng.load(dest(k)/f'{s}-{c}.npz')
def rank(k):
    row=read_json(dest(k)/'results.json')['results']
    return (-row['breaches'],row['windows'],row['calmar'],row['sortino'])
def choose(keys):return max(keys,key=rank)
def leaders():
    prevkey=None;out=[]
    for i in range(0,12,4):
        if not (dest(newkeys[i+3])/'results.json').exists():break
        pool=([prevkey]if prevkey else [])+newkeys[i:i+4]
        prevkey=choose(pool);out.append(prevkey)
    return out
def measure(c,k,x):
    y=view(c,'69J');metrics=[]
    np.testing.assert_allclose(np.cumprod(1+x['rows'][:,:3].sum(1)),x['nav'][1:],rtol=1.e-10)
    np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-10)
    for ph,(l,r)in spans.items():
        row=a.stat(x,y,l,r);old0=a.stat(y,y,l,r)
        ok=all(row[f]+1.e-10>=old0[f]for f in ['calmar','sortino','cagr'])and row['dd']<=old0['dd']+1.e-10
        metrics.append(dict(key=k,id=vnames[k],cost=c,phase=ph,start=dates[l],end=dates[r],n=r-l,passed=int(ok),**row,
         **{b:row['multiple']/z.metric(view(c,b),l,r)['multiple']-1 for b in baselines}))
    return metrics
def summarize(p,k):
    rows=[];risks=[];breaches=0
    for c in COST:
        rows+=measure(c,k,view(c,k));mask=np.zeros(N-CUT,bool)
        for s in ('normal','half','half3'):
            x=panel(c,k,s)
            for tag,v in sheet(x,1.3).items():
                if tag=='upper':continue
                mask|=v>=1
                risks.append(dict(key=k,cost=c,case=s,stage=tag,peak=max(v),hits=sum(v>=1),day=dates[CUT+int(np.argmax(v))]))
        breaches+=int(sum(mask))
    tab(p/'metrics.csv',rows);tab(p/'risk.csv',risks)
    summary=dict(breaches=breaches,windows=sum(all(v['passed']for v in rows if v['phase']==f)for f in ('full','pre','post')),
        **{f:min(float(v[f])for v in rows if v['phase']=='full')for f in ['cagr','calmar','sortino']})
    print('review',k,summary,flush=True)
    done(p,**summary)
def play(c,k,cfg):
    table={k:cfg}
    adapters=m.d.locally(ext.endpoints.__wrapped__,approve=approve,trials=table)()
    fn=m.d.locally(ext.late,endpoints=lambda:adapters)
    full=m.d.locally(ext.full,late=fn,endpoints=lambda:adapters)
    x,y,tr=full(c,k)
    p=dest(k)
    h.store(p/f'{c}.npz',**x)
    h.store(p/f'normal-{c}.npz',**y,**tr)
    for s in ['half','half3']:
        y,f=fn(c,k,s)
        h.store(p/f'{s}-{c}.npz',**y,**f)
def runround(ex,k,cfg,parents,comments,task=play):
    p=dest(k)
    if (p/'results.json').exists():valid(p);return
    seal(p,'MS'+k,[PLAN,*parents],dict(config=asdict(cfg),hypothesis=labels[k],notes=comments))
    try:
        list(ex.map(task,COST,[k]*2,[cfg]*2))
        summarize(p,k)
    except Exception as exception:fail(p,exception);raise
def first():
    init()
    with ProcessPoolExecutor(2)as ex:
        for k,cfg in models1.items():
            runround(ex,k,cfg,[extra.W] if k=='91'else [dest(str(int(k)-1))],'统一两核新增等比例审批，净义务和可见的旧仓逐腿取严格者。拒绝后不得削减旧库存。')
    print(leaders())
if __name__=='__main__':first()
