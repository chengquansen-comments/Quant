"""MS26. Instrument the MS02 risk ledger and reproduce every original path before intervention."""
from . import z8_msd_audit as prev,z8_ms_audit_r2 as ms,z8_msf_design as old
from .z8_msd_design import (sys,Path,np,math,time,json,digest,verify,freeze,finish,read_json,writer,atomic_write,tab,fail,rec,ROOT,
   S,dates,days,spans,blocks,COST,N,CUT,LAUNCH,h,z,eng,j,rt,m,a,rb,book,proxy,lru_cache,pressure28,ProcessPoolExecutor,NS,inspect)
from .z8_msr_logic import Rule,Demand,totals,overlap
from .z8_cw08_stock_r2 import shock
from unittest.mock import patch
from dataclasses import asdict
H=ROOT/'z8-ms26-35_20261229'
D=H/'01-facts';P=H/'02-both';U=H/'03-test';A=H/'04-review'
CAT=ROOT.parent/'backtest_catalog'/H.name
BASE='3ea4a2543ef5bd29b108eacffe3de601caead3952f31ec30433ceeb2d0bcaf8f'
refs=['D','A','R','JLR96']
baseline={k:old.id0[k]for k in refs}
scenes=['normal','single','stuck','half','half3','exOil','native']
def validate(p):
    for k,v in read_json(p/'protocol.json')['data_visibility']['code'].items():
        assert digest(Path(__file__).with_name(k))==v,k
    return verify(p)
def lock(p,tag,parents,detail,versions=None):
    p.mkdir(exist_ok=True,parents=True)
    src={q.name:digest(q)for q in sorted(Path(__file__).parent.glob('z8_msr_*.py'))}
    src.update({Path(q.__file__).name:digest(Path(q.__file__)) for q in [ms,book,eng,rt.motor,rt.motor.base7,rb,proxy]})
    freeze(p,dict(strategy_id='Z8.MS'+tag,strategy_version='1.0.0',baseline=baseline['D'],controls=baseline,variants=versions or baseline,capital=S,costs=dict(main=.001,stress=.003),
        windows={q:[dates[l],dates[r],r-l]for q,(l,r)in spans.items()},
        parameters=detail,data_visibility=dict(code=src,parent={q.relative_to(ROOT).as_posix():verify(q) for q in parents},ms02=BASE,clock='z8-window@1.0.0 原日线纽约共同收盘与UTC20，原短市截止。只用已完成信号和决策前库存。'),
        execution='固定75000 U规模，指数复合。前109期MS02现货与ETF历史代理，2021-10-06按库存差交接，后1300期沿用345报价、资金费与模拟成交。第三仓月首105期涨幅正分第一，次开代理，旧仓未平不返本金。只做离线研究，无交易。',
        scoring='双成本较低共同收盘Calmar。原始年化与日历最大回撤、深度次数时间、尾损、风险缺口、回收效率与成交分开。z2-robustness@1.0.0，保留已见历史和全部反证。'))
def done(p,**extra):
    finish(p,dict(forward=0,orders=False,promotion=False,**extra));print(p.name,verify(p),flush=True)
@lru_cache(8)
def base(c,k='D'):return old.get(c,k)
def nominal(c,case):
    return book.original(c,'02',case)
def caps(c,scale=None):
    w,brake,_=book.vectors(c,'02')
    return w,brake
