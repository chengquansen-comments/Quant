"""Long sleeve from public weather rules, with explicit next-open cash marks."""
import datetime as dt
import math
from bisect import bisect_left
from fractions import Fraction
from pathlib import Path

from . import weather_long_audit as long_audit, weather_recent_study as recent, weather_signals
from .decade_inputs import macro_rows
from .outer_research_study import sha
from .soxx_pullback_inputs import _bars
from .tail_state_study import digest
from .weather_mix_inputs import OUT, FIRST

three = recent.three
SOURCE = OUT/'20261106T123652_723492Z/manifest.json'


def long_inputs(days, prices, dividends):
    m = three.read(SOURCE)
    if digest({k:v for k,v in m.items() if k!='content_sha256'})!=m['content_sha256'] or (m['first'],m['end'])!=(FIRST,recent.END):
        raise ValueError('WEATHER_MIX_MANIFEST')
    hashes = {str(SOURCE):sha(SOURCE)}
    data = {}
    for r in m['records']:
        n = r['name']
        if n not in ('raw','split','actions','sahm') or n in data or r['status']!=200:
            raise ValueError('WEATHER_MIX_RESPONSE_IDENTITY')
        p = SOURCE.parent/'raw'/(n+'.json')
        if r['path']!='raw/'+n+'.json' or sha(p)!=r['sha256']:
            raise ValueError('WEATHER_MIX_RESPONSE_HASH')
        hashes[str(p)] = r['sha256']
        data[n] = three.read(p)
    for n in ('raw','split','actions'):
        if data[n]['next_page_token']:
            raise ValueError('WEATHER_MIX_INCOMPLETE_PAGES')
    raw = _bars(data['raw']['bars']['SOXL'],days)
    split = _bars(data['split']['bars']['SOXL'],days)
    action = data['actions']['corporate_actions']
    if any(r['symbol']!='SOXL' for v in action.values() for r in v):
        raise ValueError('WEATHER_MIX_ACTION_IDENTITY')
    events = [r for key in ('forward_splits','reverse_splits') for r in action.get(key,[])]

    def factor(day):
        return math.prod(Fraction(str(r['old_rate']))/Fraction(str(r['new_rate']))
                         for r in events if day<r['ex_date']<=days[-1])

    soxl = {}
    error = Fraction(0)
    for a,b in zip(raw,split,strict=True):
        d = a['session']
        f = factor(d)
        row = {key:a[key]*f for key in ('open','high','low','close')}
        error = max(error,max(abs(row[k]-b[k]) for k in row))
        if error>Fraction(1,200) or b['volume']!=a['volume']/f:
            raise ValueError('WEATHER_MIX_SOXL_UNIT')
        soxl[d] = {k:float(v) for k,v in row.items()}
    cash = {}
    unique = set()
    for r in action.get('cash_dividends',[]):
        d,rate = r['ex_date'],Fraction(str(r['rate']))
        key = d,rate,r.get('foreign'),r.get('special')
        if key in unique:
            continue
        unique.add(key)
        if days[0]<=d<=days[-1]:
            if d not in soxl or rate<0:
                raise ValueError('WEATHER_MIX_BAD_SOXL_DIVIDEND')
            cash[d] = cash.get(d,0.)+float(rate*factor(d))
    market = {s:{r['session']:r for r in prices[s]} for s in (*three.SYMBOLS,'QQQ','SPY')}
    market['SOXL'] = soxl
    distributions = {**dividends,'SOXL':cash,'SPY':{**dividends['SPY'],'2016-03-18':1.049604}}
    rows = long_audit.signal_rows(days,{s:v for s,v in market.items() if s!='SOXL'},distributions)
    warm = three.read(recent.WARMUP)
    path = Path(warm['report']).parent/'signals/SOXX.json'
    hashes[str(path)] = warm['artifacts'][str(path)]
    tr = recent.append_returns(three.read(path)['total_return'],prices['SOXX'],dividends['SOXX'])
    index = {}
    for s in ('QQQ','SPY'):
        p = recent.EARLY/(s+'.json')
        old = [d for d in days if d<=recent.CUT]
        prefix = recent.stitch(s,dict(bars=[r for r in prices[s] if r['session']<=recent.CUT],
                               dividends=distributions[s]),old,p,None)[0]
        index[s] = recent.append_returns(prefix,prices[s],distributions[s])
        hashes[str(p)] = sha(p)
    full = sorted(tr)
    bubble = weather_signals.build(full,tr,*[{d:index[s][d] for d in full} for s in ('QQQ','SPY')],[])['rows']
    sahm_rows = data['sahm']['observations']
    if data['sahm']['count']!=len(sahm_rows) or data['sahm']['offset']!=0:
        raise ValueError('WEATHER_MIX_INCOMPLETE_SAHM')
    observed = sorted((r['realtime_start'],r['date'],float(r['value'])) for r in sahm_rows if r['value']!='.')
    if not observed or len({d for _,d,_ in observed})!=len(observed) or any(a<d for a,d,_ in observed):
        raise ValueError('WEATHER_MIX_SAHM_RELEASE')
    cursor = 0
    sahm = None
    signals = {}
    for i,d in enumerate(days):
        while cursor<len(observed) and observed[cursor][0]<=d:
            sahm = observed[cursor][2]
            cursor+=1
        if d not in rows:
            continue
        signals[d] = {}
        for s,r in rows[d].items():
            tail = [market[s][k]['close'] for k in days[i-199:i+1]]
            above50 = math.fsum(tail[-50:])/50>math.fsum(tail)/200
            signals[d][s] = {**r,'bubble':bubble[d]['bubble_active'],'above50':above50,'sahm':sahm}
    _,_,_,_,_,_,old_series,_ = three.inputs(three.ETF,three.PANEL)
    latest_payload,_ = recent.snapshot()
    rates = old_series['DGS3MO']['rows']+[r for r in macro_rows(latest_payload['DGS3MO'],recent.OVERLAP,recent.END)['rows']
                                          if r['date']>recent.CUT]
    rate_days = [r['date'] for r in rates]
    carry = {d:max(0.,rates[bisect_left(rate_days,days[i-1])-1]['value'])/100
             for i,d in enumerate(days) if d in signals}
    return market,distributions,signals,carry,hashes,dict(
        soxl_sessions=len(soxl),soxl_dividends=len(cash),soxl_splits=events,max_rounding_error=float(error),
        sahm_initial_first=observed[0][0],sahm_initial_last=observed[-1][0])


