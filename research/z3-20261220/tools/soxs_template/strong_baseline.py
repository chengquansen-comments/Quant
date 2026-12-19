"""Pure fixed-layer baseline replay, cash-flow diagnostics, and research budget gates."""
import math

from .alpha_account import simulate
from .decade_study import START,replay as original_replay
from .ml_study import replay as ml_replay
from .outer_probes import replay as outer_replay

MODELS={
 'PURE625':'原62.5%周末不足补空',
 'HOLD70':'首次70%开空后固定股数',
 'ADD70':'70%周度只补不足、无保护',
 'TREND70':'70%＋原周度趋势保护',
 'PRICE70':'再加原日涨幅保护',
 'RELATIVE70':'再加原相对弱势门禁',
 'CURRENT_ML':'再加当前冻结ML覆盖',
 'SYMM70':'70%周度对称再平衡',
 'SYMM50':'50%周度对称再平衡'}
RATIOS=(.05,.1,.3,.5)


def replay(model,bars,ends,price,dividends,forecasts,cost,margin=None):
    if model not in MODELS:raise ValueError('UNKNOWN_STRONG_BENCHMARK')
    if model=='PURE625':return original_replay(dict(foundation='pure'),bars,ends,price,{},None,dividends,cost,margin)
    if model=='RELATIVE70':return original_replay(dict(foundation='relative70'),bars,ends,price,{},None,dividends,cost,margin)
    if model=='CURRENT_ML':return ml_replay(bars,ends,price,dividends,forecasts,'cut25',cost,margin=margin)
    if model=='SYMM70':
        a,e,_=outer_replay(bars,ends,price,dividends,cost,'carry_rebalance',margin=margin)
        return a,e
    kwargs=dict(parameters={'base_target':.7},trade_start=START,borrow=cost[0],extra_slippage=cost[1],dividends=dividends,margin=margin)
    if model in ('TREND70','PRICE70'):
        if model=='PRICE70':kwargs.update(shock_trigger=.15,shock_cut=.1)
        return simulate(bars,ends,**kwargs),[]
    kwargs.update(trend_risk=False,warmup_weeks=1)
    opened=False
    def control(day,p,q,nav,pending,state):
        nonlocal opened
        if model=='HOLD70':
            if not opened and day in ends:opened=True;return pending
            return None
        if day not in ends:return None
        quantity=.5*nav/p-q
        if abs(quantity)<=max(1e-12,4*math.ulp(q)):return None
        return dict(quantity=quantity,reason='REFILL' if quantity>0 else 'BENCHMARK_COVER',signal_date=day,signal_close=p)
    if model in ('HOLD70','SYMM50'):kwargs['risk_control']=control
    return simulate(bars,ends,**kwargs),[]


def cashflow(account,bars):
    byday={b['date']:b for b in bars};fills={f['execution_date']:f for f in account['fills']}
    if len(fills)!=len(account['fills']):raise ValueError('AUDIT_REQUIRES_ONE_FILL_PER_SESSION')
    totals={k:0. for k in ('overnight','intraday','execution','fees','borrow','distribution','interest')}
    previous=None;max_error=0.;initial=20000.
    for row in account['ledger']:
        b=byday[row['date']];fill=fills.get(row['date']);q0=previous['short_shares'] if previous else 0.
        parts=dict(overnight=-q0*(b['open']-previous['close']) if previous else 0.,
            intraday=-row['short_shares']*(row['close']-b['open']),
            execution=fill['quantity']*(fill['execution_price']-b['open']) if fill else 0.,
            fees=-row['fee'],borrow=-row['borrow_charge'],distribution=-row['distribution_charge'],interest=row['cash_interest'])
        change=row['nav']-(previous['nav'] if previous else initial)
        error=abs(sum(parts.values())-change);max_error=max(max_error,error)
        tolerance=max(1e-6,64*math.ulp(row['cash']),64*math.ulp(row['short_shares']*row['close']))
        if error>tolerance:raise ValueError('STRONG_BASELINE_CASHFLOW_MISMATCH')
        for k,v in parts.items():totals[k]+=v
        previous=row
    net=account['ledger'][-1]['nav']-initial
    if not math.isclose(sum(totals.values()),net,rel_tol=1e-10,abs_tol=1e-5):raise ValueError('STRONG_BASELINE_TOTAL_PNL_MISMATCH')
    return dict(dollar_contributions=totals,net_pnl=net,max_daily_error=max_error,
        through_date=account['ledger'][-1]['date'],scope='Through first failure if failed; not a normal full-period return')


def shock_headroom(exposure,maintenance_ratio):
    if not math.isfinite(exposure) or exposure<=0 or not 0<=maintenance_ratio<=1:raise ValueError('INVALID_STATIC_HEADROOM')
    return (1/exposure-maintenance_ratio)/(1+maintenance_ratio)


