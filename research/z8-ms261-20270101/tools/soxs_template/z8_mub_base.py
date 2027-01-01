"""MS215 is a historical requalification, not a new trading rule."""
from .z8_mua_fit import *
from . import z8_mua_fit as ua,z8_mtz_fit as uz,z8_mua_stress as us,z8_mua_metrics as metrics0
home=R/'z8-ms215-200_20270101';cat=R.parent/'backtest_catalog'/home.name
planB,pressB,perfB,histB,checkB,familyB,walkB,auditB=[home/q for q in ['00-plan','01-pressure','02-robust','03-history','04-challenge','05-family','06-walk','07-audit']]
L='210L';T='210S';O='212O'
focus=[L,T,O];subjects=[B,*focus];modes=['raw','risk']
hosts={L:uz,T:uz,O:ua,B:ua}
refs={k:hosts[k].ids[k]for k in subjects}
ids=refs
extra={f'{k}-{tag}':f'Z8.MS215-{k}-{tag}@0.1.0'for k in focus for tag in ('risk','low','high','remove1-main','remove1-stress','remove3-main','remove3-stress','roll','expand','carry')}
upper=2.;warn=1.
previous=ua.home/'20b-review200'
def level(c,k,m):return hosts[k].scale(c,k,m)
def normal(c,k,m,minute=False):return hosts[k].book(c,k,m,minute)
def sealed(p):
    if not(p/'results.json').exists():return False
    h=verify(p)
    assert read(cat/p.name/'backtest_record.json')['artifacts_sha256']==dict(protocol=digest(p/'protocol.json'),results=h)
    info=read(p/'protocol.json')['data_visibility']
    for n,sha in info['code'].items():assert digest(Path(__file__).with_name(n))==sha,n
    for n,sha in info['parents'].items():assert digest(R/n/'results.json')==sha,n
    return True
def freeze(p,refs,detail):
    assert __debug__ and not (p/'protocol.json').exists()
    p.mkdir(exist_ok=True,parents=True)
    code={f.name:digest(f)for t in ('z8_mub_*.py','z8_mua_*.py','z8_mtz_*.py','z8_mty_*.py','z8_mtx_*.py','z8_mtw_base.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS215-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
      parameters=dict(crypto=codes,events=breaks,base=1.075,scenarios=scenes,detail=detail),
      data_visibility=dict(code=code,parents={str(q.relative_to(R)):digest(q/'results.json')for q in refs},registration='3f469be15e39657cd4f83e5ba0383cd25bfd5bd0efa20b42e38876f7e5942dcc',calendar='按冻结共同日和UTC20加密截止、短市可见时间，分钟只用于执行与压力。首109代理，2021-10-06起1300期原启动库存，原生94期另列。'),
      execution='固定75000 U，净收益复合。正式MS185EM原调拨前参考净值、资金份额时钟和基础申请，在正式MS185EM之上分别重走持有资格、仓龄、增强、三仓预留、半导体净额、资金费、借贷、调拨、345模拟挂单与在途。保留所有硬限制，原持有资格与新增预算分开，统一压力去重计量。',
      scoring='z8-risk-review@1.1.0。双成本共同收盘Calmar各自严格优于对照，排名取较低值。日历回撤含周末，等名义只归因。历史已见，无自动晋升或委托。'))
def end(p,**kw):
    z.finish(p,dict(promoted=False,orders=False,**kw))
    q=cat/p.name/'backtest_record.json';q.parent.mkdir(exist_ok=True,parents=True)
    z.write_frozen(q,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=verify(p))))
    print('sealed',p.name,flush=True)
def fail(p):
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(error=traceback.format_exc()[-2800:],protocol=digest(p/'protocol.json')))


