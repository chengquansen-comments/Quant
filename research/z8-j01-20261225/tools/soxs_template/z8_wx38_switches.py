"""WX38: paired switches on the read-only J01 ledger. Never submit orders."""
import sys
sys.setrecursionlimit(max(5000,sys.getrecursionlimit()))
from . import z8_wx35_measure as duty,z8_wx33_budget as funds,z8_wx24_run as old,z8_wx06_water as quote,z8_j54_run as entry,z8_wx36_coverage as last,z2_robustness as rb
from .z8_wx01_ledger import R,np,Path,verified,digest,read_json,registration,folder,study,freeze,finish,store,rowsave,data,cat,canonical,atomic_write,cost,j1,size,spans
from types import SimpleNamespace
from functools import lru_cache
from itertools import product
from datetime import date
d=old.d
def dest(s):return R/('z8-'+s+'_20261227')
A=dest('wx38-factorial');B=dest('wx38-effects');C=dest('wx39-cycle');E=dest('wx39-review')
names=['water','wood','fire','earth','metal'];cn='水木火土金'
def label(k):return ''.join(n for i,n in enumerate('WBFTE')if k&(1<<i))or 'J'
singles=[0,1,2,4,8,16]
refs={0:j1,1:quote.ids['D25'],2:entry.primary[1],4:old.V,8:funds.ids['T'],16:old.D}
trials={label(k):refs.get(k,'Z8.WX38-'+label(k)+'@1.0.0')for k in range(32)}
cases=['normal','delay','half','stuck']
def config():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    return dict(strategy_id='Z8.WX38-switches',strategy_version='1.0.0',baseline=j1,controls=list(refs.values()),variants=trials,capital=size,costs=d.du.u.COST,windows=['2021-10-06','2025-09-05','2026-12-10'],
      data_visibility=dict(source={p.name:verified(p)for p in [last.last37,folder,study,funds.B,quote.out,old.P,entry.runpath,d.inp,old.v.inp]},code={Path(t.__file__).name:digest(Path(t.__file__))for t in [funds,quote,d,entry,old,old.d.simulator30,duty]},script=digest(Path(__file__))),
      parameters=dict(primary=names,cases=cases,events=old.blocks,
       question='原五项不保证独立，用五个可操作机制的开关实验测实际净增量、跨职责成本和交互。不得将一种机制解释为整个五行的因果定律。每项先验职责若未改善，不把对其他指标的影响解读为相生相克。',
       factors='W水为WX06 D25换仓卖价靠近25%，B为J49跌后限制新增，木方向在分析时取关闭B相对开启B。F火为JV04-up100完整配置，T土为WX34全面利润保护，E金为JD03加密多周期防守。四币统一。五个开关共32种，主压正常全跑。J与单项及全部开启再测延迟、半量、换仓阻塞。每一组合均从原始状态开始连续成交，先算未缩放的原授权，先核旧仓及第三仓预留。加密三个上限取严，不重复相乘；V7只用T的比例并核缩放费用。T由候选自身全组合已结算利润决定，JV04开启后用更新的份额。固定版本，不优化参数。',
       metrics='WX35口径，两版本同日同类卖出请求用较小名义配平。木火为外部修复和扩张日后一期相对净对数收益均值，土为日历回撤均方根下降，金为最差5%收益期损失减少。每个开关在其他四项的16种固定背景内配对，等权平均并报正负次数。两两交互取同一其他三项背景下的四格差，平均8种背景。水单列成交率差，另以所有四格共同请求加权。木按放开新增为正。完整组合净增、峰值压力与水下回撤另列。',
       cycle='WX39以历史时钟mix21为主，5/21与42/126为反证。权益阶段分解用修复、扩张、转弱、收缩四个可见状态，不用未来结局。各段独立数支持分别为无HYPE 17/41/41/16次，有HYPE 11/12/12/12次。按连续日期成组，去掉前三贡献、分年度、非重叠外推及两档成本。既有目标为净收益不降、风险不恶化，不能凭历史排名推断个人风险偏好。'),
      execution='纽约共同日线决策、加密已完成UTC20，08时起原345执行模拟，分钟只判成交。7.5万固定执行尺度、净收益复合，第三仓开盘、V7日损益代理。无实盘或新增前瞻。',
      scoring='两段两成本主责方向一致、控制敞口和阶段后仍有效、风险代价可接受才建议继续。检验五项主责和相邻两种关系，成组推断并校正多重检验。完整保留失败。组合试验用于诊断，不按获利排序晋级。')
