"""User-designated Z3.V18 quote reference. Read-only, no submission API."""
import argparse
import json
from datetime import datetime, date
from decimal import Decimal as D, ROUND_FLOOR
from pathlib import Path
from . import z3_shadow84 as sh, z3_shadow84_watch as watch
from .backtest_catalog import read_json, catalog_lock
from tools.data_center.storage import atomic_write, canonical

q, ensure, official = sh.q, sh.ensure, sh.official
ID = 'Z3.V18-u50@0.1.0'
ACTIVE = sh.REG / 'active_z3_review_execution.json'
RECORD = sh.REG / 'Z3.V18-u50-v0.1.0.json'
FAMILY = q.ROOT / 'research' / 'z3-priorityflip_20261223'
ENTRY = 'tools.soxs_template.z3_execution_v18'
KIND = 'z3-review-execution'
POLICY = dict(entry_multiplier='0.30', min_depth='0.001', max_depth='0.02',
              raise_fraction='0.50', trim_fraction='0.25', exit_fraction='0.50',
              weight_epsilon='1e-12', expiry_hours=24, weekend_roll=False,
              first_beijing='08:00', crypto_close='20:00 UTC', opening_base='0.005',
              opening_verified_remainder_only=True, v7='unchanged')

def pointer():
    return dict(id=KIND, strategy=ID, version='0.1.0', parent=sh.PARENT, shadow=sh.STRATEGY,
                record=RECORD.name, sha256=q.digest(RECORD), entry_point=ENTRY,
                read_only=True, orders_enabled=False, auto_promote=False)

def evidence():
    paths = [official.ACTIVE, official.RECORD, sh.ACTIVE, sh.RECORD, q.ACTIVE,
             Path(__file__), Path(sh.__file__), Path(watch.__file__)]
    for name in ['z3-priorityflip', 'z3-v18-origins', 'z3-v25-restore', 'z3-v29-expiry']:
        folder = FAMILY.parent / (name + '_20261223')
        paths.extend(folder / f for f in sh.study.z.pool.shared.old.verified(folder))
    proto = read_json(FAMILY / 'protocol.json')
    engine = Path(__file__).with_name('z3_priorityflip.py')
    ensure(proto['variants'][ID] == [18, 50] and q.digest(engine) == proto['data_visibility']['code'],
           'V18 源规则与冻结版本不匹配')
    paths.append(engine)
    return {p.relative_to(q.REPO).as_posix():q.digest(p) for p in paths}

def promote():
    # Explicit manual action only. No import or review changes a registration.
    if ACTIVE.exists():
        return verify()
    t = sh.targets()
    q.verify_model()
    ensure(read_json(q.ACTIVE) == q.registration(), '原报价登记有变')
    hashes = evidence()
    info = read_json(FAMILY / 'results.json')
    decision = info['audits'][ID]['decision']
    check = read_json(FAMILY.parent/'z3-v18-origins_20261223/results.json')
    ensure(check['audits'][ID]['decision'] == decision, '两轮审计不一致')
    rec = dict(id=KIND, strategy=ID, version='0.1.0', parent=sh.PARENT, shadow=sh.STRATEGY,
               name='V18 分级首次建仓与主动加仓正式只读报价', entry_point=ENTRY,
               status='USER_DESIGNATED_OFFICIAL_READ_ONLY', selection='用户直接指定晋升',
               selected_at=datetime.now(q.BEIJING).isoformat(), last_verified_close=t['day'],
               previous_policy=q.POLICY, read_only=True, orders_enabled=False, auto_promote=False,
               parameters=POLICY, validation=dict(standard='z2-robustness@1.0.0',
                   qualified=False, independent_forward='待验证', historical=decision),
               evidence=hashes)
    with catalog_lock(sh.REG):
        if not ACTIVE.exists():
            if RECORD.exists():
                old=read_json(RECORD)
                ensure({**old,'selected_at':rec['selected_at']}==rec,'已有其他登记，停止覆盖')
            else:
                official.ready.put_new(RECORD,rec)
            atomic_write(ACTIVE,canonical(pointer()))
    return verify()

