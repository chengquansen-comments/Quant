"""R only. Carry inventory obligations through the short-side block; no special refill."""
def relative(prices,ends,initial=(None,None,False,False)):
    goal,restore,active,was_risk=initial
    def apply(day,price,qty,nav,order,state):
        nonlocal goal,restore,active,was_risk
        if state['risk'] and not was_risk:
            restore=max(0.,state.get('entry_shares',qty))
        was_risk=state['risk']
        if order and order['reason']=='RESTORE' and restore is not None:
            room=restore-max(0.,qty)
            order=dict(order,quantity=min(room,order['quantity'])) if room>0 else None
            restore=None
        weak=prices[day]['relative_weak']
        if weak or weak is None:
            if weak and not active:active=True;goal=qty
            return None if order and order['quantity']>0 else order
        if active:
            active=False
            if qty>=goal:goal=None
        if goal is not None:
            if order and order['reason']=='RESTORE':order=None
            if not state['risk'] and day in ends and qty>=goal:goal=None
        return order
    return apply

def model(inventory,action,forecasts,prices,ends,days,first,trace):
    assert action=='cut25'
    weeks=set(ends)
    # Only pre-activation days can use the legacy restoration permission.
    allowed={d:{'base_restore_allowed':True}for d in weeks if d<first and prices.get(d,{}).get('base_restore_allowed',False)}
    feed={}
    base=inventory(dict(action='cut25_half',source='ML'),feed,allowed,set(days))
    index={d:i for i,d in enumerate(days)}
    expiry=None;reset=True
    def apply(d,p,q,nav,order,state):
        nonlocal expiry,reset
        row=forecasts.get(d);trigger=False
        if row is not None:
            if row.get('fit_before',d)>d:raise ValueError('future model')
            floor=row.get('threshold');gain=row['cut_gain']
            reset=floor is None or gain<=0
            trigger=floor is not None and d in weeks and gain>floor and row['tail_loss']>=.10
        clear=expiry is None or index[d]>=expiry
        feed[d]=dict(known=True,trigger=trigger if expiry is None else not clear,clear=clear,reset=reset)
        before=len(base.events)
        value=base(d,p,q,nav,order,state)
        del feed[d]
        for event in base.events[before:]:
            if event['event']=='MACRO_ENTER':expiry=index[d]+20
            if event['event']=='MACRO_EXIT':expiry=None
            trace.append((d,event['event']))
        return value
    apply.events=base.events
    return apply
