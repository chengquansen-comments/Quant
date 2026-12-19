"""Pure SOXX research-unit reconstruction from immutable raw/split observations."""
import collections
import datetime as dt
from fractions import Fraction
import math
from zoneinfo import ZoneInfo

FIELDS=(('o','open'),('h','high'),('l','low'),('c','close'))
HALF_CENT=Fraction(1,200)


def _day(value):
    if not isinstance(value,str) or dt.date.fromisoformat(value).isoformat()!=value:
        raise ValueError('INVALID_SOXX_DATE')
    return value


def _number(value,positive=False):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
        raise ValueError('INVALID_SOXX_NUMBER')
    if value<0 or positive and value<=0:raise ValueError('NONPOSITIVE_SOXX_VALUE')
    return Fraction(str(value))


def _action_number(value,positive=False):
    if isinstance(value,bool):raise ValueError('INVALID_SOXX_ACTION_NUMBER')
    try:result=Fraction(str(value))
    except (ValueError,ZeroDivisionError):raise ValueError('INVALID_SOXX_ACTION_NUMBER') from None
    if result<0 or positive and result<=0:raise ValueError('INVALID_SOXX_ACTION_NUMBER')
    return result


def _bars(rows,expected_days):
    if not isinstance(rows,list):raise ValueError('INVALID_SOXX_BARS')
    output=[]
    for row in rows:
        if not isinstance(row,dict) or not isinstance(row.get('t'),str):raise ValueError('INVALID_SOXX_BAR')
        stamp=dt.datetime.fromisoformat(row['t'].replace('Z','+00:00'))
        if stamp.tzinfo is None:raise ValueError('SOXX_BAR_TIMEZONE_REQUIRED')
        day=stamp.astimezone(ZoneInfo('America/New_York')).date().isoformat()
        values={name:_number(row[key],True) for key,name in FIELDS}
        if not values['low']<=min(values['open'],values['close'])<=max(values['open'],values['close'])<=values['high']:
            raise ValueError('INVALID_SOXX_OHLC')
        output.append(dict(session=day,**values,volume=_number(row['v'])))
    if [r['session'] for r in output]!=expected_days:raise ValueError('SOXX_CALENDAR_OR_ORDER_MISMATCH')
    return output


