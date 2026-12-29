"""Frozen May-window integration: configurations and evidence validation."""
import sys, json, math, csv, inspect, time, traceback, hashlib
from pathlib import Path
from functools import lru_cache
from types import SimpleNamespace as NS
from itertools import permutations, combinations
import numpy as np
sys.setrecursionlimit(max(6000,sys.getrecursionlimit()))
from . import z8_rt02_trial as rt, z8_jms100_audit as j, z8_jms100_daily as api
from . import z8_jms86_core as tilt, z8_r10_book_r1 as book, z8_r10_run_r1 as ten
from . import z8_window as window,z2_robustness as rb,z8_jlc60r_official as reg,z8_jlr96_official as old
from .z6_k84_r3 import freeze,finish,verify,digest,store,read_json,atomic_write,writer
from .backtest_catalog import catalog_lock
from .z8_jyp06_replay import compare
m=rt.m
ROOT=reg.R
HOME=ROOT/'z8-mx01-20_20261229'
SV=ROOT/'z8-sv43-r_20261229'
RC=ROOT/'z8-jms106-107_20261229/07-relClip'
D=HOME/'01-design'
U=HOME/'02-inputs'
P=HOME/'03-replay'
G=HOME/'04-controls'
A=HOME/'05-audit'
COST=('main','stress')
N=1409
CUT=109
LAUNCH=1091
S=75000.
dates=j.calendar[j.start:]
assert len(dates)==N+1 and window.first_close(j.calendar)==dates[0]=='2021-05-03'
assert [dates[i] for i in (CUT,LAUNCH,N)]==['2021-10-06','2025-09-05','2026-12-10']
days=(np.array(dates,dtype='datetime64[D]')-np.datetime64(dates[0])).astype(int)
spans=dict(full=(0,N),pre=(0,LAUNCH),post=(LAUNCH,N),proxy=(0,CUT),original=(CUT,N),dual=(CUT,LAUNCH))
blocks=[[0,CUT]]+[[l+CUT,h+CUT] for l,h in j.blocks]
spec={
 'R':('base','cool','daily'),'B':('JLR','exact','boost'),
 '01':('clip','cool','daily'),'02':('base','live','daily'),'03':('base','cool','14'),
 '04':('clip','live','daily'),'05':('clip','cool','14'),'06':('base','live','14'),
 '07':('clip','live','14'),'08':('sma','live','14'),'09':('clip','shared','14'),
 '10':('clip','live','price'),'11':('wide','live','14'),'12':('own','live','14'),
 '13':('126','live','14'),'14':('154','live','14'),'15':('clip','live','21'),'16':('clip','live','42'),
 '17':('clip','live','before'),'18':('clip','live','after'),'19':('reset','live','14'),
 '20':('clip','shared','price')}
ids={k:('Z8.MX'+k+'@0.1.0')for k in spec}
ids.update(R='Z8.R10-R@0.1.0',B='Z8.R10-B@0.1.1')
explain=dict(base='原R加密',JLR='原JLR96',clip='JMS103-relClip',sma='JMS94-sma-91',wide='JMS103从双币期统一启用',own='JMS103双币倾斜用自身审批前持仓状态',
    reset='还原2026-05-18至27日的双均线转熊开关',cool='R原半导体，SV47等价',live='SV44-live',shared='SV44-shared',exact='JLR96半导体',
    daily='原126日评分，RT01等价',boost='原JLR96强度',price='RT02-105',before='RT03-14中间点提前一天',after='RT03-14中间点延后一天')
