"""MS69–80. One frozen family, two fixed parents; no order or official inputs."""
from . import z8_msw_report as ref,z8_ms_study as levels,z8_msw_study_r2 as parent
from .z8_msw_study_r2 import (np,Path,sys,json,inspect,hashlib,math,lru_cache,time,NS,eng,rt,proxy,ms,a,z,h,m,j,rb,days,dates,blocks,COST,N,CUT,LAUNCH,ROOT,spans,S,tab,rec,writer,freeze,read_json,digest,verify,atomic_write,finish,fail,ProcessPoolExecutor,pressure28,scenes,check0,done,valid,asdict,dataclass,base,Rule,run0,legacy,oldrisk,guard,old,adapter,seed,book,core,compare,patch)
from . import z8_msz_crypto as coins,z8_msz_semi as semi
H=ROOT/'z8-ms69-80_20261230'
CAT=ROOT.parent/'backtest_catalog'/H.name
D=H/'00-plan';I=H/'01-signals';P=H/'02-parity';E=H/'03-removal';U=H/'04-replay';A=H/'05-audit'
refs=['63L','63J','D','R','JLR96'];ver={k:ref.names[k]for k in refs}
def lock(p,label,parents,notes,ids=None):
    p.mkdir(exist_ok=True,parents=True)
    src={q.name:digest(q)for q in sorted(Path(__file__).parent.glob('z8_msz_*.py'))}
    src.update({Path(t.__file__).name:digest(Path(t.__file__))for t in [ref,levels,parent,adapter,seed,base,run0,parent.prior,legacy,oldrisk,rt.motor,rt.motor.base7,guard,rb,proxy,eng,old]})
    freeze(p,dict(strategy_id='Z8.'+label,strategy_version='1.0.0',baseline=ver['63L'],controls=ver,variants=ids or ver,capital=S,costs=dict(main=.001,stress=.003),
        windows={q:[dates[l],dates[r],r-l]for q,(l,r)in spans.items()},
        parameters=notes,data_visibility=dict(code=src,parent={q.relative_to(ROOT).as_posix():verify(q) for q in parents},clock='z8-window@1.0.0 纽约日线与UTC20按原短市截止。只用已完成收盘和实持、未平义务。下一时段收益只用于结算。'),
        execution='固定75000 U，复合收益指数。109期代理，2021-10-06按库存差成本衔接原1300期。加密345、V7按冻结的内层成交和独立外部缩放、第三仓次开。独立原生94期按合约订单成交。',scoring='双成本较低共同收盘Calmar排序，日历回撤与深度时间分列，z2-robustness@1.0.0。全部已见历史，不晋升。'))


@dataclass(frozen=True)
class Design:
    crypto:str='02'
    brake:str='original'
    days:int=3
    long_only:bool=False
    joint:bool=False
    ceiling:float=.90
    release:bool=True
models={'69L':Design(),'69J':Design(joint=True,ceiling=.95),
    '70':Design('03B'),'71':Design('04B'),'72':Design('05B'),
    '73':Design(brake='step'),'74':Design(brake='off'),'75':Design(days=2),
    '76':Design('03B','step'),'77':Design('03B',days=2),'78':Design('03B','step',2),
    '79':Design(long_only=True),'80':Design('03B',long_only=True)}
pool=list(models)[2:]
names=ver|{k:'Z8.MS'+k+'@0.1.0' for k in models}
roles={'69L':'三仓等价精简','69J':'联合对照等价精简','70':'底部额外恢复只留当期一档','71':'防守预算复用相对分位，去40期因子','72':'去掉底部额外恢复','73':'V7 减速只留当期一档','74':'移除 V7 附加减速','75':'第三仓回收只记当期与上期','76':'底部与 V7 同时改为一档','77':'底部一档与两期回收','78':'两处一档与两期回收','79':'增强分配只保留252期投票','80':'底部一档与单票分配'}
# State removed does not include a tag or disabled general-purpose branches.
deleted={'70':1,'71':1,'72':2,'73':1,'74':2,'75':1,'76':2,'77':2,'78':3,'79':1,'80':2}
def master(c,k='63L'):return ref.get(c,k)
def archive(c,k,s):return ref.latepath(c,k,s)
def prepare():
    b=ref.CAT/'MSW.binding.json'
    assert digest(b)=='c3b39025b2315ea56d01c72d1d0077d9a84b17f5f5d067c2c1b5fada854ae652'
    for name,x in read_json(b)['seals'].items():assert valid(ref.H/name)==x
    for p in (ref.H/'report.md',ref.H/'state.json',ref.CAT/'MSW.html'):
        assert digest(p)==read_json(b)[{'report.md':'report','state.json':'state','MSW.html':'html'}[p.name]]
    lock(D,'MS69-80-plan',[ref.P,ref.A,ref.E,ref.V,levels.D,seed.B,eng.SV/'inside2',eng.SV/'check'],
      dict(models={k:asdict(q)for k,q in models.items()},roles=roles,events=blocks,inputs=digest(b),
       equivalence='69L对63L，69J对63J，双成本七种执行逐字段完全一致才可称无损。原生重开单列。基准历史自2021年5月起的1,409期，HYPE后318期。无损别名不重复计入试验。信号时钟、已持旧仓、在途、原95/80及附加限额、第三仓优先权保持。双币参考只跑到最后消费期。原生94期不建参考。只重算真实可获得的输入，不填早期历史。',
       tests='69改写加密趋势与共享状态、SV44-live方向和附加减速，第三仓只维护当月赢家与有效缺口，双核只保留原始生效的步进逻辑。70至80按列出删项分别与63L比较，另列63J、MS02、R和JLR96。前109期沿用冻结上游的实际可用分支。两期回收权重1和1/2。63/252票改单票时只改增强归属，波动预热与调拨不改。无入篮前历史借用。预热期内选择保持母版。',
       gates='全窗、入篮前后主压年化和共同收盘Calmar不降，日历最大回撤不加深，容差1e-10。每项先跑常规与延迟。保全者中优先删项多、再按全窗低Calmar，若全失败只选全窗低Calmar最高的作反证。优先对象和单独删项70加测阻塞、两种部分成交、去布油、原生94期。新增1.3倍超限日期单列。子仓名义匹配全列，复算入选对象与70的同平均总名义，高侧最多四步差0.001。差异和失败均留档，邻档只按信号开关做归因，不声称天然符合参数稳健性。',
       anti='原14区间和年度，跨成本撤最大及前三正段，126/252不重叠首尾及隔离一期的504扩展与滚动选择，累计可比路径6/8块PBO与双成本DSR。额外复核原先已测试的经济路径作为重复实验。已见样本，没有独立前瞻，禁止自动晋升。'),names)
    done(D,variants=len(models))
if __name__=='__main__':
    try:prepare()
    except Exception as e:fail(D,e);raise
