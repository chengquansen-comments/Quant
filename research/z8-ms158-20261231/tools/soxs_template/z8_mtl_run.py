"""MS158–162. Fixed test of MS157T; daily research replay only."""
from .z8_mtk_audit_r1 import *
from . import z8_mtk_audit_r1 as priorAuditK,z8_mtk_probe as priorProbe,z8_mtk_run_r2 as priorRun
home=R/'z8-ms158-162_20261231';cat=home.parent.parent/'backtest_catalog'/home.name
protocol,may,comparison,pressure,neighbor,episodes,review=[home/n for n in ('00-plan','01-may','02-controls','03-stress','04-neighbors','05-events','06-audit')]
mainkeys=['157T','157E','129E','E']
display={'157T':'MS157T','157E':'MS157E','129E':'MS129E','E':'正式 MS109b','158D1':'撤 5 月 12 日','158D2':'撤 5 月 15 日','158D12':'两次均撤','158Month':'撤 5 月全部首档','158Equal':'同倍率 MS129E','160L':'首档 1.1 倍','160H':'首档 1.3 倍'}
switches={'158D1':['2026-05-12'],'158D2':['2026-05-15'],'158D12':['2026-05-12','2026-05-15'],'158Month':['2026-05-04','2026-05-12','2026-05-15']}
neighbors={'160L':1.1,'160H':1.3}
refs4={k:diag(k)if k in ('157T','157E')else ALLIDS[k]for k in mainkeys}
newids={t:diag(t)for t in [*switches,*neighbors,'158Equal','159-innerLag','159-innerPartial','161-1','161-3','161-expand','161-roll',*[f'161C{i+1:02}'for i in range(9)]]}
def freeze(p,title,parents,detail):
    p.mkdir(exist_ok=True,parents=True)
    src={f.name:digest(f)for pat in ('z8_mtl_*.py','z8_mtk_*.py','z8_mtj_*.py','z8_msv_ledger_r1.py','z8_jlr_combined.py','z8_msy_math.py','weather_v3_partial_short.py','weather_v3_limit_short.py') for f in Path(__file__).parent.glob(pat)}
    src.update(read(lastReview.verdictdir/'protocol.json')['data_visibility']['code'])
    svsrc={f:digest(build.m.srcdir.parent/f) for f in ['z8-sv43-r-20261229/run43b.py','z8-sv43-r-20261229/state43.py','z8-sv37-20261228/replay37.py','z8-sv31-20261227/replay31.py','z8-sv25-20261227/lean.py','z8-sv13-20261227/model.py']}
    z.freeze(p,dict(strategy_id='Z8.MS'+title,strategy_version='0.1.0',baseline=ALLIDS['E'],controls=refs4,variants=newids,capital=S,costs=dict(main=.001,stress=.003),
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


def size(c):return float(only(table(staged,'fit'),cost=c)['scale'])
def read_fixed(c,k,typ='risk'):
    return load(file(staged,c,k,typ))if k=='157T'else series(c,k,typ)
def fixed_min(c,k,typ):
    if k=='157T':return load(staged/f'{c}-157T-{typ}-minutes.npz')
    if k=='157E':return loadmin(c,k,typ)
    if k=='129E'and typ=='risk':return load(hist.deep/f'{c}-129E-normal-minutes.npz')
    return load(F.mfile(c,k,'normal'))
def clusters(c):
    idx=np.flatnonzero([row['changed']=='1' for row in table(staged,c+'-157T-boost')[:-1]])
    return [[int(q)for q in grp]for grp in np.split(idx,np.flatnonzero(np.diff(idx)>21)+1)]
def init():
    if check(protocol):return
    official.identity()
    binding=priorRun.cat/'MS157.binding.json'
    assert digest(binding)=='28149fc4511334cd8959cf38a35d25a8fe116e88673bff5ceea3c6d48c7a9197'
    old=[]
    for name,sha in read(binding)['seals'].items():
        p=priorRun.home/name
        assert priorRun.check(p)and z.verify(p)==sha
        old.append(p)
    assert train==922 and N==1409 and cut==109
    assert all(len(clusters(c))==9 for c in costs)
    freeze(protocol,'158-162-plan',old+[hist.fit,prior.three],dict(subject=diag('157T'),rule=asdict(single),reference=digest(binding),
        premise='保留两本短仓原订单，仅把每轮首次1.4倍增强降到1.2倍，前一收盘原始许可也大于1倍时恢复1.4。连续进攻可接续，急转折先少承担风险。检验是否跨独立行情减少深回撤，还是只依靠2026年5月。留后行情已见，不再挑选模型。',
        support={c:[[dates[cut+i]for i in g]for g in clusters(c)]for c in costs},
        calibration='MS157T两档按前922期相对MS109b冻结净日波动校准倍率，误差容限0.5%。保持原始1.075和各自锁定倍率两套口径，所有撤回反事实固定母版本次倍率，不在事后复调。增设与MS157T相同执行倍率的原MS129E控制。对照各自沿用已封存训练倍率。较低共同收盘Calmar，日历最大回撤及持续时间、次数、索提诺与终值。独立前瞻和等名义不作门槛。',
        may=switches,ablation='MS158：核对原路径、两次单独、同时和整月撤回。原日许可切回直接1.4，重新生成半导体净收益、减速和三仓成交，不删除行情。检查未受干预的前缀及内部订单不变。对照E沿用上轮同日期已核实的MS157E复演。全窗、入篮前后、训练与后487期另报。',scales={c:size(c)for c in costs},
        stress='MS159：双成本原倍率和冻结倍率各跑六种标准场景和额外内部滞后、短模块首窗半量，补做MS129E同内部扰动对照。按原1.1/1.3/1.5向量，1.3不得有模型资金缺口，1.5固定本金六场景不多于原MS129E。保留组合层延迟与半导体内层延迟的差异。',
        perturb='MS160：首档1.1和1.3，其余不变，不据此改选。相同直接母版重算。累计历史656再加两个邻档，主压日收益联合去重。原倍率与等风险两组分别评估，压力诊断、时序和撤回路径不计选模支持。',
        evidence='MS161：原倍率按相隔超过21期将起始决策分9组，依次单组恢复1.4；原14段按相对129E正贡献撤最大及前三，两成本交叉。504训练隔离21期每126期扩展/滚动，在T与129E之间选择原较低Calmar，跨界保留状态。另按自然年、首尾126/252所有偏移下的Calmar、回撤和同步相对提升，按63/126期同步5000次循环块重采样，种子162000加宽度。重叠起点不是独立证据。',
        gates='MS162：既有z8-risk-review@1.1.0及Z2稳健性其余要求。主压全窗及留后对正式版年化、低Calmar、回撤和索提诺，原版双成本年化+20点或回撤降5点重大线；截至2024年末匹配，原版原14段及63块集中度、撤最佳与前三、PBO六八块、DSR调整、窗口、邻档、延迟和时序。另列撤两次后的较低Calmar和相对129E回撤，不能用更好情景覆盖失败。无自动晋升。'))
    end(protocol,'冻结原方案与全部反证。',selected='157T')
def verify_inner(c,key,u,where):
    base=sleeve(staged,c,'157T')
    for f in ['short','executed']:
        assert table(where,c+'-'+key+'-'+f)==table(staged,c+'-157T-'+f)
    np.testing.assert_array_equal(base['timing'],u['timing'])
def case_rows(x,c,k,label,use,other=None):
    records=[]
    for b in ['E','129E','157E','157T']+(['158Equal']if other is not None else []):
        y=other if b=='158Equal'else read_fixed(c,b,use)
        for ph,(l,r)in segments.items():
            v=metric(x,y,l,r);u=metric(y,y,l,r)
            cash=(x['rows'][l:r,:3]-y['rows'][l:r,:3]).sum(0)*S
            records.append(dict(key=k,cost=c,ref=b,series=use,case=label,phase=ph,vol=vol(x,l,r),otherVol=vol(y,l,r),otherCM=u['calmar'],otherDD=u['dd'],otherCAGR=u['cagr'],otherSortino=u['sortino'],otherN20=u['n20'],otherD20=u['d20'],deltaCoin=cash[0],deltaSemi=cash[1],deltaThird=cash[2],**v))
    return records
def restore(c,folder,label,items):
    seq=[single]*1300
    for i in items:seq[i]=Rule()
    u=innerpass(folder,c,label,seq)
    verify_inner(c,label,u,folder)
    diff=np.flatnonzero(abs(u['gear'][:,0]-sleeve(staged,c,'157T')['gear'][:,0])>1.e-12)
    changed=[j for j in items if table(staged,c+'-157T-boost')[j]['changed']=='1']
    assert list(diff)==sorted(set(changed)),(diff,changed)
    return u
def replay_may(c):
    records=[];t0=size(c)
    q=innerpass(may,c,'158-check',[single]*1300)
    for field,arr in sleeve(staged,c,'157T').items():np.testing.assert_array_equal(q[field],arr)
    for use,alpha in [('risk',t0),('raw',1.075)]:
        x,t,mm=execute_book(c,'157T',single,q,alpha,minute=True)
        compare_path(x,read_fixed(c,'157T',use))
        frozen=fixed_min(c,'157T',use)
        for field in mm:np.testing.assert_array_equal(mm[field],frozen[field])
    equal=execute_book(c,'158Equal',Rule(),sleeve(dirs[0],c,'129E'),t0)[0]
    storepath(may,c+'-equal',equal)
    for use in ['risk','raw']:
        for k in mainkeys:
            records+=case_rows(read_fixed(c,k,use),c,k,'normal',use,equal if use=='risk' else None)
        if use=='risk':records+=case_rows(equal,c,'158Equal','normal',use)
        for tag,code in [('158D1','157D1'),('158D2','157D2'),('158D12','157D12')]:
            u=load(priorProbe.probeDir/f'{c}-{code}.npz')
            records+=case_rows(u,c,'157E',tag,use)
    for code,items in switches.items():
        ix=[dates.index(d)-cut for d in items]
        u=restore(c,may,code,ix)
        for use,alpha in [('risk',t0),('raw',1.075)]:
            x,t,mm=execute_book(c,code,single,u,alpha)
            np.testing.assert_allclose(x['nav'][:cut+min(ix)+1],read_fixed(c,'157T',use)['nav'][:cut+min(ix)+1],rtol=1.e-11)
            storepath(may,f'{c}-{code}-{use}',x)
            records+=case_rows(x,c,'157T',code,use,equal if use=='risk'else None)
        print('restored',c,code,flush=True)
    save(may,'results-'+c,records)
def step_run(path,tag,fn,pool,parents,params,review0):
    if check(path):return
    freeze(path,tag,parents,params)
    try:
        list(pool.map(fn,costs))
        end(path,review0,selected='157T')
    except Exception as e:failed(path,e);raise
def run():
    init()
    with ProcessPoolExecutor(2)as pool:
        step_run(may,'158-may',replay_may,pool,[protocol],dict(dates=switches), '逐日切回原始1.4倍许可，两成本和两套倍率。')
if __name__=='__main__':run()