explain.update({'14':'RT03-14','21':'RT03-21','42':'RT03-42','126':'JMS105-relClip126','154':'JMS105-relClip154'})
near=['13','14','15','16','17','18']
contest=['R','B','01','02','03','04','05','06','07','08','09','10','11','12','20']
focus=['07','05','11']
cases=['single','half','half3','stuck','exOil','native']
anchor={'R':reg,'B':old}
def rec(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def srcs():
    return [j.I,j.P,j.L,j.Z,j.A,j.v.I,j.v.M,RC,RC.parent/'01-design',rt.out,rt.root/'sensitivity',rt.root/'equivalent',
            SV/'inside2',SV/'combo',SV/'check',SV/'same47',m.j.panel.out,ten.RUN,ten.OUT,book.V,ROOT/'z8-r10-audit_20261229',ROOT/'z8-window-may_20261229']
def controls(path):
    inputs={p.relative_to(ROOT).as_posix():verify(p)for p in srcs()}
    fixed={'z8-jms100-104_20261229/04-audit':'1142ebfaacd70b5e5f3da8dc2b6c6da9566559df9400fd1587a19c0d5cf5dacf',
      'z8-jms106-107_20261229/07-relClip':'fe22b48c65d0cdd893b69863a23f5151404ea7b065f98cd14dbe29694b279e4d',
      'z8-rt01-06_20261229/trial':'64aa3e709ad8555f6610d796f1ccb9fbee264e2abd674c44169a1763b9e328d2',
      'z8-sv43-r_20261229/check':'fc53d81f7f11d31846b26e44498b77a87625f386d0d49020ebed7ef275541e71',
      'z8-window-may_20261229':'4108da88d926f1c905e03261c4d37ec127b3e867af7ef34220b3ae4a4c2d7f25'}
    for k,h in fixed.items():assert inputs[k]==h,k
    reg.identity();old.identity()
    assert len(rec(SV/'same47/same.csv'))==14 and all(int(t['errors'])==0 for t in rec(SV/'same47/same.csv'))
    assert read_json(RC.parent/'01-design/results.json')['results']['groups'][1][0]=='2026-05-18'
    for p in (j.I,j.P,j.A,rt.out):
        for file,h in read_json(p/'protocol.json')['data_visibility']['code'].items():
            assert digest(Path(__file__).with_name(file))==h
    return inputs
def seal(p,tag,details,parents=()):
    p.mkdir(exist_ok=True,parents=True)
    if p==D:inputs=controls(p)
    else:inputs={q.relative_to(ROOT).as_posix():verify(q)for q in [D,*parents]}
    src={x.name:digest(x) for x in sorted(Path(__file__).parent.glob('z8_mx_*.py'))}
    for mod in [j,rt,rt.earlier,api,tilt,book,rb,window,rt.motor,rt.motor.base7]:
        f=Path(mod.__file__);src[f.name]=digest(f)
    freeze(p,dict(strategy_id='Z8.MX-'+tag,strategy_version='0.1.0',baseline=old.ID,controls=[reg.ID,ids['R'],ids['B']],variants=ids,
        windows={k:[dates[l],dates[h],h-l]for k,(l,h)in spans.items()},capital=75000,costs=dict(main=.001,stress=.003),
        data_visibility=dict(inputs=inputs,code=src,clock=window.VERSION,original_end=dates[-1]),
        execution='沿用原日级 UTC20 加纽约常规共同收盘及短市原截止。早109期现货08:00、V7与第三仓次开代理，2021-10-06按名义差计费接原1300期。固定7.5万U执行，净收益指数复利。后段保留资金费、345模拟、原上游份额，仓龄、在途、未平和审批逐期计算。分钟不产生决策。全为已见历史。',
        parameters=dict(modules=spec,legend=explain,primary='07',controls=focus,neighbors=near,cases=cases,events=blocks,
         subject='在R审批内将加密相对弱势折扣、半导体当日弱势、第三仓隔14期观测合并。假设趋势修复时的误减减少，若收益仅靠单年、放大或延迟失效即否定。R和JLR96均为强基准。SV47、RT01实现等价不另计票。',
         pre='主项复现原103准入时钟。入篮前双币按同半导体与第三仓的R参考审批计算十日上行波动倾斜，独立重算实际库存。三币后40日预算、20日相对分位、截断首配。11对双币也用对称核，12去掉外部双币参考。开放准入沿用原历史篮子，未上市与未获准者不影响预算，BTC周期与轮换独立。',
         tests='01至07全因子。08至12和20作机制对照，13至18邻域，19指定反证。全部常规双成本。07、05、11与两基准比。统一逐段等名义缩放，07另缩减高名义一侧真实重放，容差0.001，至多4轮。对07做实际最佳和前三正段撤回；若其他候选排首则追加同一检验。冲击在可复现1300期或原生94期分别比较。历史相关试验族单列。',
         details=details),scoring='主压较低共同收盘Calmar。z2-robustness@1.0.0。两成本严格优于对照，126/252首尾各60%，最大与前三贡献30%/60%，邻域70%，去最佳、延迟、等敞口双正；PBO6/8和DSR，504期起每126期隔离1期滚动及扩展。独立前瞻为0，不得晋升。'))
def fail(p,e):
    if (p/'protocol.json').exists()and not any((p/f).exists()for f in ['results.json','failed_run.json']):
        writer.write_frozen(p/'failed_run.json',dict(error=traceback.format_exc()[-1200:],protocol_sha256=digest(p/'protocol.json')))
def sealend(p,**kw):
    finish(p,dict(qualified=False,orders=False,forward=0,**kw))
    print(p.name,verify(p),flush=True)
def checkcodes(p):
    for f,h in read_json(p/'protocol.json')['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==h,f
    return verify(p)
def design():
    seal(D,'design','优先候选为指定三个原研究版本，禁止按本轮回报重选参数。')
    writer.write_frozen(D/'config.json',dict(spec=spec,ids=ids,legend=explain,blocks=blocks,selection=contest,anchors=[old.ID,reg.ID]))
    sealend(D)
if __name__=='__main__':
    try:design()
    except Exception as e:fail(D,e);raise