def risk_points(account,bars):
    if account['status']=='MARGIN_STRESS_FAILED':raise ValueError('REQUIRES_UNCONSTRAINED_PRICE_PATH')
    byday={b['date']:b for b in bars};previous=None;minimum=None;close_min=None;points=0
    breaches={str(m):None for m in RATIOS};tails=[]
    def add(day,stage,cash,q,p):
        nonlocal minimum,close_min,points
        points+=1
        nav=cash-q*p;notional=q*p
        if notional<=0:return
        ratio=nav/notional
        point=dict(date=day,stage=stage,nav=nav,notional=notional,equity_to_notional=ratio,
            exposure=notional/nav if nav>0 else None)
        if minimum is None or ratio<minimum['equity_to_notional']:minimum=point
        if stage=='close':
            if close_min is None or ratio<close_min['equity_to_notional']:close_min=point
            tails.append(point)
        for m in RATIOS:
            if breaches[str(m)] is None and nav<=m*q*p:breaches[str(m)]=point
    for row in account['ledger']:
        b=byday[row['date']];q0=previous['short_shares'] if previous else 0.
        c0=(previous['cash'] if previous else 20000.)+(row['cash_interest']-row['borrow_charge']-row['distribution_charge'])
        add(row['date'],'before_open_fill',c0,q0,b['open'])
        if c0-q0*b['open']<=0:break
        add(row['date'],'after_open_fill',row['cash'],row['short_shares'],b['open'])
        if row['cash']-row['short_shares']*b['open']<=0:break
        high=row['close'] if row.get('event')=='INTRADAY_EQUITY_ZERO' else b['high']
        add(row['date'],'intraday_adverse',row['cash'],row['short_shares'],high)
        if row['cash']-row['short_shares']*high<=0:break
        add(row['date'],'close',row['cash'],row['short_shares'],row['close'])
        previous=row
    tails=sorted(tails,key=lambda x:x['equity_to_notional'])[:10]
    for x in tails:
        x['static_up_shock_headroom']={str(m):shock_headroom(x['exposure'],m) for m in (0.,.05,.1,.3,.5)}
    return dict(points=points,min_equity_to_notional=minimum,worst_close=close_min,worst_close_states=tails,
        first_fixed_ratio_breaches=breaches,
        interpretation='Single ETF cash ledger static proportional stress; no Binance PM liquidation assertion')


def capacity(account,bars,raw_dollar_volume):
    history=[];prior={}
    for bar in bars:
        d=bar['date'];v=raw_dollar_volume.get(d)
        prior[d]=sum(history[-20:])/20 if len(history)>=20 else None
        if v is None or not math.isfinite(v) or v<0:raise ValueError('MISSING_OR_INVALID_RAW_DOLLAR_VOLUME')
        history.append(v)
    orders=[];missing=[]
    for f in account['fills']:
        average=prior[f['execution_date']]
        if not average:missing.append(f['execution_date']);continue
        planned=abs(f['quantity'])*f['signal_close'];actual=abs(f['quantity'])*f['execution_price']
        orders.append(dict(signal_date=f['signal_date'],execution_date=f['execution_date'],prior20_dollar_volume_proxy=average,
            signal_notional=planned,execution_notional=actual,signal_ratio=planned/average,execution_ratio=actual/average))
    return dict(top_execution_ratios=sorted(orders,key=lambda x:x['execution_ratio'],reverse=True)[:10],
        orders_above_1pct=sum(x['execution_ratio']>.01 for x in orders),orders_above_5pct=sum(x['execution_ratio']>.05 for x in orders),
        total_fills=len(account['fills']),missing_prior_volume=missing,
        interpretation='Raw close times raw volume proxy; not depth, available borrow or validated market impact')


def survives(runs):return len(runs)==6 and all(r['status']=='PASS_PRICE_PROXY' and r['full'].get('cagr') is not None for r in runs)


def dominates(left,right):
    if not survives(left) or not survives(right):return False
    weak=all(a['full']['cagr']>=b['full']['cagr']-1e-10 and a['full']['max_drawdown']>=b['full']['max_drawdown']-1e-10 for a,b in zip(left,right))
    strict=any(a['full']['cagr']>b['full']['cagr']+1e-10 or a['full']['max_drawdown']>b['full']['max_drawdown']+1e-10 for a,b in zip(left,right))
    return weak and strict


def frontier(candidates):
    ready={k:v for k,v in candidates.items() if survives(v)}
    return [k for k,v in ready.items() if not any(other!=k and dominates(w,v) for other,w in ready.items())]


def budget_gate(candidate,strong_references,*,same_context=False,whole_policy=True):
    if not whole_policy:return dict(status='COMPONENT_REQUIRES_PORTFOLIO_EVIDENCE',automatic_promotion=False)
    if not same_context:return dict(status='NOT_COMPARABLE',automatic_promotion=False)
    if not survives(candidate):return dict(status='FAILED_SURVIVAL_OR_INCOMPLETE',automatic_promotion=False)
    ready={k:v for k,v in strong_references.items() if survives(v)}
    if not ready:return dict(status='NO_VERIFIED_STRONG_REFERENCE',automatic_promotion=False)
    beaten=[k for k,v in ready.items() if dominates(v,candidate)]
    return dict(status='STOP_GRID_EXPANSION_DOMINATED' if beaten else 'NONDOMINATED_REQUIRES_VALIDATION_AND_TRADEOFF_REVIEW',
        dominated_by=beaten,automatic_promotion=False,return_retention_threshold=None)
