"""MS190–193. Four frozen round groups, MS188D as parent."""
import sys
sys.setrecursionlimit(10000)
from .z8_mtt_fit import *
from .z8_mtt_challenge import one,pick
from . import z8_mtt_fit as prior,z8_mtt_book_r1 as engine,z8_mtu_model as rules
from . import z8_mts_core as core
home=R/'z8-ms190-193_20270101';cat=R.parent/'backtest_catalog'/home.name
plan,wtr,metal,fire,lean,matched,stress,tests,metrics,audit=[home/q for q in ['00-plan','01-water','02-metal','03-fire','04-lean','05-match','06-risk','07-tests','08-metrics','09-audit']]
stages=[wtr,metal,fire,lean];groups=rules.GROUPS
D='D06';J='R010';controls=[B,D,J];active=list(rules.RULES);keys=controls+active
ids=prior.ids|{k:'Z8.MS'+k+'@0.1.0'for k in active}
extra={k+'-'+tag:ids[k].split('@')[0]+'-'+tag+'@0.1.0'for k in keys for tag in ['risk','low','high','late','noHype','noProxy','same','may']+[f'E{i:02}'for i in range(14)]}
extra.update({j:'Z8.MS193-'+j+'@0.1.0'for j in ['roll','expand','rollSafe','expandSafe']})
codes=prior.codes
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
    code={f.name:digest(f)for t in ('z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS190-193-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[B],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
      parameters=dict(crypto=codes,events=breaks,base=1.075,scenarios=scenes,detail=detail),
      data_visibility=dict(code=code,parents={str(q.relative_to(R)):digest(q/'results.json')for q in refs},registration='3f469be15e39657cd4f83e5ba0383cd25bfd5bd0efa20b42e38876f7e5942dcc',calendar='按冻结共同日和UTC20加密截止、短市可见时间，分钟只用于执行与压力。首109代理，2021-10-06起1300期原启动库存，原生94期另列。'),
      execution='固定75000 U，净收益复合。正式MS185EM原调拨前参考净值、资金份额时钟和基础申请，在MS188D之上分别重走持有资格、仓龄、增强、三仓预留、半导体净额、资金费、借贷、调拨、345模拟挂单与在途。保留所有硬限制，按声明分离额外缓冲，统一压力去重计量。',
      scoring='z8-risk-review@1.1.0。双成本共同收盘Calmar各自严格优于对照，排名取较低值。日历回撤含周末，等名义只归因。历史已见，无自动晋升或委托。'))
def end(p,**kw):
    z.finish(p,dict(promoted=False,orders=False,**kw))
    q=cat/p.name/'backtest_record.json';q.parent.mkdir(exist_ok=True,parents=True)
    z.write_frozen(q,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=verify(p))))
    print('sealed',p.name,flush=True)
def fail(p):
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(error=traceback.format_exc()[-2800:],protocol=digest(p/'protocol.json')))

def folder(k):return prior.raw if k in controls else next(p for p,g in zip(stages,groups)if k in g)
def path(c,k,mm=False):return load(fp(folder(k),c,k,'normal-mm' if mm else 'normal'))
@lru_cache(2)
def source(c):
    orig=j.intent(c,B);ref=j.intent(c,D)
    recalculated,states=j.target(c,*j.config(D))
    np.testing.assert_array_equal(recalculated,ref)
    return orig,ref,states,ex.cushion(c)