@lru_cache(None)
def inputs(c):
    a=old.arrays(c)
    gap=np.r_[entry.masks(c)[entry.primary[1]][:,5],0.]
    return a,gap
def replay(c,mask,s='normal'):
    a,gap=inputs(c);src=a['V'if mask&4 else 'J'];lim=a['VD'if mask&4 else 'D']['lim'][:,0]
    if not mask&16:lim=np.ones_like(lim)
    if not mask&2:gap=np.zeros_like(gap)
    control=funds.Savings(c,['T'if mask&8 else 'J']*1301,s)
    control.share=src['share']
    class Status:
        def record(self,i,total,part):control.record(i,total,part)
        def step(self,i,total,carry,reserve,common):
            t=max(0,i-int(s=='delay'));original=common[:4].copy()
            k=control.step(i,total,carry,reserve,common)
            held=np.maximum(0,carry[:4])/(total-reserve)
            common[:4]=np.minimum(np.minimum(common[:4],original*lim[t]),original-(original-held).clip(min=0)*gap[t])
            assert min(common[:4])>=-1.e-10 and np.all(common[:4]<=original+1.e-10)
            return k
    state=Status()
    def bind():
        code=d.prior44.bind_engine()
        assert code.count('r=mult[at];fv=')==1
        return code.replace('r=mult[at];fv=',"""unscaled=common[:4].copy()
            r=control38.step(i,total,carry,reserve,common)
            prior_sol=np.where(unscaled>common[:4]+1.e-12,unscaled*(total-reserve),prior_sol)
            fv=""").replace('alloc.observe=original.observe',"""def observe(i,total,end,part):
            control38.record(i,total,part)
            original.observe(i,total,end,part)
        alloc.observe=observe""")
    def move(i,j,limit,opening,tick,first,flat,rotate):
        return quote.shift(limit,opening,tick,25)if rotate else limit
    def sim(amt,fix):return d.locally(quote.custom(amt,fix),wxquote=move)
    oldsim=d.simulator30
    engine=SimpleNamespace(**(vars(oldsim)|dict(simulator=sim)))if mask&1 else oldsim
    env=SimpleNamespace(**(vars(d.guard24)|dict(control38=state)))
    fn=d.locally(d.engine,arrays=lambda _: {n:v[None]for n,v in src.items()},allkeys=[j1],attr=[],guard24=env,prior44=SimpleNamespace(bind_engine=bind),simulator30=engine)
    y=fn(c,j1,s);book=quote.observe(y,c)
    np.testing.assert_allclose(y.nav/size,control.nav,atol=1.e-9)
    return {k:book[k]for k in ['nav','cal','book','order','flow','inv']}
def run():
    A.mkdir(exist_ok=True);freeze(A,config());print('sealed',flush=True)
    d.boot(d.state());ix={(q['cost'],q['key']):int(q['i'])for q in data(folder,'index')}
    with np.load(folder/'detail.npz')as f:ref={k:f[k]for k in ('nav','cal')}
    index=[]
    for case in cases:
        for c in cost:
            for mask in (singles+[i for i in range(32)if i not in singles] if case=='normal'else singles+[31]):
                b=replay(c,mask,case)
                if case=='normal'and mask in singles:
                    if mask in [1,8]:
                        path=(quote.out/'parts'/(c+'-D25-normal.npz')if mask==1 else funds.B/(c+'-normal-T.npz'))
                        if mask==1:assert digest(path)==next(r['sha256']for r in data(quote.out,'index')if r['file']==path.name)
                        with np.load(path)as f:
                            for key in ('nav','cal'):np.testing.assert_allclose(f[key],b[key],rtol=1.e-10)
                    else:
                        for key in ('nav','cal'):np.testing.assert_allclose(ref[key][ix[c,refs[mask]]],b[key],rtol=1.e-10)
                if mask==0:
                    for key in ('nav','cal','book'):np.testing.assert_allclose(b[key],funds.core.load(c,'J',case)[key],atol=1.e-9)
                name=f'{c}-{case}-{mask}.npz';store(A/name,**b);index.append(dict(cost=c,case=case,mask=mask,key=label(mask),file=name,sha=digest(A/name)))
                if mask in singles or mask%8==7:print(case,c,mask,flush=True)
    rowsave(A,'index.csv',index);finish(A,dict(paths=len(index),forward=0,orders=False));print(verified(A))
if __name__=='__main__':run()
