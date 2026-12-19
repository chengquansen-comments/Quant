"""Pure realized funding cash flows for linear USDT perpetual positions."""
from decimal import Decimal,InvalidOperation


def number(value):
    if isinstance(value,bool):raise ValueError('INVALID_FUNDING_NUMBER')
    try:result=Decimal(str(value))
    except (InvalidOperation,ValueError):raise ValueError('INVALID_FUNDING_NUMBER') from None
    if not result.is_finite():raise ValueError('NONFINITE_FUNDING_NUMBER')
    return result


def cashflow(signed_notional,realized_rate):
    return -number(signed_notional)*number(realized_rate)


def validate_events(payload,symbol,start,end):
    if not isinstance(payload,list):raise ValueError('FUNDING_RESPONSE_NOT_LIST')
    output=[];last=start-1
    for row in payload:
        stamp=row.get('fundingTime')
        if row.get('symbol')!=symbol or type(stamp) is not int or not start<=stamp<=end or stamp<=last:
            raise ValueError('FUNDING_IDENTITY_TIME_OR_ORDER')
        rate=number(row['fundingRate']);value=row.get('markPrice')
        mark=None if value in (None,'') else number(value)
        if mark is not None and mark<=0:raise ValueError('INVALID_SETTLEMENT_MARK')
        output.append(dict(symbol=symbol,funding_time=stamp,rate=str(rate),settlement_mark=str(mark) if mark is not None else None))
        last=stamp
    return output


def settle(events,notionals_at_settlement):
    rows=[];last=-1;total=Decimal(0)
    for e in events:
        stamp=e['funding_time']
        if type(stamp) is not int or stamp<=last:raise ValueError('UNSORTED_FUNDING_EVENTS')
        if stamp not in notionals_at_settlement:raise ValueError('UNKNOWN_POSITION_AT_SETTLEMENT')
        notional=number(notionals_at_settlement[stamp]);amount=cashflow(notional,e['rate']);total+=amount
        rows.append(dict(funding_time=stamp,signed_notional=str(notional),rate=e['rate'],cashflow=str(amount)))
        last=stamp
    return dict(total_cashflow=str(total),events=rows)
