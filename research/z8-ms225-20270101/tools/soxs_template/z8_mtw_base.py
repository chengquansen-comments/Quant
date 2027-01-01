"""MS198: symmetric structural counterfactuals, not deployable strategies."""
import sys
sys.setrecursionlimit(10000)
from .z8_mtt_fit import *
from . import z8_mtt_fit as prior,z8_mtt_book_r1 as engine,z8_mtv_base as archive
from .z8_mtt_challenge import one,pick
from itertools import combinations,permutations
from math import factorial
home=R/'z8-ms198_20270101';cat=R.parent/'backtest_catalog'/home.name
design,books,results=[home/q for q in ['00-design','01-ledgers','02-review']]
instruments=['BTC','ETH','SOL','HYPE']
start=phases['post'][0]
def key(mask):return 'K'+format(mask,'04b')[::-1]
def names(mask):return '+'.join(name for i,name in enumerate(instruments)if mask&(1<<i))or'无加密申请'
cases={key(mask):names(mask)for mask in range(16)}
cases.update({'ex'+s:'移出'+s+'，其余合格币承接'for s in instruments[1:]})
cases['even']='合格三币等额'
cases['btcCash']='同时有三币与BTC时取消BTC申请'
cases['onlyRotation']='仅在没有三币申请时取消BTC申请'
ids={k:('Z8.MS198-'+k+'@0.1.0' if k!=key(15)else prior.ids[B])for k in cases}
extra={};codes=prior.codes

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
    code={f.name:digest(f)for t in ('z8_mtw_*.py','z8_mtv_*.py','z8_hype_floor.py','z8_mtu_*.py','z8_mtt_*.py','z8_jms117_*.py','z8_jms112_*.py','z8_mts_*.py','z8_jms108_*.py','z8_jms111x_book.py','z2_robustness.py')for f in Path(__file__).parent.glob(t)}
    z.freeze(p,dict(strategy_id='Z8.MS198-'+p.name,strategy_version='0.1.0',variants=ids|extra,baseline=ids[key(15)],capital=S,costs={'main':.001,'stress':.003},windows={q:[dates[i],dates[l],l-i]for q,(i,l)in phases.items()},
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


def intervene(orders,k):
    w=orders.copy()
    p=w[start:];coins=p[:,1:]
    mass=coins.sum(1)
    if k.startswith('K'):
        p*=np.array([int(v)for v in k[1:]])
    elif k in ('onlyRotation','btcCash'):
        p[(mass>0) if k=='btcCash' else (mass==0),0]=0.
    else:
        if k=='even':coins[:]=(coins>0).astype(float)
        else:p[:,instruments.index(k[2:])]=0.
        available=coins.sum(1);valid=available>0.
        coins[valid]*=(mass[valid]/available[valid])[:,None]
        assert np.allclose(coins[valid].sum(1),mass[valid])
        np.testing.assert_array_equal(w[:,0],orders[:,0])
    assert not np.any(w[orders==0.]) and np.min(w)>=0
    assert not np.any(w[:start]-orders[:start])
    return w
def initial():
    if sealed(design):return
    assert __debug__
    from . import z8_ms185em_official as official
    assert official.identity()['strategy']==read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[key(15)]
    assert prior.sealed(prior.raw)
    for p0 in (archive.coverage,archive.metrics):assert archive.sealed(p0)
    counts=[]
    for c in costs:
        w=j.intent(c,B)[:-1]
        for ph in ['post','dual']:
            i,h=phases[ph]
            alt=w[i:h,1:];cnt=(alt>0.).sum(1);btc=w[i:h,0]>0.
            for n in range(4):
                idx=np.where(cnt==n)[0]
                counts.append(dict(cost=c,phase=ph,count=n,days=len(idx),btc=int(sum(btc[idx])),episodes=int(len(idx)>0)+int(sum(np.diff(idx)>21))))
        assert not np.any(w[:start,3])
    freeze(design,[prior.raw,archive.coverage,archive.metrics],dict(scope='事后结构归因，已见历史。严格保留MS185EM加密入篮资格、信号、BTC周期及上游独立份额。2025-09-05共同收盘后仅屏蔽部分申请。不可用作交易规则、候选入选或调整成分。',cases=cases,counts=counts,
        question='三币同步与内部权重、BTC接替及跨仓审批对三仓终值的影响。若剔除后收益未降，或来自其他仓补偿、集中于极少时段，则不能归因该币有稳定独立优势。',method='全部16个去留子集，四位按BTC、ETH、SOL、HYPE排序。未申请名义不强制转给其他币，组合原预留与风险审批自然反馈。另将三币逐个移出后按其余获准者原比例分配，及三币等额，均固定三币总申请、原生BTC，空篮留现。拆分BTC单独及并存时段。此前全部路径不动。原倍率1.075、主压成本与正式组合。三仓完整重放。',analysis='精确Shapley按16条路径的终值对数相对完全屏蔽归因，净现金分仓另列。前后159期、交易和净名义、回撤频率、压力和集中度。固定名义对照可能改变风险需求，不能当作等风险优势。分段仅评估无需重新选型。'))
    csvout(design,'coverage',counts);end(design)
def run_job(task):
    c,k=task
    w=intervene(j.intent(c,B),k)
    x,m=engine.replay(c,w,guard=False,minute=True)
    baseline=load(fp(prior.raw,c,B))
    for f,n in [('nav',start+1),('cal',days[start]+1),('core',start-cut),('order',start-cut),('goal',start-cut),('book',start-cut)]:
        np.testing.assert_array_equal(x[f][:n],baseline[f][:n],err_msg=f)
    if k==key(15):
        for f,q in baseline.items():np.testing.assert_array_equal(x[f],q,err_msg=f)
        for f,q in load(fp(prior.raw,c,B,'normal-mm')).items():np.testing.assert_array_equal(m[f],q)
    if k=='exHYPE':assert not x['goal'][:,3].any()
    j.checks.invariant(x)
    _,risk,heavy=j.checks.stress(x,m)
    x['pressure13']=risk;x['pressure15']=heavy;x['request']=w
    storex(books,c,k,x,m)
    print(c,k,'ok',flush=True)
def run():
    initial()
    if sealed(books):return
    freeze(books,[design,prior.raw,archive.coverage],dict(execution='固定规模75000 U。名义改变后重算三仓和在途，逐日订单模拟。提现、委托和真实账户均未触及。'))
    try:
        with ProcessPoolExecutor(int(os.environ.get('MTW_N','4')))as pool:
            list(pool.map(run_job,[(c,k)for k in [key(15),key(7),'exHYPE','even',*[v for v in cases if v not in [key(15),key(7),'exHYPE','even']]]for c in costs]))
        end(books,paths=len(cases)*2)
    except Exception:fail(books);raise
if __name__=='__main__':run()