def verify():
    ensure(read_json(ACTIVE)==pointer(), 'V18 活动登记或摘要不符')
    rec=read_json(RECORD)
    ensure(rec['strategy']==ID and rec['id']==KIND and rec['parent']==sh.PARENT
           and rec['shadow']==sh.STRATEGY and rec['parameters']==POLICY
           and rec['status']=='USER_DESIGNATED_OFFICIAL_READ_ONLY'
           and rec['read_only'] is True and rec['orders_enabled'] is False
           and rec['auto_promote'] is False and rec['validation']['qualified'] is False,
           'V18 身份、边界或审计记录异常')
    sh.verify()
    for path,h in rec['evidence'].items():
        ensure(q.digest(q.REPO/path)==h, 'V18 证据校验失败 '+path)
    return rec

def classify(order,target):
    symbol=order['symbol']
    if symbol not in sh.real.SYMS:
        ensure(symbol in q.SYMBOLS['V7'],'未识别标的')
        return 'V7 原规则'
    ensure(order['side'] in ('BUY','SELL'),'方向无效')
    if order['side']=='SELL':
        ensure(order['reduce_only'] is True,'加密卖出仅允许减多')
        return sh.grade(symbol,'SELL',True,target)[0]
    ensure(order['reduce_only'] is False,'加密买入仅处理非减仓多头')
    j=sh.real.SYMS.index(symbol)
    ensure(target['weights'][j]>0,'目标已为零，不能新增多头')
    ensure('position_quantity' in order,'缺少已核实的该币多头实仓数量')
    qty=D(str(order['position_quantity']))
    ensure(qty.is_finite() and qty>=0,'实仓未核实或有空头')
    if not qty:return '首次建仓'
    return '主动加仓' if target['weights'][j]>target['prior'][j]+1e-12 else '漂移补仓'

def price(row,ctx,amount=None):
    # Always bind to the very same paired snapshot, never a second book.
    qty=D(str(amount if amount is not None else row['quantity']))
    tick=D(row['tick'])
    ensure(qty.is_finite() and 0<qty<=D(row['quantity']) and qty%D(row['lot'])==0,'余量或手数异常')
    out=dict(policy=ID,category=ctx['category'],quantity=str(qty),
             v18=None,v18_usdt=None,orders_enabled=False)
    if not row.get('book_valid') or row.get('book') is None:
        return dict(out,state='盘口待核')
    fields=('symbol','side','quantity','reduce_only','tick','limit','rate')
    paired=sh.pair({k:row[k] for k in fields},row['book'],row['observed'])
    ensure(all(paired[k]==row[k] for k in ('original','shadow')),'对照报价不匹配')
    v=D(row['shadow'])
    if ctx['category']=='首次建仓':
        if not ctx.get('slow_limit'):return dict(out,state='三日波动待核')
        v=min(v,D(ctx['slow_limit']))
    elif ctx['category']=='主动加仓':
        bid=D(row['book']['bidPrice'])
        v=((v+(bid-v)*D(POLICY['raise_fraction']))/tick).to_integral_value(rounding=ROUND_FLOOR)*tick
    ensure(v>0 and v%tick==0 and (v<=D(row['book']['bidPrice']) if row['side']=='BUY'
           else v>=D(row['book']['askPrice'])),'V18 价格无效')
    if not row['reduce_only'] and v*qty<D(ctx.get('minimum','0')):
        return dict(out,state='V18 名义低于下限')
    return dict(out,v18=str(v),v18_usdt=str(qty*v),state='只读报价')

