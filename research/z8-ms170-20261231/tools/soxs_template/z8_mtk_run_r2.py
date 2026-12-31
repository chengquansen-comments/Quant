"""MS154–157. Historical sleeve-level study. No change to any official strategy."""
from .z8_mtj_fit import *
from . import z8_mtj_run_r1 as lastJ,z8_mtj_verify as lastReview,z8_mtk_inside as build,z8_mtk_rule as strategy
from .z8_mtk_rule import Rule,stage
home=R/'z8-ms154-157_20261231';cat=home.parent.parent/'backtest_catalog'/home.name
plan=home/'00-plan';dirs=[home/n for n in ('01-refill-r2','02-recovery','03-gear','04-compact')]
pressureDir=home/'05-pressure';proofDir=home/'06-validation';auditDir=home/'07-audit'
groups=[['154G','154M'],['155R','155S'],['156T','156Q'],['157E','157S','157O']]
keys4=sum(groups,[]);locator={k:p for p,group in zip(dirs,groups)for k in group}
roster=['129E','124E','134C','144R','E','39S','JLR96']
controlsID={k:ALLIDS.get(k,diag(k))for k in roster}
ids4={k:diag(k) for k in [*keys4,*[v+'-risk'for v in keys4],'157L','157H','157-switch','157-expand','157-roll','157-delayed','157-partial']}
def freeze(p,title,parents,detail):
    p.mkdir(exist_ok=True,parents=True)
    src={f.name:digest(f)for pat in ('z8_mtk_*.py','z8_mtj_*.py','z8_msv_ledger_r1.py','z8_jlr_combined.py','z8_msy_math.py','weather_v3_partial_short.py','weather_v3_limit_short.py') for f in Path(__file__).parent.glob(pat)}
    src.update(read(lastReview.verdictdir/'protocol.json')['data_visibility']['code'])
    svsrc={f:digest(build.m.srcdir.parent/f) for f in ['z8-sv43-r-20261229/run43b.py','z8-sv43-r-20261229/state43.py','z8-sv37-20261228/replay37.py','z8-sv31-20261227/replay31.py','z8-sv25-20261227/lean.py','z8-sv13-20261227/model.py']}
    z.freeze(p,dict(strategy_id='Z8.MS'+title,strategy_version='0.1.0',baseline=ALLIDS['E'],controls=controlsID,variants=ids4,capital=S,costs=dict(main=.001,stress=.003),
        windows={k:[dates[l],dates[r],r-l]for k,(l,r)in segments.items()},parameters=dict(protocol=standard,detail=detail),
        data_visibility=dict(inputs={str(v.relative_to(R)):z.verify(v)for v in parents},code=src,semi=svsrc,clock='纽约共同日线与UTC20原时钟。已完成的短模块模拟成交和截止当日的价格状态用于收盘决策，下一窗口执行。成交时间不用作入场点。首109期保持代理，执行段1300期。'),
        execution='固定75,000 U执行，日净收益复合。主压两档与原费用、资金费、调拨、在途、半导体借贷、保护时钟。SV44-live 内层三本重演，外层 plainStep 随其净值重算。冻结上游份额和基础授权，沿用MS129E组合审批及持有资格分离，保持加密和第三仓规则。',
        scoring='等风险匹配和双成本共同收盘较低Calmar。日历回撤含周末。等名义仅归因，独立前瞻不是门槛，所有样本已见，无自动晋升或交易。'))
def finish(p,**kw):
    z.finish(p,dict(orders=False,production=False,forward=0,**kw))
    out=cat/p.name/'backtest_record.json';out.parent.mkdir(parents=True,exist_ok=True)
    z.write_frozen(out,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=z.verify(p))))
    print('sealed',p.name,flush=True)
def check(p):
    if not(p/'results.json').exists():return False
    meta=read(p/'protocol.json')['data_visibility']
    for f,h in meta['semi'].items():assert digest(build.m.srcdir.parent/f)==h
    for f,h in meta['code'].items():assert digest(Path(__file__).with_name(f))==h,f
    for f,h in meta['inputs'].items():assert z.verify(R/f)==h,f
    assert read(cat/p.name/'backtest_record.json')['artifacts_sha256']==dict(protocol=digest(p/'protocol.json'),results=z.verify(p))
    return True
def failed(p,e):
    import traceback
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(protocol_sha256=digest(p/'protocol.json'),error=traceback.format_exc()[-2600:]))





