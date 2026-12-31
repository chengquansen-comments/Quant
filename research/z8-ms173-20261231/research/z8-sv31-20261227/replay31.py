"""SV31 offline equivalence experiment, no network, registration or live account access."""
from pathlib import Path
import sys
H31=Path(__file__).resolve().parent
P25=H31.with_name('z8-sv25-20261227')
sys.path.insert(0,str(P25))
import alt28 as h
import lean as lean
from lean import *
import core31
from tools.market.jm8_v11 import write_frozen
from concurrent.futures import ProcessPoolExecutor
home=R/'z8-sv31_20261227'
run=home/'exact'
O=h.code('longSMH');X=h.code('cross')
specs={V:('v7',('SOXX','SMH'),('SOXX','SMH')),B:('earthMetal',('SOXX','SMH'),('SOXX','SMH')),
       O:('three',('SOXX','SMH'),('SMH',)),X:('two',('SOXX',),('SMH',))}
names={k:version(31,v[0])for k,v in specs.items()}
scenarios=['normal','delay','half','partial','stale']
def protocol():
    refs={n:hashes(lean.ROOT/n)for n in ('inside-r2','portfolio','check','check-linked')}
    p=load(lean.ROOT/'inside-r2/protocol.json')
    src=[Path(__file__),Path(core31.__file__),P25/'lean.py',P25/'alt28.py',Path(eng.__file__),Path(eng.v5.__file__),Path(eng.original.__file__),Path(eng.v5.limit.lab.__file__),Path(eng.v5.limit.short_leg.__file__),Path(eng.v5.limit.long_leg.__file__)]
    return dict(strategy_id='Z8.SV31',strategy_version='0.1.0',baseline=V,variants=names,controls=list(names),
        capital={'inner':1,'compound':100000,'fixed':75000},costs=p['costs'],windows=p['windows'],
        data_visibility=dict(source='f0926fe71c4986837a5ac154d4b957f53c962294',archives=refs,code={f.name:digest(f) for f in src},cache=digest(mod.cache/'receipt.json')),
        parameters=dict(structure=specs,scenarios=scenarios,events=events,rtol=1e-10,atol=1e-11,
            mechanism='只对同一来源、状态、同条意图和分账权重始终对称的模块合账。SOXX和SMH若指令源不同仍独立。原日线防守、反转、进攻许可压为一次四档选择，SV12复用同成本原方向路径，影子只提供不晚于当前收盘的方向信息。'),
        execution='原日级决策及下个窗口执行，保留旧单、周首、60/40、2个百分点微调带、开盘前后170%硬上限、融资与费率。延迟、申请减半、首窗部分及未成同原试验。只改变记账与计算方式。合账使用相同归一化成交，不推断合单后的实盘容量。',
        scoring='无经济策略搜索，不增加参数。每项独立核对全部2499个收盘、调拨、预留、有效订单、资金档位、费用和敞口。按原协议指纹及独立重跑母版；主窗1300期对原三仓保护后输入、名义与已封存复利、归位、原生结果核对。容差外差异不得称为等价。历史不晋级，前瞻0。')
def overlays(bundle):
    v=eng.original
    selected=v.study.selected
    history=bundle['days'];bars=bundle['market']['SOXX']
    previous={**bundle['previous'],bundle['v6_next_session']:bundle['end']}
    sessions=[*bundle['sample'],bundle['v6_next_session']]
    flags=selected.local.bands.states(bars,history)
    cuts={previous[d]for d in selected.cap_days(sessions,previous,flags,'z10',v.CUT_CAP,v.CUT_DAYS)}
    info=v.study.prior.indicator_features(bars,history)
    states,confirms=v.INDICATORS.reversals(dict.fromkeys(history,{'cycle':'normal'}),info,(v.ADX_LIMIT,v.LOW_RSI,v.HIGH_RSI))
    return cuts,v.study.targets(history,info,states,confirms,v.EXIT_RULE)
def policy(c,k,t):
    return (Lean if k in (V,B)else h.Study)(c,k,t,None)
