"""MS41: audit the frozen paired paths before testing a shared incremental ceiling."""
from . import z8_msr_explain as prior,z8_msr_base as base,z8_msr_run_r1 as run0,z8_msr_check_r1 as chk
from . import z8_msr_transfer as transfer
from .z8_msr_explain import (guard,np,Path,sys,json,inspect,hashlib,math,lru_cache,time,NS,eng,rt,proxy,ms,a,z,h,m,j,rb,days,dates,blocks,COST,N,CUT,LAUNCH,ROOT,spans,S,tab,rec,writer,freeze,read_json,digest,verify,atomic_write,finish,fail,ProcessPoolExecutor,pressure28,scenes,check0)
from dataclasses import dataclass,asdict
from .z8_msr_logic import Rule
H=ROOT/'z8-ms41-50_20261229'
D=H/'01-map';P=H/'02-full';E=H/'03-fill';U=H/'04-challenge';A=H/'05-audit'
CAT=ROOT.parent/'backtest_catalog'/H.name
refs=['D','29','R','JLR96']
ids=prior.baseline|{'29':run0.names['29']}
def lock(p,tag,parents,detail,versions=None):
    p.mkdir(exist_ok=True,parents=True)
    src={q.name:digest(q)for q in sorted(Path(__file__).parent.glob('z8_msu_*.py'))}
    src.update({Path(q.__file__).name:digest(Path(q.__file__)) for q in [prior,base,run0,chk,rt.motor,rt.motor.base7,guard,rb,proxy,eng]})
    freeze(p,dict(strategy_id='Z8.MS'+tag,strategy_version='1.0.0',baseline=ids['D'],controls=ids,variants=versions or ids,capital=S,costs=dict(main=.001,stress=.003),
        windows={q:[dates[l],dates[r],r-l]for q,(l,r)in spans.items()},
        parameters=detail,data_visibility=dict(code=src,parent={q.relative_to(ROOT).as_posix():verify(q) for q in parents},clock='z8-window@1.0.0 原纽约日线与UTC20，短市照原时钟。只读已知仓位、在途和完成的日级信号，下一时段结算。'),
        execution='固定75000 U，指数复合。109期代理，2021-10-06按原差额衔接，后1300期原分钟成交、资金费、第三仓次开代理。严禁实盘和调参。',
        scoring='较低双成本共同收盘Calmar优先，日历回撤及深度次数时间分列。z2-robustness@1.0.0 已见历史。无自动晋升。'))
def done(p,**kw):
    finish(p,dict(orders=False,forward=0,promotion=False,**kw));print(p.name,verify(p),flush=True)
def valid(p):return base.validate(p)
def calc(w,t,s=1.3):return guard.pressures(w*np.sign(-guard.g.SEVERE),t,s,.45,.15)
@lru_cache(14)
def raw(k,c,s='normal'):
    if k=='D':return base.nominal(c,s)
    if k=='29':return eng.load(prior.P/f'late-{c}-29.npz'if s=='normal'else prior.E/f'{s}-{c}-29.npz')
    return eng.anchored(c,k if k=='R'else'B',s)
def existing(x):
    d=x['decision'];v=x['goal'][:,4:];old=d[:,16:19];legacy=d[:,19:22]
    return np.c_[d[:,6:10],np.maximum(guard.stack(old,v),guard.stack(legacy,v))],d[:,22]
def run():
    file=prior.CAT/'MSR.binding.json'
    assert digest(file)=='8f71dec001de8f8f438804db4e842f554f345bf3162ee7b66a1687c00c1cc2d1'
    prior.old.frozen_inputs()
    for name,tag in read_json(file)['seals'].items():assert valid(prior.H/name)==tag
    lock(D,'41',[prior.P,prior.A,prior.E,prior.G,prior.L],dict(binding=digest(file),plan='先核对旧压力与关闭干预的目标。测下单前新增V7与原加密库存加在途及第三仓义务，复核下一结算权益。各阈值前后及连续独立时间段，回放按同一决策日期合并，不能对同一危机重复计票。'))
    data=[];evidence=[]
    for c in COST:
        for s in scenes[:-1]:
            x=raw('D',c,s);w,q=existing(x);p=calc(w,q);t=pressure28(x,1.3,.45,.15)[0]
            eq=1+x['book'][:,0]/S
            np.testing.assert_allclose(eq,x['nav'][1:]/x['nav'][:-1],atol=1.e-9)
            for line in [.8,.85,.9,.95,1.]:
                ii=np.flatnonzero(p>line+1.e-9)
                data.append(dict(cost=c,scene=s,line=line,over=len(ii),under=len(p)-len(ii),nearLo=sum((p>=line-.025)&(p<=line)),nearHi=sum((p>line)&(p<=line+.025)),clusters=int(len(ii)>0)+sum(np.diff(ii)>21),years=len(set(dates[i+CUT][:4]for i in ii))))
            for i in np.flatnonzero((p>=.90)|(t>=.95)):
                evidence.append(dict(cost=c,case=s,day=dates[i+CUT],marked=t[i],payoutAdjusted=t[i]/eq[i],equity=eq[i]*S,current=p[i],pending=x['policy'][i,15],third=q[i]))
    tab(D/'coverage.csv',data);tab(D/'high.csv',evidence)
    done(D,counts=len(data))
if __name__=='__main__':
    try:run()
    except Exception as e:fail(D,e);raise
