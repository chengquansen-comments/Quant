"""Z3.78: continue the original three-leg model without a fourth-leg migration."""
from . import z3_factorial77 as f,z2_bottom_entry_through_latest as src
from .z3_factorial77 import x,read_json,ROOT,digest,BASE,HYPE,SEED,OFF,TEN,FULL,s,g,d,qa,old,z,catalog_lock
from .z3_ledger_signals import layer
from tools.market import jm8_v11 as jm
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import json
RUN=ROOT/'z3-basket-78_20261220'
CAPS=[0,5,10,15,20,30,40,50,60]
MAIN=[0,10,20,60]
def idof(h,v):
    if h:return BASE if v<0 else OFF if v==60 else f.marg.key(73,v)
    return 'Z3.78-three@0.1.0' if v<0 else f'Z3.79-three-{v}@0.1.0'
def ns(obj,**kw):return SimpleNamespace(**(vars(obj)|kw))
bind=src.rebind
def freeze():
    RUN.mkdir(exist_ok=True)
    if (RUN/'protocol.json').exists():return
    snap=src.inputs.SNAP
    days=read_json(f.RUN/'ledger.json')['dates'];start=days.index(HYPE)
    evidence={u.name:z.pool.shared.old.verified(u) for u in (src.RUN,f.RUN,s.RUN,s.shared.SOURCE,f.marg.RUN)}
    paths=[Path(__file__),Path(__file__).with_name('z3_basket78_build.py'),Path(src.__file__),Path(s.__file__),Path(f.__file__),snap/'state.json',snap/'replay_diagnostic.py',src.RUN/'v7_extension.json',src.RUN/'hype_extension.json',x.b.D.RESEARCH.P.RUN/'anchor_marks.json',g.TIERS,f.qa.src.align.SIGNAL]
    paths.extend(snap/(k+'.json') for k in read_json(snap/'state.json')['stage_manifest'])
    protocol=dict(strategy_id='z3-basket-78',strategy_version='0.1.0',baseline=FULL,controls=[BASE,TEN,OFF],
      variants={idof(h,v):[h,v] for h in [True,False] for v in [-1,*CAPS]},capital=SEED,costs=x.Z1.FEES,
      windows=[days[0],HYPE,days[-1]],parameters=dict(support='含HYPE段318期，原20上行232期3段、下行86期3段，不按稀疏分组选参。保留每日5点步进和原两层保险。',main=MAIN,
      events=read_json(f.RUN/'protocol.json')['parameters']['events'],neighbors={0:[5,10],10:[5,15],20:[15,30],60:[40,50]}),
      scoring='Z3.78延续入篮前JM8三腿与正式四腿做同日对照。Z3.79比较两篮子的正向预算上限。以同篮子0为对照，累计对数差、逐日回撤及共同Calmar，跨篮子差中差。预热126后首尾126/252，504扩展训练126重选，双成本较低Calmar，累计族6/8块PBO、DSR，等名义、延迟、最佳段撤销。含HYPE段窗口不足，仅历史诊断。全程连账；旧阶段和前318期另列。',
      execution='2025-09-05纽约共同收盘首次可执行HYPE目标。三腿不切换底层模型，沿用原JM8权重，ETH SOL广度、周线及日线修复、252日资金比例、风险和趋势重算。Z3.62.2复利，北京08被动，日线定点，分钟估成交，V7冻结日收益代理。无自动晋升。',
      data_visibility=dict(previous=evidence,inputs={u.relative_to(x.Z1.REPO).as_posix():digest(u) for u in paths}))
    jm.write_frozen(RUN/'protocol.json',protocol)

def inputs():
    model=jm.source_tool()
    groups=list(bind(model.old.load_jm8,SNAP=src.inputs.SNAP,STOP=x.r.closes(src.LAST))())
    env=groups[0][0];pre=x.PH.pre
    market=env['hourly']
    assert set(market)==set(pre.SYMBOLS)
    assert all(v[-1][0]+src.HOUR==src.inputs.END for v in market.values())
    for c in pre.SYMBOLS:assert market[c][0][0]==x.r.closes(pre.OPEN)
    prices={sym:{day:px for day,px,*_ in env['daily'][sym]} for sym in pre.SYMBOLS[1:]}
    prices[pre.BTC]={day.isoformat():v for day,_,v,*_ in env['tape']}
    return groups,env,market,prices

def signals(c,slip,env,market,prices):
    p=x.pressure
    pre=p.GOAL.pre
    jm8=pre.jm8
    book,_=env['engine'](market,env['plan'],slip,parent_targets=env['parent'],**env['opts'])
    assert book['status']=='complete'
    cap=jm8.ratio.tail.build_targets(env['raw'],env['measures'],book['ledger'],env['tail'])
    extended=jm8.ratio.early.overlay(jm8.ratio.apply_absolute_caps(env['plan'],env['raw'],cap),env['rsi'])
    frozen=read_json(jm8.EVIDENCE/'targets.json')['full'][c]
    raw=frozen|{k:w for k,w in extended.items() if k>max(frozen)}
    assert max(raw)==src.LAST
    early=pre.indicators(prices)
    accepted={day:r['early'] for day,r in early.items()}
    flag={day:{'both':q['peak'] and accepted[day]} for day,q in early.items()}
    pressure={day:q['pressure'] for day,q in early.items()}
    score=p.probe.peak.study.readings(prices)[15,False]
    states=env['states']
    plan=p.GOAL.plan_for(raw,flag,pressure,states,{},p.GOAL.CASES[p.probe.peak.study.ANCHOR])
    priority=p.probe.peak.study.targets_for((plan,{}),(raw,{}),score,1.)
    recovered=p.probe.adapt(priority,states,p.probe.flags_for(env['tape']),p.probe.CASES[p.weighted.REFERENCE])
    rebound=bind(p.rebound_flags,SEAM=src.LAST)(prices)
    result,_=p.targets((raw,{}),priority,recovered,early,score,states,accepted,pressure,rebound,p.CASES[x.PARENT])
    goals=result[0]
    archive=read_json(g.p.INPUT/f'{c}.json')
    for day,w in archive.items():
        if day>x.SEAM:continue
        np.testing.assert_allclose([goals[day].get(j,0) for j in s.CRYPTO],[w.get(j,0) for j in s.CRYPTO],atol=1e-11,rtol=0,err_msg=day)
    return goals