def end(p,review,**extra):
    finish(p,review=review,**extra)

def init():
    if check(plan):return
    official.identity()
    f=lastJ.cat/'MS153.binding.json'
    assert digest(f)=='51e0ddb560ec2ee6537b3831258b05d586e7e9c5f8cbbaeb9f6607f1844f45a9'
    parents=[build.m.B,build.m.eng.SV/'inside2',audit139.out]
    for name,h in read(f)['seals'].items():
        assert lastJ.check(lastJ.home/name) and z.verify(lastJ.home/name)==h
        parents.append(lastJ.home/name)
    freeze(plan,'154-157-plan',parents,dict(seed=digest(f),hypothesis='上一轮对半导体新增统一折扣压制趋势。仅在模块自行发出普通补空或恢复请求时分步干预，区分浮盈回吐、短线走弱、恢复与外层加速。若收益仍靠少数日期，等风险和执行延迟失效则淘汰。保护后恢复原始许可不由库存创造。',
        observed='SV44-live 双短仓主成本共133笔普通补空，按从预热实际模拟成交重建的平均成本都为毛浮盈，无亏损补仓对照。保护后首次REFILL与显式恢复合计85次。方向三个ADD日稀少，不单独拟合。主压正常1.4增强130／131期。无HYPE和有HYPE分开，历史代理和早期预热不计新规则增量。',
        design='154G 按各自卖空加权均价至最近一次增仓后最低收盘之间的毛浮盈回吐比例，154M 按SOXS五日未跌，分别收紧普通新REFILL。155R 保护后首次REFILL仅在上述五期弱势时缩量，155S 无条件分步。原显式RESTORE、退出、旧申请余量一律不动。每次收紧最多新增量10%与该腿净值2.5点取小，同类五期内再次触发上限加倍，保持部分成交与原恢复。156T仅首次1.4增强先给1.2，连续许可1.4。156Q 只有SMH在20日线上且线升才给1.4，其余原1.4收至1.2。严禁改变深跌准入、0.5防守、常规1倍和三个分账。157E 用统一规则表复现，157S 共用弱势确认并取消额外攻击分支，157O 只保留普通补空。等价去重。',
        sequence='第一轮仅在两个新方案中选观察对象，后二轮允许保留父版，始终保留129E正式对照路径。主压分别按2024年末前922个收益期波动率匹配正式MS109b，以更高侧基础倍率向下。倍率0.8至1.075、最多4次、割线斜率0.15至2、相对误差0.5%。先少原倍率与配平后常规日级和分钟1.3超限日期，再看双成本达标，再比配平训练低Calmar、低索提诺。简化要求超限不增、配平达标、低Calmar保留99.5%、双档训练年化至多降0.5点和回撤至多加0.1点，优先更少分支，删除无效状态或等价保留。后487期只验证，不反向调参。',
        checks='冻结获选方案对正式、MS129E、MS124E、MS134C及144R。同风险原倍率分别报告，正式参照保持原油映射。常规、加密半量、第三仓半量、换仓阻塞、迟一期及去油，半导体内层另测首窗部分和新增决策滞后。1.3倍不得超限，1.5倍固定本金日期并集不超过原129E。邻域强度0.75和1.25，若只余增强分支则对1.2差值扰动。相对129E对原14段按两成本各自撤最佳与前三，延续当前状态和库存。扩展与滚动504期，隔21期每126期重选。累计644加全部新路径去重6／8块PBO、校正DSR、126/252首尾和正贡献集中度。原净年化双档增加20点或回撤降低5点的重大改善线不变。'))
    end(plan,'冻结三轮优化与一轮精简，新增仅发生于内层订单及既有增强许可。')
def leaders():return [read(p/'results.json')['results']['selected']for p in dirs if (p/'results.json').exists()]
def keyrule(k):
    if k=='129E':return Rule()
    return Rule(**read(locator[k]/'protocol.json')['parameters']['detail']['models'][k])
def series(c,k,kind='raw'):
    if k in keys4:return load(file(locator[k],c,k,kind))
    if k=='144R':return lastJ.source(c,k,kind)
    if kind=='risk' and k in CAND:return load(hist.fit/f'{c}-{k}-E.npz')
    return full(c,k)