def run():
    if sealed(planB):return
    from . import z8_ms185em_official as formal
    assert formal.identity()['strategy']==read(Path('runbooks/official-portfolio-review.json'))['strategy']==refs[B]
    policyPath=ua.home/'state-risk200.json'
    assert digest(policyPath)=='05027dd0e819ebfe2f9470527324867f04de02eaeb182f2785a47ea5675258f1'
    assert read(policyPath)['ceiling']==upper and read(policyPath)['warning']==warn
    for source,prefix,h in [(ua,'MS214','47eb56bd1dce0653476e656710ba7beeffae0aba208579f29784130a4b579a6a'),(uz,'MS210','b491d5e48bae91c2c9ecd599b0da22cc948c313ea4edbcd9a41594862f036b26')]:
        meta=source.cat/(prefix+'.binding.json')
        assert digest(meta)==h
        q=read(meta)
        for n,h0 in q['seals'].items():assert verify(source.home/n)==h0
        for key,f in [('html',source.cat/(prefix+'.html')),('state',source.home/'state.json'),('report',source.home/'report.md')]:assert digest(f)==q[key]
    for tag,h0 in read(policyPath)['stages'].items():assert verify(ua.home/tag)==h0
    freeze(planB,[previous,ua.matched,uz.matched,ua.metrics,uz.metrics,ua.stress,ua.home/'16b-peak150',ua.home/'17b-check150',ua.home/'18-family150',ua.home/'10-delay',uz.home/'10-delay',ua.prior.raw],dict(
        description='用户要求按200%上限复核旧压力否决。仅做历史再评价，不改规则或实际仓位。主检验三项由用户事前点名。触发额外收益的假设为趋势扩张收益超过资金占用、错过回补和延迟成本，若优势依赖放大、少数强势期或单个成交顺序则推翻。',
        inventory='检索此前 MS 系列冻结三仓记录，有同窗综合压力或重冲击越过100%的留作复评，区分历史硬否决、预警、其他实质失败与证据缺失。异口径不拼接净值，不能仅凭放宽上限给历史赢家晋升。',
        ceiling=upper,warning=warn,inputHash=digest(policyPath),original='1.075原双核倍率，沿用各版独立账本。只用训练813期组合净收益波动匹配，两成本独立锁定同一目标，相对正式误差不超过0.5%。同日资金压力取库存、在途、提交及成交次序的最严边界，1.3倍和1.5倍冲击均须不超过200%。100%及以上单列预警。审批线不动。',
        evidence='2021-05-03起1409期，前109代理单列。主窗去代理1300，后487，入篮前982及后318、原生94。逐一比正式版，不按已见HYPE段选参。原及等风险双档终值与Calmar不低且日历回撤不扩大。主窗两成本分别审查，优先等风险Calmar，年化和索提诺不降、日历回撤不增加，实质性门槛双成本原年化多20点或回撤改善5点。',
        robust='沿用z8-risk-review、z8-hype-floor、z2-robustness。累计族六八块PBO，DSR，126和252首尾不重叠窗口，原事件组与固定63组，撤销原倍率各档最佳和前三重算与静态配平去段，逐年、63/126区块自助法5000次。强度0.8/1.2，延迟一期、两种半量、换仓阻塞、去油、只买慢或卖慢。扩展和滚动504隔21，每126期每个候选与正式版独立按训练低Calmar重选。已见历史，独立前瞻不参与否决。'))
    try:
        fit=[]
        for c in costs:
            b=normal(c,B,'risk')
            for k in subjects:
                m=hosts[k]
                v=one(table(m.matched,'fit'),cost=c,key=k)
                assert abs(float(v['goal'])-float(one(table(ua.matched,'fit'),key=B,cost=c)['goal']))<1.e-12
                for mode in modes:
                    x=normal(c,k,mode);u=vol(x,cut)
                    assert abs(u-float(v[mode+'_vol']))<1.e-10
                    for key in ('nav','cal','core','goal','order','rights','rows'):
                        if k in (T,B):np.testing.assert_allclose(ua.book(c,k,mode)[key],uz.book(c,k,mode)[key],atol=1.e-9,rtol=1.e-11)
                    fit.append(dict(key=k,cost=c,mode=mode,scale=level(c,k,mode),goal=v['goal'],trainVol=u,gap=u/vol(b,cut)-1.,postVol=vol(x,*phases['post']),lateVol=vol(x,*phases['late'])))
        csvout(planB,'fit',fit);end(planB,ids=refs,verified=True)
    except Exception:fail(planB);raise
if __name__=='__main__':run()