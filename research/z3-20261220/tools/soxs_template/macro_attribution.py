"""Pure interval comparisons of complete accounts; never order-price causal alpha."""
import bisect
import datetime as dt
import math


def attribute(reference_account,candidate_account,events,start):
    """Partition close-to-close returns; signal-day closes are interval boundaries."""
    def date(value):
        if not isinstance(value,str) or dt.date.fromisoformat(value).isoformat()!=value:
            raise ValueError('INVALID_ATTRIBUTION_DATE')
        return value

    def number(value,positive=False):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or (positive and value<=0):
            raise ValueError('INVALID_ATTRIBUTION_VALUE')
        return value

    accounts=(reference_account,candidate_account);ledgers=[];calendars=[]
    for account in accounts:
        if (not isinstance(account,dict) or account.get('status')!='PASS_PRICE_PROXY'
            or not isinstance(account.get('ledger'),list) or not account['ledger']
            or not isinstance(account.get('fills'),list)):
            raise ValueError('ATTRIBUTION_REQUIRES_COMPLETE_SOLVENT_ACCOUNTS')
        rows=account['ledger']
        if not all(isinstance(r,dict) for r in rows):raise ValueError('INVALID_ATTRIBUTION_LEDGER')
        days=[date(r.get('date')) for r in rows];day_set=set(days)
        if days!=sorted(set(days)):raise ValueError('UNSORTED_ATTRIBUTION_LEDGER')
        for row in rows:
            nav=number(row.get('nav'),True);low=number(row.get('intraday_low_nav'),True)
            if low>nav+1e-8*max(1.,nav):raise ValueError('INVALID_INTRADAY_NAV')
        if not math.isclose(rows[0]['nav'],20000.,rel_tol=0.,abs_tol=1e-8):
            raise ValueError('ATTRIBUTION_INITIAL_EQUITY_NOT_20000')
        previous=''
        for fill in account['fills']:
            if not isinstance(fill,dict) or not isinstance(fill.get('reason'),str) or not fill['reason']:
                raise ValueError('INVALID_ATTRIBUTION_FILL')
            signal=date(fill.get('signal_date'));execution=date(fill.get('execution_date'))
            if signal not in day_set or execution not in day_set or signal>=execution or execution<previous:
                raise ValueError('INVALID_ATTRIBUTION_FILL_DATES')
            quantity=number(fill.get('quantity'));number(fill.get('execution_price'),True);fee=number(fill.get('fee'))
            if quantity==0 or fee<0:raise ValueError('INVALID_ATTRIBUTION_FILL')
            previous=execution
        ledgers.append(rows);calendars.append(days)
    if calendars[0]!=calendars[1]:raise ValueError('ATTRIBUTION_DATE_MISMATCH')
    days=calendars[0];first=bisect.bisect_left(days,date(start));last=len(days)-1
    if first>last:raise ValueError('EMPTY_ATTRIBUTION_WINDOW')
    lookup={d:i for i,d in enumerate(days)};episodes=[];previous='';extra={}
    fills=candidate_account['fills']
    if not isinstance(events,list):raise ValueError('INVALID_ATTRIBUTION_EVENTS')
    for event in events:
        if not isinstance(event,dict):raise ValueError('INVALID_ATTRIBUTION_EVENT')
        day=date(event.get('date'));kind=event.get('event')
        if day not in lookup or day<previous:raise ValueError('INVALID_ATTRIBUTION_EVENT_DATES')
        if not isinstance(kind,str) or 'BLOCKED' in kind or 'UNKNOWN' in kind:
            raise ValueError('UNKNOWN_MACRO_ATTRIBUTION_INPUT')
        previous=day
        if kind=='MACRO_ENTER':
            if episodes and (episodes[-1]['exit'] is None or episodes[-1]['exit']>=lookup[day]):
                raise ValueError('OVERLAPPING_MACRO_RISK')
            episodes.append(dict(entry=lookup[day],exit=None))
        elif kind=='MACRO_EXIT':
            if not episodes or episodes[-1]['exit'] is not None or lookup[day]<=episodes[-1]['entry']:
                raise ValueError('MACRO_EXIT_WITHOUT_OPEN_RISK')
            episodes[-1]['exit']=lookup[day]
        elif kind=='MACRO_COVER_FILLED':
            if not episodes or episodes[-1]['exit'] is not None:
                raise ValueError('MACRO_EXTRA_COVER_WITHOUT_OPEN_RISK')
            extra[day]=extra.get(day,0.)+number(event.get('quantity'),True)
    for day,quantity in extra.items():
        actual=sum(-f['quantity'] for f in fills if f['execution_date']==day and f['reason']=='MACRO_COVER' and f['quantity']<0)
        if actual+1e-9<quantity:raise ValueError('MACRO_EXTRA_COVER_WITHOUT_FILL')
    for fill in fills:
        if fill['reason']=='MACRO_COVER' and (fill['quantity']>=0 or fill['execution_date'] not in extra):
            raise ValueError('MACRO_COVER_WITHOUT_EXTRA_FILL_EVIDENCE')
        if fill.get('restore_origin')=='MACRO' and (fill['reason']!='RESTORE' or fill['quantity']<=0):
            raise ValueError('INVALID_MACRO_RESTORE_FILL')

    daily=[]
    for i in range(first,last+1):
        values=[]
        for rows in ledgers:
            initial=rows[i-1]['nav'] if i else 20000.
            value=rows[i]['nav']/initial-1
            if not math.isfinite(value) or value<=-1:raise ValueError('INVALID_ATTRIBUTION_DAILY_RETURN')
            values.append(value)
        daily.append(tuple(values))
    labels=[('outside',None)]*len(daily);boundaries=[]
    for episode_id,episode in enumerate(episodes,1):
        entry,exit=episode['entry'],episode['exit']
        boundaries.append(('risk',episode_id,entry,last if exit is None else exit,exit is None))
        if exit is not None:
            end=episodes[episode_id]['entry']-1 if episode_id<len(episodes) else last
            boundaries.append(('recovery',episode_id,exit,end,episode_id==len(episodes)))
    segments=[]

    def measure(kind,episode_id,lower,upper,open_end=False):
        left=max(first,lower+1);right=min(last,upper)
        if right<left and lower<first:return None
        if right<left:right=lower
        indices=range(left,right+1);anchor=left-1;result={}
        for name,rows in zip(('reference','candidate'),ledgers):
            initial=rows[anchor]['nav'] if anchor>=0 else 20000.
            result[name]=dict(start_nav=initial,end_nav=rows[right]['nav'],
                compound_return=rows[right]['nav']/initial-1,
                min_close_nav_ratio=min([1.]+[rows[i]['nav']/initial for i in indices]),
                min_intraday_nav_ratio=min([1.]+[rows[i]['intraday_low_nav']/initial for i in indices]))
        differences=[daily[i-first][1]-daily[i-first][0] for i in indices]
        relative=math.fsum(math.log1p(daily[i-first][1])-math.log1p(daily[i-first][0]) for i in indices)
        covered=set(days[left:right+1])
        return dict(kind=kind,episode=episode_id,signal_start=days[lower] if lower>=0 else None,
            signal_end=days[upper],open_end=open_end,start_boundary=days[anchor] if anchor>=0 else None,
            covered_start=days[left] if left<=right else None,covered_end=days[right] if left<=right else None,
            days=max(0,right-left+1),**result,
            relative_log_contribution=relative,
            diagnostics=dict(reference_loss_days=sum(daily[i-first][0]<0 for i in indices),
                loss_day_return_difference_sum=math.fsum(v for i,v in zip(indices,differences) if daily[i-first][0]<0),
                reference_profit_days=sum(daily[i-first][0]>0 for i in indices),
                profit_day_return_difference_sum=math.fsum(v for i,v in zip(indices,differences) if daily[i-first][0]>0)),
            macro_extra_cover_fills=sum(d in covered for d in extra),
            macro_extra_cover_quantity=math.fsum(q for d,q in extra.items() if d in covered),
            macro_restore_fills=sum(f['execution_date'] in covered and f.get('restore_origin')=='MACRO' for f in fills),
            macro_restore_quantity=math.fsum(f['quantity'] for f in fills if f['execution_date'] in covered and f.get('restore_origin')=='MACRO'))

    for kind,episode_id,lower,upper,open_end in boundaries:
        for i in range(max(first,lower+1),min(last,upper)+1):
            if labels[i-first][0]!='outside':raise ValueError('OVERLAPPING_ATTRIBUTION_INTERVALS')
            labels[i-first]=(kind,episode_id)
        segment=measure(kind,episode_id,lower,upper,open_end)
        if segment is not None:segments.append(segment)
    cursor=0
    while cursor<len(labels):
        if labels[cursor][0]!='outside':cursor+=1;continue
        end=cursor
        while end+1<len(labels) and labels[end+1][0]=='outside':end+=1
        segments.append(measure('outside',None,first+cursor-1,first+end))
        cursor=end+1
    segments.sort(key=lambda r:r['covered_start'] or r['start_boundary'])
    total=measure('total',None,first-1,last)
    expected=math.log(total['candidate']['end_nav']/total['candidate']['start_nav'])-math.log(total['reference']['end_nav']/total['reference']['start_nav'])
    error=math.fsum(s['relative_log_contribution'] for s in segments)-expected
    if not math.isclose(error,0.,rel_tol=0.,abs_tol=1e-10):raise ValueError('ATTRIBUTION_LOG_IDENTITY_FAILED')
    outside=[s for s in segments if s['kind']=='outside']
    return dict(status='PASS_ACCOUNT_PATH_ATTRIBUTION',segments=segments,total=total,
        outside_summary=dict(days=sum(s['days'] for s in outside),
            relative_log_contribution=math.fsum(s['relative_log_contribution'] for s in outside),
            reference_return=math.expm1(math.fsum(math.log1p(s['reference']['compound_return']) for s in outside)),
            candidate_return=math.expm1(math.fsum(math.log1p(s['candidate']['compound_return']) for s in outside))),
        log_identity_error=error,
        interpretation='FULL_ACCOUNT_PATH_COMPARISON; DAILY_RETURN_DIFFERENCES_ARE_DIAGNOSTIC_NOT_CAUSAL_ALPHA')
