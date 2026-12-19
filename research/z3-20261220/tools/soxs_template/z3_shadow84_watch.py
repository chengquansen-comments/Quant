"""Forward-only quote snapshots and paired fill reconciliation. No order submission."""
from .z3_shadow84 import *
from . import z3_shadow84 as sh

def schedule(rows,stage,ms):
    ensure(stage in ('first','opening'),'未知阶段')
    openers={}
    if stage=='first':
        latest={}
        for r in rows:
            if r['kind']!='review':continue
            data=r['value'];day=data['target']['day']
            start=q.periods('crypto',date.fromisoformat(day))[1]
            if r['recorded_ms']<=start and start-4*q.HOUR<=data['account_ms']<=start:latest[day]=data
        for day,review in latest.items():
            for o in review['quotes']:
                if o['symbol'] in real.SYMS:
                    item={k:o[k] for k in ('symbol','signal_date','side','quantity','reduce_only','tick','lot','limit','anchor','reason','rate','start','end','opening','open_limit')}
                    openers[day+'/'+o['symbol']]=item
    else:
        for r in rows:
            if r['kind']=='first' and r['value']['opening'] and r['value']['book_valid']:
                src=r['value']
                item={k:src[k] for k in ('symbol','signal_date','side','quantity','reduce_only','tick','lot','anchor','reason','rate','start','end','opening','open_limit')}
                item.update(limit=src['open_limit'],conditional=True)
                openers[r['key']]=item
    known={r['key'] for r in rows if r['kind']==stage}
    field='start' if stage=='first' else 'opening'
    return {k:o for k,o in openers.items() if k not in known and ms-3600000<=o[field]<=ms+300000}
def observe(stage):
    verify()
    rows=read_events()
    tasks=schedule(rows,stage,now())
    if not tasks:return dict(status='无对应计划或已记录',stage=stage,count=0)
    proxy()
    when=next(iter(tasks.values()))['start' if stage=='first' else 'opening']
    ensure(all(v['start' if stage=='first' else 'opening']==when for v in tasks.values()),'计划时钟不一致')
    if when-now()>14000:time.sleep((when-now()-14000)/1000)
    offset=clock_offset()
    if when>now()+offset:time.sleep((when-now()-offset+30)/1000)
    def take(o):
        for _ in range(3):
            v=snapshot(o,offset)
            if v['book_valid'] and v['book']['time']>=when:break
        if not v['book_valid'] or not when<=v['book']['time']<=v['observed']<when+60000:
            v=pair(o,None,now()+offset)
        if stage=='opening':
            # A paired-model conditional price, not an instruction to replace a real order.
            v['original_usdt']=v['shadow_usdt']=None
        return v
    with ThreadPoolExecutor(4) as pool:
        observed=list(pool.map(take,tasks.values()))
    for k,o in zip(tasks,observed):append(stage,k,o)
    return dict(stage=stage,count=len(tasks),valid=sum(o['book_valid'] for o in observed),observations=observed)