def hourly(env,market,goals,c,slip):
    ph=x.PH
    archive=read_json(ph.pre.RUN/'ledger.json')
    archived=read_json(x.Z1.MARKS)['jm8']
    off=(x.r.closes(ph.OUTER_START)-archive['first_hour'])//src.HOUR
    scale=archived[c][ph.OUTER_START][0]/archive['costs'][c][ph.pre.BASE]['nav'][off]
    book,audit=env['engine'](market,goals,slip,parent_targets=env['parent'],audit_start=ph.CRYPTO_START-src.HOUR,audit_stop=src.inputs.END,**env['opts'])
    assert book['status']=='complete' and not audit['alerts']
    points={r['timestamp']+src.HOUR:r['closing'] for r in audit['audit']}
    points.update({x.r.closes(r['date']):r for r in book['ledger'] if x.r.closes(r['date'])>=ph.CRYPTO_START})
    return [(points[t]['nav']*scale,points[t]['gross_leverage']) for t in range(ph.CRYPTO_START,src.inputs.END+src.HOUR,src.HOUR)]

def outer(c,prices,tape):
    r=x.r
    assets={k:{d:(p,0.) for d,p in m.items()} for k,m in prices.items()}
    prior=ns(r.prior,ALTS=r.prior.ALTS[:2],alt_names=lambda day:r.prior.ALTS[:2])
    context=ns(r.w.context,market_history=bind(r.w.context.market_history,prior=prior))
    daily=ns(r.m.daily,daily_checks=bind(r.m.daily.daily_checks,prior=prior))
    obj=ns(r,prior=prior,w=ns(r.w,context=context),m=ns(r.m,daily=daily))
    days=r.days_between(r.FIRST,src.LAST)
    basket,checks,levels=bind(src.setup_week,x=ns(x,r=obj))(assets,days)
    bread=ns(r.breadth,filter_targets=bind(r.breadth.filter_targets,CLOCK=ns(r.breadth.CLOCK,SEAM=src.LAST)))
    make=bind(r.fixed_pair,LAST=src.LAST,OLD_LAST=x.SEAM,prior=prior,breadth=bread)
    anchor=read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors'][c]
    snapshot=read_json(x.b.RUN/'ledger.json')
    clocks=x.PH.F.schedule(min(snapshot['clocks']),src.LAST)
    sessions=sorted(clocks)
    raw=anchor|dict(crypto_hour=tape)
    v7=read_json(src.RUN/'v7_extension.json')['books'][c]
    pair=make(c,raw,sessions,clocks,v7,assets,{day:v for day,v in raw['v7_existing'].items() if day<=x.SEAM})
    cash={f['timestamp']:f['target'] for f in pair['crypto_orders']}
    week=x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
    def at(t):return tape[(t-x.PH.CRYPTO_START)//src.HOUR]
    marks={r.closes(day):at(r.closes(day)) for day in days}
    marks.update({t:at(t) if t>=x.PH.CRYPTO_START else raw['crypto'][day] for day,(_,t) in clocks.items()})
    first,a=layer(marks,cash,x.Z1.FEES[c])
    second,b=layer(first,week,x.Z1.FEES[c])
    M=np.array([[second[clocks[day][1]],pair['semi'][day]] for day in sessions])
    ref=read_json(s.shared.SOURCE/'ledger.json')[c]
    seam=sessions.index(x.SEAM)
    np.testing.assert_allclose(M[:seam+1],ref['marks'][:seam+1],rtol=1e-9)
    px=M[:,:,0];start=sessions.index(snapshot['portfolio_start'])
    base=s.shared.engine.outer(sessions,px,M[:,:,1],x.Z1.RULE,start=start,vol=s.shared.old.ramp.parent.prev.targets(px)['vol252'],fee_rate=x.Z1.FEES[c],seed=x.Z1.SEED,detail=True)
    return dict(dates=sessions[start:],sessions=sessions,marks=M.tolist(),base=base['nav'].tolist(),trades=base['trades']),{day:a[r.closes(day)]*b[r.closes(day)] for day in days}

def run(produce):
    freeze()
    groups,env,market,prices=inputs()
    for _,c,slip,_ in groups:
        goals=signals(c,slip,env,market,prices)
        print(c,'goals verified',flush=True)
        tape=hourly(env,market,goals,c,slip)
        book,scale=outer(c,prices,tape)
        print(c,'outer',book['trades'],flush=True)
        produce(c,slip,env,market,goals,book,scale)