def run():
    if sealed(plan):return
    from . import z8_ms185em_official as official
    assert official.identity()['strategy']==ids[B]==read(Path('runbooks/official-portfolio-review.json'))['strategy']
    q=prior.cat/'MS189.binding.json'
    assert digest(q)=='1bc577fb13afa5e7098671f9fbd4b7b0126b87011a785142236d07cb6d3d9816'
    info=read(q)
    for col,p in [('report',prior.home/'report.md'),('html',prior.cat/'MS189.html'),('state',prior.home/'state.json')]:assert digest(p)==info[col]
    refs=[]
    for n,h in info['seals'].items():
        f=prior.home/n;assert prior.sealed(f)and verify(f)==h
        refs.append(f)
    counts=[]
    for c in costs:
        x=path(c,D);par=path(c,B)
        o,w,f,buf=source(c)
        down=o[cut:-1,1:].sum(1)-w[cut:-1,1:].sum(1)
        extra=x['rows'][cut:,7]-np.maximum(x['prior'],x['third'])
        for title,mask in [('cut',down>1.e-9),('increase',down<-1.e-9),('upThird',(down>1.e-9)&(x['third']>x['prior']+1.e-9)),('increaseReserve',(down>1.e-9)&(x['rows'][cut:,7]>par['rows'][cut:,7]+.0001)),('excess',extra>.0250001),('approval',x['limits'][:,5]>1.e-5),('duplicate',(down>1.e-9)&(x['limits'][:,5]>1.e-5)),('impulse',(down>1.e-9)&(f[cut:-1,0]>0)),('restoration',(down>1.e-9)&(f[cut:-1,2]>0))]:
            for side in (0,1):
                z0=np.flatnonzero(mask==bool(side))
                counts.append(dict(key=title,cost=c,side=side,n=len(z0),episodes=int(len(z0)>0)+int(sum(np.diff(z0)>21)),dev=int(sum(z0<813)),late=int(sum(z0>=813)),post=int(sum(z0>=982))))
    freeze(plan,refs,dict(hypothesis='加密临时减仓若被第三仓占用，核心恢复可能推迟；已主动降低的加密申请仍受额外增量缓冲时可能重复防守。若修复只在已见后段或只靠加大风险，则否决。对照185EM、188D及189R。只在后1300期改变许可，三轮提升一轮删减，组间固定、可并行，分别按开发锁定。',counts=counts,groups=groups,rules=rules.RULES,labels=rules.TEXT,
      method='W按加密相对正式在非BTC三腿的净缺口限制第三仓新申请，先核旧持仓与未平占用，不强卖。P只退2.5点缓冲上方被动现金，W兼退，每期至多5点。G按净减比例抵扣额外波动缓冲，下限零，所有原硬审批和80%线不动。F仅在原有合格双边重合腿间按缺口分配，按D06冲量正部每期增1/8退1/4分步补回，不超原额。S改用已有D06分步反弹系数。L仅用未减比例同时乘第三仓新增和额外缓冲。无新市场阈值。保持日线、原时点、持仓资格独立，旧单未成不释放。',
      ranking='去代理2021-10-06至2026-12-10为主。只用前813个执行期末至2024年底，原倍率双成本、再对12条路径同成本以最低开发波动为参照，只向下调双核倍率，限制[.8,1.075]，最多四次割线，尽量控制到0.24%，每对相对正式与母版误差均须不超0.5%。后487锁定，HYPE边界2025-09-05。开发按原及配平1.3倍缺口合计少、配平合格、1.5倍固定缺口相对188D多出日数少、较低等风险Calmar、较低原Calmar、较低配平索提诺排序。前三轮各留代表，总代表允许精简组在同安全、原及配平各成本Calmar至少99.5%、年化至多降0.5点、回撤至多加深0.1点时优先L再S。含母版优胜与新挑战者分列。全窗含共用代理仅作次级检查。',
      tests='锁定代表深验。八情景原及配平1.3倍无缺口，固定1.5倍六项去重日期不超过母版与正式。去代理、后487及有无HYPE两成本Calmar须高于185EM、188D，净年化和索提诺不退、日历回撤不升。相对正式原年化增加20点或回撤低5点。新增规则强度0.8及1.2，全14段切回，最佳及前三主压交叉重演。去代理813训练切入后487，隔21期、每126期扩展及504滚动重选，加列过滤已知压力缺口的重选。PBO历史1296列加本轮全部新路径和邻档联合去重，DSR额外两项。按Z8及Z2标准复核，配对63/126块各5000次。历史已见，禁止晋升及交易。'))
    csvout(plan,'support',counts);end(plan,selected=None)
if __name__=='__main__':run()