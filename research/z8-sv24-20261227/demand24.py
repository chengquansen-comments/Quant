"""SV24. Observable refill persistence on the SV23 shared-quantity ledger."""
from pathlib import Path
import sys
H24=Path(__file__).resolve().parent
P23=H24.with_name('z8-sv23-20261227')
sys.path.insert(0,str(P23))
import share23 as prev23
from share23 import *
from textwrap import dedent
ROOT=R/'z8-sv24_20261227'
single=ROOT/'inside';combo=ROOT/'portfolio'
def tag(n):return version(24,n)
K=tag('persist');A=tag('wait');L=tag('depth');T=tag('stage')
S=tag('quarter');C=prev23.K
near=[tag(n)for n in ('ratio125','ratio175','three','small','large')]
# eligibility, threshold in multiples of native tolerance, consecutive closes, SV23 size factor
params={B:('off',1,1,1),C:('all',1,1,1),
 K:('either',1.5,2,1),A:('count',1.5,2,1),L:('ratio',1.5,2,1),T:('stage',1.5,2,1),S:('all',1,1,.25),
 near[0]:('either',1.25,2,1),near[1]:('either',1.75,2,1),near[2]:('either',1.5,3,1),
 near[3]:('either',1.5,2,.75),near[4]:('either',1.5,2,1.25)}
rules={k:(int(k!=B),10,1.)for k in params}
keys=list(params);family=list(dict.fromkeys(keys+prev23.family))
mains=[K,A,L,T]
def protocol():
    refs={q.name:hashes(q)for q in [prev23.single,prev23.combo]}
    assert refs==dict(inside='1c516761b1633ae17d121205aaf13c98eb9cead3777b70332de00af2849871fe',
                      portfolio='ef6c6df87e30e400e1b47a8e45f7fe5d2814eab4d68f2626ad53e84d39d2d366')
    prev=load(prev23.single/'protocol.json')
    files=[Path(__file__),H24/'trial24.py',H24/'support24.py',P23/'share23.py',P23/'episodes.csv',LAST/'orders.csv',LAST/'opportunities.json',Path(g.__file__),Path(mm.__file__),Path(a.__file__)]
    return dict(strategy_id='Z8.SV24',strategy_version='0.1.0',baseline=B,variants=params,controls=[B,V,C,S],
        capital=1.,windows=prev['windows'],costs=prev['costs'],
        data_visibility=dict(previous='9b6278c6782129bd6d39bf81d555d53a081dbe6f',parents=refs,source={q.name:digest(q)for q in files},upstream=prev['data_visibility']['upstream']),
        parameters=dict(primary=K,secondary=A,sequence=mains,family=family,neighbors=near,cases=cases,events=events,
          premise='水生木。储备只在当前恢复需求更可能维持到周首时提前动用。比较连续资格、缺口深度、任一满足和弱时缩小首步。若授权更准却错失太多有效补仓、造成回吐或三仓没有稳定净收益则拒绝。',
          support='主压SV12同档暂缓352/351个内部模块日、各214日。旧版64/65笔提前申请，只有9笔前一收盘也有可执行的非周首缺口，间隔21期仅5组，连续3次仅1笔。深度达到1.25、1.5、2倍，主成本48/39/21笔，压力49/40/21。采用有两边样本的1.5，避免用收益寻优。旧样本已见。',
          diagnostic='以SV12全部同档周首前暂缓补差为母体，逐腿每周第一笔、全日、原SV23首次试单含未成分别核对。后1/2/3期内是否连续有缺口，直至下周首的原申请与股数增加、断后恢复、风险与容差消失分列。周首资格以同工具同档无未平原普通增持为准。标签仅评价，计算漏放、误放、提前量、按周等权、逐年、截至当时已有标签按原时间预测的Brier分数。按剩余时距分层控制临近周首影响。末端不足窗口不补零。',
          gate='原SV23动作与权限不变。普通同档增持已过原容差，但受周首时钟暂缓，当前缺口绝对股数除以容差股数。可比的连续收盘每次都需同工具同档、无余单且原本暂缓，否则清零。wait连续两期，depth至少1.5倍，persist任一满足。stage强时正常、弱时仅四分之一，后续与SV23共用周首额度。quarter统一四分之一。邻域深度1.25/1.75、连续三期、最终量75%/125%且守原硬上限。'),
        execution=prev['execution']+' lag/lag2同时滞后新增需求判断和市场证据，始终服从当日风控、额度和原日级许可。只改变非周首试单，周首共享量规则和SV12外层资金计划不变。',
        scoring='主版SV24-persist对SV12、SV23、J01。4项双成本、滞后、成交、单尺、13组撤回。主版另做逐年、按独立仓前三跨成本撤回、邻域、扩展和滚动504期，每126期重选，631期后才切换。累计族以双成本较低Calmar，计入已验证的SV23全族。PBO 6/8块较差≤20%，DSR≥95%，126/252期胜率≥60%，最大及前三正段≤30/60%，邻域≥70%，去最强、等名义、延迟、净复利和Calmar双成本改善，无独立前瞻不晋级。')

def screen(key,run,depth):
    method,cut,days,scale=params[key]
    stable=run>=days
    large=depth>=cut
    if method=='all':return scale
    if method=='off':return 0.
    if method=='count':return float(stable)
    if method=='ratio':return float(large)
    if stable or large:return scale
    return .25 if method=='stage'else 0.

# Use the prior account and execution adapters unchanged. Bind only the decision callback.
def new_long():
    src=dedent(inspect.getsource(Shared.long))
    def replace(old,new):
        nonlocal src
        assert src.count(old)==1,old
        src=src.replace(old,new)
    replace("        regular=bool(order", """        # Completed-close observations only. No weekly labels are passed here.
        obs=s.setdefault('obs',{})
        day_request=None
        if same and not first and not residual and not order and gap>0:
            day_request=eng.v5.limit.long_leg.retry(*args)
        qualifies=bool(eligible(day_request,qty,asset,residual,d,targets,bundle) and day_request[1]*qty>0)
        prior=obs.get(t-1,(0,0.,None))
        streak=(1+(prior[0]if prior[2]==asset else 0))if qualifies else 0
        obs[t]=(streak,gap/threshold if qualifies and threshold>0 else 0.,asset)
        regular=bool(order""")
    replace("        full=eng.v5.limit.long_leg.retry(*args)","        full=day_request")
    replace("        if mode==2:units=min(units,.5*max(0.,gap-threshold))","""        run,depth,_=obs.get(j,(0,0.,None))
        factor=screen(k,run,depth)
        offered=units
        units=min(units*factor,.25*m['units']*(.5 if repeat else 1.),gap)
        self.probes.append(dict(key=k,signal=d,day=day,leg=leg,asset=asset,age=age,repeat=repeat,
            depth=depth,streak=run,seen=gap/threshold if threshold else 0.,today=streak,base=offered,factor=factor,planned=units))
        if units<=1.e-12:return order""")
    env=dict(Shared.long.__globals__,screen=screen,rules=rules)
    exec(compile(src,'<SV24 visible persistence>','exec'),env)
    return env['long']
class Persistent(Shared):
    def __init__(self,*args):
        super().__init__(*args)
        self.probes=[]
    long=new_long()