def benchmark(c,k):return load(locator[k]/f'{c}-{k}-standard.npz')if k in keys4 else full(c,'E')
def execute_book(c,key,rule,inner,scale=None,sc='normal',minute=False):
    w=inner['w'];u=inner['ret'];fields=a.pack(c);calls=[0,0,0]
    def inp(cost):
        assert cost==c;calls[0]+=1
        return dict(fields,vplainStep=inner['brake'])
    def leg(cost,v):
        assert cost==c and v=='live';calls[1]+=1
        return w.copy(),u.copy()
    def parts(cost,panel):
        assert cost==c and panel=='late';calls[2]+=1
        return inner['parts'].copy()
    assert a.engine0.eng is build.m.eng
    with patch.object(a,'entry',a.m.d.locally(a.entry,pack=inp)),patch.object(a.engine0.eng,'leg',leg),patch.object(a.adapter0,'components',parts):
        x,quotes,mm=F.simulate(c,key,F.cfg('129E'),scene='normal'if sc=='omit'else sc,scale=scale,minute=minute,omit=sc=='omit')
    assert min(calls)>=1,calls
    np.testing.assert_allclose(x['payout'][:,2],x['book'][:,2],atol=1.e-7)
    np.testing.assert_allclose(x['fee'].sum(1),x['book'][:,16],atol=1.e-7)
    return x,quotes,mm
def innerpass(folder,c,key,series,scenario='normal'):
    data,orders,gear,trades=build.inside(c,series,scenario)
    z.store(folder/f'{c}-{key}-sleeve.npz',**data)
    for title,records in [('short',orders),('boost',gear),('executed',trades)]:save(folder,f'{c}-{key}-'+title,records)
    if key=='129E':
        v=build.m.eng.load(build.m.eng.SV/'inside2'/f'{c}-SV44-live.npz')
        for n in ('x','turn','e','dates'):np.testing.assert_array_equal(data[n],v[n])
        for n,value in [('parts',a.adapter0.components(c,'late')),('w',a.engine0.eng.leg(c,'live')[0]),('ret',a.engine0.eng.leg(c,'live')[1]),('brake',a.pack(c)['vplainStep'])]:
            np.testing.assert_array_equal(data[n],value,err_msg=n)
    return data
def sleeve(d,c,k):return load(d/f'{c}-{k}-sleeve.npz')
def raw_round(c,n,specs):
    p=dirs[n]
    if n==0:specs={'129E':Rule()}|specs
    for k,q in specs.items():
        u=innerpass(p,c,k,[q]*1300)
        if k=='157E':
            old=sleeve(locator[leaders()[-1]],c,leaders()[-1])
            for field in u:np.testing.assert_array_equal(u[field],old[field],err_msg=field)
        if n==3: # identify duplicates, checking the independently rebuilt path
            match=next((j for j in keys4 if j!=k and locator[j]in dirs[:3] and (locator[j]/'results.json').exists() and keyrule(j)==replace(q,compact=False)),None)
        else:match=None
        v,t,mm=execute_book(c,k,q,u,minute=True)
        if k=='129E':
            compare_path(v,full(c,k))
            ref=load(F.mfile(c,k,'normal'))
            for name in mm:np.testing.assert_array_equal(mm[name],ref[name])
        if k=='157E' or match:
            h=leaders()[-1]if k=='157E'else match
            compare_path(v,series(c,h))
        persist(p,c,k,'raw',v,t,mm)
        print('raw',c,k,np.round(vol(v),6),flush=True)
def prepare(n,pool=None):
    init()
    p=dirs[n]
    if check(p):return
    assert len(leaders())==n
    parent=leaders()[-1] if n else '129E'
    specs=stage(n,keyrule(parent))
    assert list(specs)==groups[n]
    freeze(p,str(154+n),[plan,*dirs[:n]],dict(firstFailure=digest(home/'01-refill'/'failed_run.json'),repair='原入口重导出 pack 与实际引擎全局未绑定，来源计数未通过即停。修订以局部闭包传入真实入口。策略、时钟与判据不变。',parent=parent,models={k:asdict(v)for k,v in specs.items()},purpose=['普通补空','保护后恢复','方向增强','等价与删减'][n]))
    try:
        if pool is not None:list(pool.map(raw_round,costs,[n]*2,[specs]*2))
        else:
            with ProcessPoolExecutor(2)as pool:list(pool.map(raw_round,costs,[n]*2,[specs]*2))
    except Exception as exc:failed(p,exc);raise
if __name__=='__main__':prepare(0)