def plan(data):
    reg=verify()
    target=sh.targets(data['day'])
    ensure(sh.now()>=q.periods('V7',date.fromisoformat(target['day']))[0][-1][1],'纽约共同收盘未完成')
    ensure(data.get('reconciled') is True and 0<=sh.now()-int(data['account_ms'])<900000,
           '请先核实近期实仓、在途和V7退出')
    ensure(sh.latest_completed(sh.now())==target['day'],'缺少最新共同收盘')
    ensure(len({o['symbol'] for o in data['orders']})==len(data['orders']),'同币仅一笔净数量')
    contexts={}
    sh.proxy()
    for o in data['orders']:
        sym=o['symbol']
        ensure(o['signal_date']==target['day'],'信号日不符')
        ctx=contexts[sym]=dict(category=classify(o,target))
        if ctx['category']=='首次建仓':
            windows=q.periods('crypto',date.fromisoformat(target['day']))[0]
            try:
                ranges=q.daily_ranges(sym,'crypto',windows)
                _,_,vol=q.price_for('BUY',D(1),D('.00000001'),'crypto',ranges)
                depth=min(D('.02'),max(D('.001'),D(str(vol))*D('.30')))
                ctx.update(volatility=vol,depth=str(depth))
            except (ValueError,KeyError,ArithmeticError,OSError):
                ctx['depth']=None
    specs={s['symbol']:s for s in sh.public('exchangeInfo')['symbols'] if s['status']=='TRADING'} if contexts else {}
    for sym,ctx in contexts.items():
        if sym in specs:
            fs={u['filterType']:u for u in specs[sym]['filters']}
            ctx.update(minimum=fs.get('MIN_NOTIONAL',{}).get('notional','0'),min_qty=fs['LOT_SIZE']['minQty'])
    # Existing immutable entry point writes the original and shadow review once.
    original=sh.plan(data)
    val=original['value']
    ensure(val['target']==target,'同次检阅的目标发生变化')
    previews=[]
    for row in val['quotes']:
        ctx=contexts[row['symbol']]
        if ctx.get('depth'):
            expected=q.limit_for('BUY',D(row['anchor']),D(row['tick']),
                                 max(D('.001'),min(D('.006'),D(str(ctx['volatility']*.18)))))
            if expected==D(row['limit']):
                ctx['slow_limit']=str(q.limit_for('BUY',D(row['anchor']),D(row['tick']),D(ctx['depth'])))
        if 'minimum' not in ctx:
            row=dict(row,book_valid=False,book=None)
        view=price(row,ctx)
        previews.append({**row,**view,'v18_context':ctx,'preview':True})
    value=dict(policy=ID,selected_at=reg['selected_at'],paired_review=original['checksum'],
               contexts=contexts,quotes=previews,pending=val['pending'],target=target,
               orders_enabled=False,preview=True,asof=val['asof'])
    return sh.append('v18.plan',original['key'],value)

def staged(key,rows):
    # Match the last eligible paired review, exactly as the frozen observer does.
    day,sym=key.split('/')
    first=next((r for r in rows if r['key']==key and r['kind']=='first'),None)
    if not first:return None
    start=first['value']['start']
    reviews=[r for r in rows if r['kind']=='review' and r['value']['target']['day']==day
             and r['recorded_ms']<=start and start-4*q.HOUR<=r['value']['account_ms']<=start]
    if not reviews:return None
    raw=reviews[-1]
    extra=next((r for r in rows if r['kind']=='v18.plan' and r['key']==raw['key']
                and r['value']['paired_review']==raw['checksum'] and r['recorded_ms']<=start),None)
    if not extra:return None
    ctx=extra['value']['contexts'].get(sym)
    if not ctx or 'minimum' not in ctx:return None
    result={}
    for event in rows:
        if event['key']!=key or event['kind'] not in ('first','opening'):continue
        row=event['value']
        view=price(row,ctx)
        if event['kind']=='opening':
            view.update(quantity=None,v18_usdt=None,conditional=True)
        result[event['kind']]={**row,**view}
    return result,ctx