def simple(c,k,t,shared,baseline):
    # Use existing sleeve signals and execution only. No four-slot allocation, tracing hook or intermediate plan arrays.
    opts=policy(c,k,t)
    _,ss,ll=specs[k];layout=tuple([('short',g)for g in ss]+[('long',g)for g in ll])
    if k==B:
        # The shadow is calculated from contemporaneous original account values. The direction path is common.
        opts.short=h.clone(Lean.short,parent=NS(raw={c:baseline})).__get__(opts)
    b=a.bundle;w=eng.frequency.with_globals
    bundle_fn=Candidate.build(opts)
    raw_fn=bundle_fn.__globals__['v5'].limit.short_leg.short_replay
    short_run=w(raw_fn,champion=with_symbols(raw_fn.__globals__['champion'],ss))
    minutes,fixed,marks=b['v5_limits']
    exchange=shared['exchange'](fixed,minutes,eng.v5.limit.CASES['base'],eng.v5.FIRST,{})
    short=short_run(b,c,exchange)
    if k==B:
        long=shared['shadow']
    else:
        leg=eng.v5.limit.long_leg
        sleeve=eng.local_variant(leg.sleeve,'funding_before_open=pre, funding_cashflow=during)',
            'funding_before_open=pre, funding_cashflow=during, pending_residual=residual)',{'retry':eng.planned_retry(b)})
        fn=leg.prior.long_replay
        long_run=eng.local_variant(fn,'s: sleeve(','s: weekly_sleeve(',{'weekly_sleeve':sleeve,'champion':with_symbols(fn.__globals__['champion'],ll)})
        long=long_run(b,c,exchange)
        if k==V and t=='normal':shared['shadow']=long
    rows=short['short_series']+[long['new_long'][g]['ledger']for g in ll]
    pos=[{d:('SOXS',r['quantity'],r['mark'])for d,r in short['positions'][g].items()}for g in ss]
    pos.extend({d:(r['asset'],r['signed_quantity'],r['close_mark'])for d,r in long['new_long'][g]['ledger'].items()}for g in ll)
    orders=[dict(o,leg='short',gauge=g)for g in ss for o in short['execution_orders'][g]]+long['execution_orders']
    fee=eng.v5.v4.v3.v2.base;slip=fee.SCENARIOS[c][1]
    fees=[fee.SHORT_FEE+slip]*len(ss)+[fee.SPOT_FEE+slip]*len(ll)
    ref,trace=core31.settle(b['sample'],rows,pos,ss,short['native_status'],orders,fees,fixed,marks,eng.v5.limit.lab)
    market=w(eng.v5.marked_inventory,LAYOUT=layout)(rows,pos,short,long,orders,trace,ref,marks)
    plans=core31.targets(b,market,short,long,ss,ll,shared['overlays'])
    terms=eng.v5.v4.PARAMETERS['costs'][c]
    book=eng.frequency.outer_path(eng.RULE)(b['sample'],market,plans,gross_cap=1.70,
                  trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
    return (book,ref,market,orders,plans,short,long),layout

def hashobj(x):
    return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,default=float,separators=(',',':')).encode()).hexdigest()
def extract(sample,layout):
    book,ref,market,orders,plans,short,long=sample
    assert book['status']=='ok'
    rows=book['ledger'];dates=[q['date']for q in rows]
    assert len(rows)==2499 and dates==a.history
    ix={d:i for i,d in enumerate(dates)}
    x=np.asarray([[q[v]for v in ['nav','before_open','gross_close','gross_open','gross_post_open','overlay_fee','borrow_cost','units','capital_multiple_close']]for q in rows])
    exp=np.array([[q['units']*market[q['date']]['close_signed_notional'][s]/q['nav']for s in ('SOXS','SOXL','SPY')]for q in rows])
    np.testing.assert_allclose(abs(exp).sum(1),x[:,2],rtol=1e-10,atol=1e-11)
    assert x[:,3:5].max()<1.70000001 and x[:,0].min()>0
    levels=np.asarray([[plans[d],market[d]['reserve'],market[d]['intraday_lower_bound'],market[d]['after_open']]for d in dates])
    flow=np.zeros((len(dates),6))
    for o in orders:
        d=o['date'];i=ix[d];pos=market[d];j=layout.index((o['leg'],o['gauge']))
        seed=short['seeds'][o['gauge']]if o['leg']=='short'else 1.
        for u in o['fills']:
            pre=u['phase']=='pre'
            units=pos['prior_units'if pre else 'units'][j]*x[max(i-int(pre),0),7]/seed/x[max(i-1,0),0]
            flow[i,0]+=abs(u['signed_quantity']*u['price'])*units
            flow[i,1]+=u['fee']*units
            flow[i,2+('SOXS','SOXL','SPY').index(o['asset'])]+=u['signed_quantity']*u['price']*units
    for q in ref['transfers']:flow[ix[q['date']],5]=q['fee']/market[q['date']]['nav']
    return dict(x=x,exp=exp,levels=levels,flow=flow)