def prepare(raw_inputs,expected_days,end='2026-10-14'):
    """Return precise split-unit bars, same-unit dividends, and a close-based TR index."""
    _day(end)
    if not isinstance(expected_days,(list,tuple)) or not expected_days:raise ValueError('EMPTY_SOXX_CALENDAR')
    days=[_day(d) for d in expected_days]
    if days!=sorted(set(days)) or days[-1]>end:raise ValueError('INVALID_SOXX_CALENDAR')
    if not isinstance(raw_inputs,dict):raise ValueError('INVALID_SOXX_INPUT')
    if any(not isinstance(raw_inputs.get(k),dict) for k in ('raw','split')):raise ValueError('INVALID_SOXX_PRICE_CONTAINER')
    raw=_bars(raw_inputs.get('raw',{}).get('SOXX'),days)
    published=_bars(raw_inputs.get('split',{}).get('SOXX'),days)
    actions=raw_inputs.get('actions')
    if not isinstance(actions,dict):raise ValueError('INVALID_SOXX_ACTIONS')
    splits=[];cash=[];seen_ids=set();economic={};duplicates=[];ignored=[];split_dates={}
    for kind,rows in actions.items():
        if kind not in ('cash_dividends','forward_splits','reverse_splits') or not isinstance(rows,list):
            raise ValueError('UNKNOWN_SOXX_ACTION_KIND')
        for row in rows:
            if not isinstance(row,dict):raise ValueError('INVALID_SOXX_ACTION')
            if row.get('symbol')!='SOXX':continue
            day=_day(row.get('ex_date'));identifier=row.get('id')
            if not isinstance(identifier,str) or not identifier or identifier in seen_ids:raise ValueError('DUPLICATE_OR_INVALID_SOXX_ACTION_ID')
            seen_ids.add(identifier)
            if day>end:
                ignored.append(dict(kind=kind,id=identifier,date=day));continue
            if days[0]<=day<=days[-1] and day not in days:raise ValueError('SOXX_ACTION_NOT_ON_SESSION')
            if kind=='cash_dividends':
                amount=_action_number(row.get('rate'))
                key=(kind,day,amount,row.get('foreign'),row.get('special'))
                item=dict(date=day,rate=amount,id=identifier)
            else:
                old=_action_number(row.get('old_rate'),True);new=_action_number(row.get('new_rate'),True)
                factor=old/new
                if (kind=='forward_splits' and factor>=1) or (kind=='reverse_splits' and factor<=1):
                    raise ValueError('SOXX_SPLIT_DIRECTION_MISMATCH')
                key=(kind,day,old,new);item=dict(date=day,factor=factor,old=old,new=new,id=identifier)
                signature=(kind,old,new)
                if day in split_dates and split_dates[day]!=signature:raise ValueError('CONFLICTING_SOXX_SPLITS')
                split_dates[day]=signature
            if key in economic:
                duplicates.append(dict(kind=kind,date=day,kept=economic[key],duplicate=identifier));continue
            economic[key]=identifier
            (cash if kind=='cash_dividends' else splits).append(item)
    def factor(day):
        return math.prod((x['factor'] for x in splits if day<x['date']<=end),start=Fraction(1))
    bars=[];closes={};legacy=collections.Counter();maximum=Fraction(0);nonzero=0;cent_fields=0;exact_fields=0
    for r,s in zip(raw,published):
        f=factor(r['session']);values={}
        for _,name in FIELDS:
            expected=r[name]*f;error=abs(s[name]-expected);maximum=max(maximum,error);nonzero+=bool(error)
            if error>HALF_CENT:raise ValueError('SOXX_PRICE_PRECISION_MISMATCH:'+r['session']+':'+name)
            if f==1:
                if s[name]!=r[name]:raise ValueError('SOXX_UNADJUSTED_PRICE_CHANGED:'+r['session']+':'+name)
                exact_fields+=1
            else:
                if (s[name]*100).denominator!=1:raise ValueError('SOXX_PUBLISHED_SPLIT_PRECISION_CHANGED')
                cent_fields+=1
            if abs(float(s[name])/float(r[name])/float(f)-1)>1e-4:legacy[name]+=1
            values[name]=float(expected)
        volume=r['volume']/f
        if s['volume']!=volume:raise ValueError('SOXX_VOLUME_UNIT_MISMATCH:'+r['session'])
        closes[r['session']]=r['close']*f
        bars.append(dict(session=r['session'],**values,volume=float(volume)))
    exact_dividends={}
    for event in cash:
        if event['date'] in closes:
            exact_dividends[event['date']]=exact_dividends.get(event['date'],Fraction(0))+event['rate']*factor(event['date'])
    total_return={};index=100.;previous=None
    for day in days:
        if previous is not None:index*=float((closes[day]+exact_dividends.get(day,Fraction(0)))/previous)
        if not math.isfinite(index) or index<=0:raise ValueError('INVALID_SOXX_TOTAL_RETURN_INDEX')
        total_return[day]=index;previous=closes[day]
    audit=dict(status='PASS_RECONSTRUCTED_SOXX_RESEARCH_INPUT',symbol='SOXX',first=days[0],last=days[-1],unit_basis_end=end,
        sessions=len(days),calendar_exact=True,ohlc_fields_checked=4*len(days),volume_fields_checked=len(days),
        acceptance='Exact raw times effective split factor; published split must lie within half-cent precision interval',
        maximum_absolute_price_difference=str(maximum),maximum_absolute_price_difference_usd=float(maximum),
        published_cent_precision_fields=cent_fields,exact_passthrough_fields=exact_fields,nonzero_price_precision_differences=nonzero,
        legacy_relative_error_exceptions=sum(legacy.values()),legacy_relative_error_field_counts=dict(legacy),
        effective_splits=[dict(id=x['id'],ex_date=x['date'],old_rate=str(x['old']),new_rate=str(x['new'])) for x in sorted(splits,key=lambda x:x['date'])],
        ignored_after_end_actions=ignored,economic_duplicates=duplicates,cash_entitlements=len(cash),dividend_dates_in_window=len(exact_dividends),
        total_return_start=100.,total_return_convention='Close-to-close with same-unit ex-date distributions; first close is the index anchor',
        historical_pit=False,issuer_distribution_history_independently_verified=False,
        limitations=['Current provider snapshots, not historical first-visible versions.',
                     'All issuer distributions have not been independently checked event by event.'])
    return dict(bars=bars,dividends={d:float(v) for d,v in exact_dividends.items()},total_return=total_return,audit=audit)
