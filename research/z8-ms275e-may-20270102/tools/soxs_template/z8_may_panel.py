"""Closed market inputs for extension. Existing marks and signals are sealed through 2026-12-10."""
import sys,inspect,hashlib,math
sys.setrecursionlimit(7200)
from .z8_may_data import *
from . import z8_muq_book_r1 as u, z8_muq_base as b,z8_jms117_reduce as jr,z8_msv_adapter as ad,z8_msz_engine_r2 as ee
from . import z8_msy_math as funcs,z8_mx_inputs as mx,z8_jms117_rules as dr
from .z8_ms275e_proof import evidence
from .z8_jms108_design import save
from .z8_wx06_water import du
from . import z8_capital_run as qf
from datetime import timedelta,date
from types import SimpleNamespace as NS
from functools import lru_cache
e=b.engine
ds=b.dates
n=b.N;cut=b.cut;join=1091
C=H/'01-factors'
def freeze(p,scope,ref=()):
    p.mkdir(parents=True,exist_ok=True)
    assert read(Path('runbooks/official-portfolio-review.json'))['strategy']=='Z8.MS275E@0.1.0'
    seals=evidence()
    assert not(p/'protocol.json').exists()
    code={q.name:digest(q)for pattern in ['z8_may_*.py','z8_ms275e_native_book.py','z8_ms275e_pipe.py','z8_muq_book_r1.py','z8_mtt_book_r1.py','z8_mts_core.py','z8_mx_engine.py','z8_msz_engine_r2.py']for q in Path(__file__).parent.glob(pattern)}
    z.freeze(p,dict(strategy_id='Z8.MS275E-May-'+p.name,strategy_version='1.0.0',
     variants={'continuous':'Z8.MS275E-May@1.0.0','grid':'Z8.MS275E-May-grid@1.0.0','split':'Z8.MS275E-May-split@1.0.0'},
     baseline='Z8.MS275E@0.1.0',capital=75000,costs=dict(main=.001,stress=.003),windows={'full':[ds[0],ds[-1],n],'extension':[ds[0],ds[cut],cut],'rest':[ds[cut],ds[-1],n-cut],'HYPE':[ds[join],ds[-1],n-join]},
     parameters=dict(scope=scope,base=1.075,events=b.breaks),
     data_visibility=dict(code=code,prior=seals,parents={q.name:verify(q) for q in [A,*ref]},saas=digest(Path('bin/saas-ms275e.exe'))),
     execution='日线决策，原纽约共同收盘与当时完成的加密截止，早段UTC20。次窗分钟撮合，原345挂单和改价，逐分钟资金费。7.5万U固定执行按日复合。原每日成分及上游参考份额、半导体分腿，第三仓用原准入和当时价格。5月归一，10月不重置、不另扣旧交接费。',
     scoring='既有实现补全，非选参。逐日核验、双成本比较原窗、109期及后续、无HYPE和有HYPE段、原生重叠94期。对照旧网格与纯分段归因。未补齐的历史快照单列，禁止委托和上线。'))
def failed(p):
    import traceback
    if not(p/'failed_run.json').exists():z.write_frozen(p/'failed_run.json',dict(reason=traceback.format_exc()[-4200:],protocol=digest(p/'protocol.json')))
@lru_cache(2)
def bank(c):return e.stage(c)[1]
def rolls(p):
    data=p.w;prev=np.zeros(4);cr=[]
    for i,(l,h)in enumerate(zip(p.jj,p.jj[1:])):
        fx=p.opening[l]/p.close[l];end=p.close[h]/p.close[l]
        cr.append(prev@(fx-1)+data[i]@(end-fx)-p.fee*(abs(data[i]-prev)@fx));prev=data[i]*end
    return np.column_stack((cr,p.rv))