def engine(c,case,rule,sim,scale,with_tilt,changes,log):
    # One independent state per portfolio. No live or historical object is mutated.
    state=Demand(shock)
    n=94 if case=='native' else 1300
    offset=1300-n
    trace=np.zeros((n,28));used=np.zeros(n,int)
    class Meter(rt.motor.Gate):
        def start(self,i,total,snap,common):
            super().start(i,total,snap,common)
            idx=i+offset
            setting=changes[idx] if changes is not None else rule
            state.observe(common,self.pos,self.pending,setting)
            state.i=i
            trace[i,:10]=[*state.growth,*state.gap,*state.open,*state.urgent,*state.risk]
            trace[i,10:13]=[sum(abs(common[:4])),sum(abs(common[4:])),sum(self.pending)]
        def account(self,universe,q,wanted,cl,eq):
            super().account(universe,q,wanted,cl,eq)
            t=state.i
            trace[t,13:16]=[sum(abs(q.get(k,0))*cl[k]for k in universe)/eq,sum(abs(wanted[k])*cl[k]for k in universe)/eq,self.owed]
        def reroute(self,i,desired,reserve,spent,passive):
            assert state.i==i
            updated=state.split(desired)
            trace[i,16:23]=[*state.before,*state.after,reserve,spent,passive]
            used[i]+=1
            return updated
    def month(keys,scene,unused):
        slots=eng.monthly('price',case=='exOil')
        class Policy:
            leverage=1.5 if case=='single' else 1.
            def __init__(self,*args):pass
            def decide(self,i,old3,cap,ceiling,bank,pnl,need,gross,profits):
                index=state.i
                assert index+offset==i and ceiling+1.e-10>=cap
                k=slots[i]
                desired=rt.proposal(k,len(old3),cap)
                x=state.release(desired,np.asarray(old3),cap)
                self.info=dict(winner=rt.assets[k]if k>=0 else 'CASH',hot=False,cut=0.,pause=False,
                      returning=int(state.cash>0.),refund=state.cash,growth=0.,rotation=0.,filled=0.,short=0.,bank=bank,profit=pnl)
                trace[index,23:]=[cap,sum(desired),state.stop,state.sale,state.cash]
                return x
        return Policy
    # Inject after the original free flag, 63/252 vote and any delayed scale have been resolved.
    # The archived pacing, pressure and turnover calculations remain downstream.
    hook=inspect.getsource
    def wrap(fn):
        src=hook(fn)
        token="        desired=par['scale'][t0].copy() if t0>=0 else np.ones(2)"
        if fn.__name__=='bind'and token in src:
            assert src.count(token)==1
            src=src.replace(token,token+"\n        desired=gate.reroute(i,desired,reserve,deploy/eq,passive)")
        return src
    w,brake=caps(c,scale)
    handler=NS(motor=NS(Gate=Meter,allocate=rt.motor.allocate),isolated=rt.isolated)
    run=m.d.locally(h.form(brake),rt=handler,policy=month)
    req=w if with_tilt else eng.inp(c)['base']
    with patch.object(inspect,'getsource',wrap):
        v=run(c,case,scale,req,eng.leg(c,'live'),['price']*1301,['clip'if with_tilt else'base']*1301,sim)
    assert np.all(used==1),(case,'dispatch count',np.unique(used,return_counts=True))
    assert np.all(trace[:,20]+1.e-9>=trace[:,13])
    assert np.allclose(trace[:,15],v['decision'][:,22],atol=1.e-10)
    if case!='native':
        np.testing.assert_allclose(trace[:,20],v['book'][:,4]/S,atol=1.e-9)
        np.testing.assert_allclose(trace[:,13],v['prior'],atol=1.e-9)
        np.testing.assert_allclose(trace[:,21],v['third'],atol=1.e-9)
        np.testing.assert_allclose(trace[:,22],np.maximum(0,trace[:,20]-np.maximum(trace[:,13],trace[:,14])),atol=1.e-8)
    log.append(trace)
    return v
def late(c,rule,case='normal',scale=None,changes=None,ablate='both'):
    eng.boot()
    logs=[];reference=None
    if case=='native':eng.native()
    else:
        reference=engine(c,case,Rule()if ablate=='real'else rule,None,scale,False,changes,logs)
    v=engine(c,case,Rule()if ablate=='shadow'else rule,reference,scale,True,changes,logs)
    return v,logs[-1],logs[0]
def test(c):
    rows=[]
    for s in scenes:
        x,flow,shadow=late(c,Rule(),s)
        y=nominal(c,s)
        assert set(x)==set(y)
        for name in x:np.testing.assert_array_equal(x[name],y[name],err_msg=f'{s} {c} {name}')
        rows.append(dict(cost=c,case=s,n=len(x['nav'])-1,fields=len(x),error=0,accrual=int(sum(flow[:,16:18].sum(1)>1.e-10))))
        h.store(D/f'{s}-{c}.npz',actual=flow,shadow=shadow)
        print(c,s,flush=True)
    tab(D/f'{c}.csv',rows)
def main():
    assert digest(prev.CAT/'MSD.binding.json')==BASE
    old.frozen_inputs()
    for name,sha in read_json(prev.CAT/'MSD.binding.json')['seals'].items():assert prev.verify_run(prev.HOME/name)==sha
    lock(D,'26',[ms.P,ms.U,ms.D,h.J,h.K,prev.P,prev.U,prev.T],dict(method='仅复核MS02，不干预。上游共同目标的逐腿同向正增与当下同向实持缺口取小，再扣在途，按两核汇总。记录未承诺现金、旧仓及原增强倍率。两成本七场景必须逐数组相同。'))
    with ProcessPoolExecutor(2)as pool:list(pool.map(test,COST))
    done(D,fields='all')
if __name__=='__main__':
    try:main()
    except Exception as e:fail(D,e);raise