def status():
    reg=verify()
    rows=sh.read_events()
    results={}
    for r in rows:
        if r['kind']!='first':continue
        key=r['key']
        res=staged(key,rows)
        if not res:continue
        pair,ctx=res
        result=results[key]=dict(quotes=pair,simulated={},actual=None)
        first=pair['first']
        op=pair.get('opening')
        for event in rows:
            if event['key']!=key:continue
            if event['kind']=='actual':result['actual']=event['value']
            if event['kind']!='settle':continue
            h=event['value'].get('bars_sha256')
            if not h or not first['v18']:continue
            bars=sh.real.np.load(sh.PRIVATE/'bars'/(h+'.npy'),allow_pickle=False)
            ensure(sh.textsha(bars.tobytes())==h,'成交行情摘要不匹配')
            if first['opening'] and (not op or not op['v18']):op={'book_valid':False}
            for cost,share in [('main',.01),('stress',.005)]:
                sim=watch.simulate(first,op,bars,'v18',share)
                if sim and len(sim['stages'])>1:
                    last=sim['stages'][1]
                    qty=D(last['requested'])
                    if qty<D(ctx['min_qty']) or (not first['reduce_only'] and qty*D(last['limit'])<D(ctx['minimum'])):
                        sim=None  # Dust cannot be assumed repriced.
                result['simulated'][cost]=sim
    return dict(policy=reg['strategy'],records=results,orders_enabled=False)

def working(data):
    verify()
    o=data['order']
    key=o['signal_date']+'/'+o['symbol']
    res=staged(key,sh.read_events())
    ensure(res is not None,'缺少同轮 V18 首挂记录')
    pair,ctx=res
    first=pair['first']
    ensure(first['v18'] and o['side']==first['side'] and o.get('order_id') and
           o.get('verified_original') is True and o.get('time_in_force')=='GTX','首挂身份或方向待核')
    ensure(0<=sh.now()-int(data['account_ms'])<900000,'在途核对已过期')
    zero=dict(reprice_quantity='0',orders_enabled=False,policy=ID)
    left=q.remaining_quantity(o)
    if not left or o['status'] not in ('NEW','PARTIALLY_FILLED'):
        return dict(zero,state='无已核实的在途余量')
    submitted=datetime.fromisoformat(o['submitted_at'])
    ensure(submitted.tzinfo and first['start']<=q.stamp(submitted)<first['start']+q.MINUTE
           and D(str(o['original_quantity']))<=D(first['quantity']),'与当轮首挂不匹配')
    if not first['opening'] or left<D(ctx['min_qty']):
        return dict(zero,state='无当期开盘或余量低于最小数量')
    sh.proxy()
    offset=sh.clock_offset()
    mark=sh.now()+offset
    if not first['opening'] or not first['opening']<=mark<min(first['end'],first['opening']+q.MINUTE):
        return dict(zero,state='不在本轮开盘复核窗口')
    stage={k:first[k] for k in ('quantity','symbol','tick','lot','side','reduce_only','rate')}
    stage['limit']=first['open_limit']
    row=sh.snapshot(stage,offset)
    if not row['book_valid'] or not first['opening']<=int(row['book']['time'])<=row['observed']<first['opening']+q.MINUTE:
        return dict(zero,state='开盘盘口待核')
    view=price(row,ctx,left)
    change=view['v18'] and D(view['v18'])!=D(str(o['price'])) and left>=D(ctx['min_qty'])
    value=dict(view,reprice_quantity=str(left) if change else '0',reprice_usdt=view['v18_usdt'] if change else '0',
               original=row['original'],shadow=row['shadow'],original_usdt=str(left*D(row['original'])),
               shadow_usdt=str(left*D(row['shadow'])),observed=row['observed'],book=row['book'],
               action='仅核对余量新价，未撤改' if change else '保留原单或待核')
    sh.append('v18.working',key+'/'+str(o['order_id'])+'/'+str(row['observed']),value)
    return value

def main():
    parser=argparse.ArgumentParser(description='V18 正式只读报价')
    parser.add_argument('action',nargs='?',default='verify',choices=('promote','verify','plan','status','working'))
    parser.add_argument('request',nargs='?',type=Path)
    arg=parser.parse_args()
    if arg.action in ('plan','working'):
        ensure(arg.request is not None,'需要本机已核对请求')
        result=(plan if arg.action=='plan' else working)(read_json(arg.request))
    elif arg.action=='status':result=status()
    else:
        rec=promote() if arg.action=='promote' else verify()
        result=dict(strategy=rec['parent'],execution=ID,shadow=rec['shadow'],checkpoint=sh.targets()['day'],
                    selected_at=rec['selected_at'],validation=rec['validation'],orders_enabled=False)
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