def simulate(first,opening,bars,policy,share):
    qty=D(first['quantity']);lot=D(first['lot']);left=qty
    notional=D(0);pieces=[]
    for stage in (first,opening):
        if left==0 or stage is None:break
        if not stage['book_valid']:return None
        price=D(stage[policy])
        start=(stage['observed']//60000*60000-first['start'])//60000
        stop=((first['opening'] if stage is first and first['opening'] else first['end'])-first['start'])//60000
        ensure(0<=start<stop<=len(bars),'分钟窗口不完整')
        part=real.filled(bars[start:stop],first['side'],float(price),float(left),float(lot),share)
        fill=min(left,D(round(part/float(lot)))*lot)
        pieces.append(dict(limit=str(price),requested=str(left),filled=str(fill),usdt=str(fill*price)))
        left-=fill;notional+=fill*price
    return dict(filled=str(qty-left),left=str(left),usdt=str(notional),stages=pieces)
def settle():
    verify();proxy()
    rows=read_events()
    opening={r['key']:r['value'] for r in rows if r['kind']=='opening'}
    known={r['key'] for r in rows if r['kind']=='settle'}
    result=[]
    for r in rows:
        if r['kind']!='first' or r['key'] in known:continue
        first=r['value'];key=r['key']
        if first['end']+60000>now():continue
        op=opening.get(key)
        value=dict(status='缺报价，不计入配对',simulated=True)
        if first['book_valid']:
            bars=real.klines(first['symbol'],first['start'],first['end'])
            digest=textsha(bars.tobytes())
            path=PRIVATE/'bars'/(digest+'.npy')
            path.parent.mkdir(exist_ok=True,parents=True)
            if not path.exists():real.np.save(path,bars,allow_pickle=False)
            value.update(bars_sha256=digest,move=float(bars[-1,3]/bars[0,0]-1))
            stub=op if op else {'book_valid':False} if first['opening'] else None
            for name,share in [('main',.01),('stress',.005)]:
                v={tag:simulate(first,stub,bars,tag,share) for tag in ('original','shadow')}
                if all(v.values()):v['delta_qty']=str(D(v['shadow']['filled'])-D(v['original']['filled']))
                value[name]=v
            if all('delta_qty' in value[t] for t in ('main','stress')):value['status']='配对模拟完成'
        result.append(append('settle',key,value))
    return result
def reconcile(links=None):
    # IDs come from the local operator's verified execution receipts, never guessed by price.
    verify()
    rows=read_events()
    initial={r['key']:r['value'] for r in rows if r['kind']=='first'}
    previous={r['key']:r['value'] for r in rows if r['kind']=='link'}
    incoming={} if links is None else links
    wanted={**previous,**incoming}
    used=set()
    for key,ids in wanted.items():
        ensure(key in initial and isinstance(ids,list) and ids,'无首挂记录或委托号')
        ensure(key not in previous or ids[:len(previous[key])]==previous[key],'已核验订单不可移除')
        for oid in ids:
            pair=(initial[key]['symbol'],str(oid))
            ensure(pair not in used and str(oid).isdigit(),'订单重复')
            used.add(pair)
    if not wanted:return []
    client=real.sync()
    out=[]
    for key,ids in wanted.items():
        first=initial[key];live=[]
        last=next((r['value'] for r in reversed(rows) if r['kind']=='actual' and r['key']==key),None)
        if previous.get(key)==ids and last and last['terminal']:continue
        for oid in ids:
            row=real.lookup(client,first['symbol'],oid)
            ensure(row and row['side']==first['side'] and row['timeInForce']=='GTX' and first['start']<=row['time']<first['end'],'订单未验证或日期不符')
            live.append({k:row[k] for k in ('symbol','orderId','price','origQty','executedQty','cumQuote','time','updateTime','status')})
        matched=sum(D(v['executedQty']) for v in live)
        ensure(matched<=D(first['quantity']),'实收量超过检阅量，需复核身份')
        if previous.get(key)!=ids:append('link',key,ids)
        total=sum(D(v['cumQuote']) for v in live)
        pending=[q for q in live if q['status'] not in real.ENDSTATES]
        aligned=bool(len(live)==1 and first['book_valid'] and D(live[0]['origQty'])==D(first['quantity']) and D(live[0]['price'])==D(first['original']) and first['start']<=live[0]['time']<first['start']+60000)
        value=dict(orders=live,aligned_first=aligned,filled=str(matched),cum_quote=str(total),terminal=not pending,
            open_qty=str(sum(D(q['origQty'])-D(q['executedQty']) for q in pending)),
            open_usdt=str(sum((D(q['origQty'])-D(q['executedQty']))*D(q['price']) for q in pending)))
        last=next((r['value'] for r in reversed(rows) if r['kind']=='actual' and r['key']==key),None)
        if last!=value:append('actual',key,value)
        out.append(dict(key=key,**value))
    return out
def status():
    reg=verify()
    rows=read_events();groups={}
    expected={o['signal_date']+'/'+o['symbol'] for r in rows if r['kind']=='review' for o in r['value']['quotes'] if o['symbol'] in real.SYMS and r['recorded_ms']<=o['start']<now()-60000}
    for r in rows:
        if r['kind'] in ('first','opening','settle','actual'):
            groups.setdefault(r['key'],{})[r['kind']]=r['value']
    for k,g in groups.items():
        actual=g.get('actual')
        g['verified_difference']=None
        g['note']='待核实单或模拟尚未完成'
        if actual and actual['terminal'] and 'settle' in g and g['settle']['status']=='配对模拟完成':
            g['verified_difference']={c:dict(shadow_minus_real_qty=str(D(g['settle'][c]['shadow']['filled'])-D(actual['filled'])),
             original_sim_minus_real_qty=str(D(g['settle'][c]['original']['filled'])-D(actual['filled']))) for c in ('main','stress')}
            g['note']='影子为模拟。实际订单单独核对提交时间、价格、数量及撤单时点，差异不代表改价收益。'
    return dict(strategy=reg['strategy'],since=reg['selected_at'],reviews=sum(r['kind']=='review' for r in rows),tracked=len(groups),missed_snapshots=sorted(expected-{k for k,g in groups.items() if g.get('first',{}).get('book_valid')}),paired=sum(g['verified_difference'] is not None for g in groups.values()),orders_enabled=False,records=groups)
if __name__=='__main__':
    action=sys.argv[1] if len(sys.argv)>1 else 'status'
    if action in ('first','opening'):out=observe(action)
    elif action=='settle':out=dict(settled=settle(),actual=reconcile())
    elif action=='link':out=reconcile(read_json(Path(sys.argv[2])))
    elif action=='status':out=status()
    else:raise ValueError('未知动作')
    print(json.dumps(out,ensure_ascii=False,indent=2))