def aggregate(sample,layout,kept):
    _,ref,market,orders,_,_,_=sample
    pos={}
    for leg,gauge in kept:
        keep=[g for side,g in kept if side==leg]
        pos[leg,gauge]=[i for i,(side,unit)in enumerate(layout)if side==leg and (unit==gauge or len(keep)==1)]
    result=[]
    for d in a.history:
        m=market[d]
        result.append([math.fsum(m[k][i]for i in indices)for indices in pos.values() for k in ('units','reserves')])
    chosen=[q for q in orders if (q['leg'],q['gauge']) in kept]
    transfers=[(q['signal_date'],q['date'],q['kind'],bool(q['filled']),[(u[0],bool(u[-1]))for u in q['requests']])for q in ref['transfers']]
    return np.array(result),hashobj(chosen),hashobj(transfers),len(transfers)
def compare(c,k,t,shared,shadow):
    base=policy(c,k,t).build()(a.bundle,a.inputs[c])[0]
    new,layout=simple(c,k,t,shared,shadow)
    oldlayout=tuple(eng.v5.LAYOUT)
    oldx=extract(base,oldlayout);newx=extract(new,layout)
    oldx['balances'],o1,t1,count=aggregate(base,oldlayout,layout)
    newx['balances'],o2,t2,count2=aggregate(new,layout,layout)
    err={n:float(abs(newx[n]-q).max())for n,q in oldx.items()}
    ok=all(np.allclose(newx[n],q,rtol=1e-10,atol=1e-11)for n,q in oldx.items()) and o1==o2 and t1==t2
    origin='inside-r2' if k in (V,B)else 'check'
    src=lean.ROOT/origin
    i=next(q['i']for q in load(src/'index.json')if (q['cost'],q['key'],q['case'])==(c,k,t))
    with np.load(src/'paths.npz')as ar:
        for n,m in [('x','x'),('exposure','exp')]:
            x=ar[str(i)+'_'+n]
            np.testing.assert_allclose(oldx[m][-len(x):],x,atol=1e-11,rtol=1e-10)
    rec=dict(cost=c,key=names[k],baseline=k,case=t,old_slots=4,new_slots=len(layout),
       old_orders=len(base[3]),new_orders=len(new[3]),old_transfers=count,new_transfers=count2,
       same_orders=o1==o2,same_transfers=t1==t2,old_order_hash=o1,new_order_hash=o2,old_transfer_hash=t1,new_transfer_hash=t2,
       match=ok,**{'max_'+n:v for n,v in err.items()})
    return rec,oldx,newx
def evaluate(c):
    parent.initialize()
    b=a.bundle
    shared=dict(overlays=overlays(b),exchange=eng.v6.tail.build_replay(b['v6_estimates'],eng.v6.POLICY,b['v6_calendar']).__globals__['ContinuousQuoteExchange'])
    shadow=None
    for t in scenarios:
        for k in specs:
            rec,prev,new=compare(c,k,t,shared,shadow)
            if t=='normal'and k==V:
                shadow=3*(new['exp'][:,1]-new['exp'][:,0])
                np.testing.assert_allclose(shadow,parent.raw[c],rtol=1e-10,atol=1e-10)
            key=names[k].split('-')[-1].split('@')[0]
            npstore(run/'parts',c+'_'+key+'_'+t,meta=json.dumps(rec,default=float),stamp=digest(run/'protocol.json'),
                dates=a.history,**{'ref_'+n:v for n,v in prev.items()},**new)
            print(c,key,t,rec['match'],rec['max_x'],rec['same_orders'],rec['same_transfers'],flush=True)
def batch():
    home.mkdir(exist_ok=True)
    freeze(run,protocol())
    (run/'parts').mkdir(exist_ok=True)
    print('frozen',digest(run/'protocol.json'),flush=True)
    with ProcessPoolExecutor(2)as pool:list(pool.map(evaluate,costs))
if __name__=='__main__':
    try:batch()
    except Exception as e:
        if (run/'protocol.json').exists()and not (run/'failed_run.json').exists():
            write_frozen(run/'failed_run.json',dict(protocol_sha256=digest(run/'protocol.json'),error=str(e)[:360]))
        raise