def make(c):
    p=bank(c);p.fee=.001 if c=='main' else .003
    assert list(p.ds[-cut-1:])==ds[:cut+1]
    clocks=b.clock if False else None
    from .z3_calendar_tape import q
    sessions=q.x.PH.F.schedule(ds[0],ds[-1])
    raw,unit,stamps=jr.context(c)
    assert not any(sessions[d][1]<q.x.r.closes(d) for d in ds[:cut])
    f=u.features(c)
    np.testing.assert_array_equal(f['base'],raw)
    sh=p.share[-cut-1:-1]
    basis=raw.copy();basis[:cut]*=sh[:,None]
    # Use the frozen input family once. Positional eligibility is independent of inventory.
    inp=jr.panel(c);sig=inp[1];eligible=inp[2]
    assert not eligible[:join,2].any()
    np.testing.assert_allclose(sig[cut:-1],f['panel'],atol=1.e-10)
    rawD,_=dr.generate(inp,raw,unit,*jr.config('D06'))
    np.testing.assert_allclose(rawD,f['demand'],atol=1.e-10)
    rawD[:cut]*=sh[:,None]
    ref,tape,members,opens,stop=jr.inputs()
    values=[{v[0]:v[1]for v in g}for g in members]
    fast=np.zeros((cut,3,3));diag=np.zeros((cut,3));up=np.zeros((cut,2))
    price=mx.j.v.old.prev.p.signals.price_map()
    for i,d in enumerate(stamps[:cut]):
        days=[str(date.fromisoformat(d)-timedelta(days=j))for j in range(63,-1,-1)]
        for j in range(2):
            rr=np.diff(np.log([values[j][day]for day in days]))
            fast[i,j]=[rr[-k:].sum()/max(1e-14,abs(rr[-k:]).sum())for k in (5,20,60)]
            diag[i,j]=np.mean(np.minimum(rr,0.)**2)
            v=price[mx.j.t.assets[j]]
            up[i,j]=np.sqrt(np.mean(np.maximum(0,np.diff(np.log([v[t]for t in days[-11:]])))**2))
    eff=np.concatenate([fast,f['eff']])
    vv=np.array([np.sign(v).mean(1)[ok].mean()if ok.any()else 0. for v,ok in zip(eff,eligible)])
    weights=basis[:-1,1:].sum(1)
    centre=np.array([sum((weights*vv)[max(0,i-63):i])/max(sum(weights[max(0,i-63):i]),1.e-12) for i in range(n)])
    np.testing.assert_allclose(centre[cut+63:],f['mean'][63:],atol=1.e-14)
    se=e.inner(c)
    parts=ad.components(c,'early')
    np.testing.assert_allclose(parts.sum(1),p.rv[-cut:],atol=1.e-9)
    w=np.c_[basis[:cut],p.v[-cut-1:-1]*(1-sh[:,None])]
    trend=rolls(p);ratios=[];energy=[];vols=[]
    for i in range(len(p.ds)-cut-1,len(p.ds)-1):
        z0=trend[i-252:i]
        v=np.stack([np.maximum(1e-6,z0[-t:].std(0,ddof=1))for t in [63,126,252]])
        ratios.append(v[:,1]/v.sum(1));vols.append(v[-1])
        r=np.log1p(z0)
        energy.append(np.stack([r[-t:].sum(0)/np.maximum(1e-12,np.sqrt((r[-t:]**2).sum(0)))for t in [21,63,252]]))
    assert np.allclose(p.vote[-cut-1:-1],np.mean((np.array(ratios)[:,::2]>.5)+.5*(np.array(ratios)[:,::2]==.5),1))
    brake=funcs.slope_brake(np.r_[1.,(1+p.rv).cumprod()],False,True)[-cut-1:-1]
    # Match the original sleeve's actual startup at the prior boundary; use no future risk information.
    orders=b.table(e.a.F.V,c+'-early-orders')
    proof=np.zeros((cut,3))
    for o in orders:
        if o['day'] not in ds[:cut]:continue
        amount=sum(v['signed_quantity']for v in json.loads(o['execution']))
        assert abs(amount-float(o['filled']))<1.e-8 and o['day']>o['signal']
        proof[ds.index(o['day']),['SOXS','SOXL','SPY'].index(o['asset'])]+=amount
    ans=dict(base=basis,demand=rawD,panel=sig[:-1],ok=eligible[:-1],eff=eff,diag=np.concatenate([diag,f['diag']]),vote=vv,mean=centre,observed=np.array(stamps[:-1]),
      up=up,semi=w,shares=sh,earlyVol=vols,earlyVote=ratios,earlyEnergy=energy,earlyRet=p.rv[-cut:],earlyParts=parts,earlyProof=proof,
      earlyBrake=brake,earlyTurn=p.turn[-cut-1:-1],thirdClose=p.cl[-cut-1:-1],thirdOpen=p.op[-cut-1:-1])
    z.store(C/(c+'.npz'),**ans)
    return dict(cost=c,first=ds[0],periods=cut,observed=stamps[0],firstShare=float(sh[0]),btc=int(sum(basis[:cut,0]>1.e-10)),eligible=eligible[:cut].sum(0).tolist())
if __name__=='__main__':
    with reserve(maximum=1,startup_mib=780,per_process_mib=600):
        C=H/(sys.argv[1] if len(sys.argv)>1 else '01-factors')
        freeze(C,'重建此前使用代理的两币输入，先查时钟和原版重叠一致性')
        try:
            rows=[make(c)for c in b.costs];print(rows);finish(C,coverage=rows)
        except Exception:failed(C);raise