def replay(symbol, signals, market, distributions, carry, fee, shared_guard):
    days = list(signals)
    cash,quantity = 1.,0.
    asset = state = cold = pending = None
    weak = False
    rows,fills = {},[]
    for i,d in enumerate(days):
        if i:
            gap = (dt.date.fromisoformat(d)-dt.date.fromisoformat(days[i-1])).days
            cash *= 1+carry[d]*gap/365
        if asset:
            cash += quantity*distributions[asset].get(d,0.)
        pre_notional = quantity*market[asset][d]['open'] if asset else 0.
        pre_nav = cash+pre_notional
        skip = False
        if pending:
            name,target,weight,signal_day,tolerance,second_leg = pending
            pending = None
            skip = second_leg
            if asset and asset!=target:
                fills.append(dict(date=d,signal_date=signal_day,asset=asset,amount=-pre_notional,state=name))
                cash += pre_notional*(1-fee)
                asset,quantity = None,0.
                if target:
                    pending = (name,target,weight,signal_day,tolerance,True)
                    skip = True
            elif target:
                p = market[target][d]['open']
                diff = pre_nav*weight-quantity*p
                if abs(diff)>=tolerance*pre_nav:
                    if diff>0:
                        diff = min(diff,cash/(1+fee))
                    cash -= diff+abs(diff)*fee
                    quantity += diff/p
                    asset = target
                    fills.append(dict(date=d,signal_date=signal_day,asset=asset,amount=diff,state=name))
        risk = shared_guard.get(d,False)
        r = signals[d][symbol]
        recession = r['sahm'] is not None and r['sahm']>=.5 and not r['above200'] and not r['above50']
        leverage_gate = risk or r['bubble'] or recession
        if pending and pending[1]=='SOXL' and leverage_gate:
            pending = None
        if not skip or leverage_gate and asset=='SOXL':
            if r['bull'] and r['relative']<0:
                weak = True
            elif (not i or d[:7]!=days[i-1][:7]) and r['relative']>=0:
                weak = False
            previous = state
            state,target,weight = long_audit.decision(symbol,r,weak,state,cold,i,True)
            if recession:
                state,target,weight = 'SAHM',None,0.
            elif target=='SOXL' and r['bubble']:
                state,target,weight = ('BUBBLE',symbol,.5) if r['above200'] and r['above50'] else ('BUBBLE',None,0.)
            if risk and (target=='SOXL' or asset=='SOXL'):
                state,target,weight = 'SHARED',None,0.
            if target!='SOXL':
                cold = i if cold is None or r['flip'] else cold
            else:
                cold = None
            pending = (state,target,weight,d,.20 if state==previous=='NORMAL' else .05,False)
        nav = cash+quantity*market[asset][d]['close'] if asset else cash
        low = cash+quantity*market[asset][d]['low'] if asset else cash
        if not all(math.isfinite(v) and v>0 for v in (pre_nav,nav,low)) or cash<-1e-10 or quantity<0:
            raise ValueError('WEATHER_MIX_LONG_ACCOUNT')
        rows[d] = dict(nav=nav,before_open=pre_nav,low_nav=low,pre_notional=pre_notional,
            asset=asset,state=state,quantity=quantity)
    if not all(x['signal_date']<x['date'] for x in fills):
        raise ValueError('WEATHER_MIX_LONG_EXECUTION_CLOCK')
    return rows,fills
