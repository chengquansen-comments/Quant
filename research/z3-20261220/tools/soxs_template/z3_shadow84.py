"""Dual read-only execution review for Z3.73-20. No exchange writes."""
from . import z3_official as official,z2_review_orders as q,z3_insurance91 as study,z3_calibration93 as real
from .backtest_catalog import read_json,catalog_lock
from tools.data_center.storage import atomic_write,canonical
from datetime import datetime,date,timedelta
from pathlib import Path
from decimal import Decimal as D,ROUND_CEILING
import hashlib,json,sys,time,os
from concurrent.futures import ThreadPoolExecutor
REG=official.REG
ACTIVE=REG/'active_z3_shadow.json'
RECORD=REG/'Z3.84-risk-50-v0.1.0.json'
STRATEGY=study.SHADOW
PARENT='Z3.73-20@0.1.0'
PRIVATE=real.PRIVATE
JOURNAL=PRIVATE/'events'
def ensure(test,msg):
    if not test:raise ValueError(msg)
def textsha(b):return hashlib.sha256(b).hexdigest()
def now():return time.time_ns()//1000000
def install():
    official.review()
    q.verify_model()
    ensure(read_json(q.ACTIVE)==q.registration(),'原挂法不一致')
    evidence={}
    for r in [study.v.OUT,study.w.OUT,study.RUN,real.RUN]:
        study.z.pool.shared.old.verified(r)
        for f in ('protocol.json','results.json','ledger.json'):
            evidence[(r/f).relative_to(q.REPO).as_posix()]=q.digest(r/f)
    for p in (Path(__file__).with_name('z3_shadow84_watch.py'),data_plans(),official.ACTIVE,official.RECORD,q.ACTIVE,Path(__file__),Path(study.v.__file__),Path(real.__file__)):
        evidence[p.relative_to(q.REPO).as_posix()]=q.digest(p)
    a=read_json(study.v.OUT/'results.json')['audits'][STRATEGY][study.LABEL]
    config=dict(id='z3-execution-shadow',strategy=STRATEGY,version='0.1.0',parent=PARENT,execution_reference=q.POLICY,
        name='Z3.84 分级减仓正式影子候选',status='USER_DESIGNATED_OFFICIAL_SHADOW',selected_at=datetime.now(q.BEIJING).isoformat(),
        entry_point='tools.soxs_template.z3_shadow84',read_only=True,orders_enabled=False,auto_promote=False,
        parameters=dict(crypto_reduction='.25',crypto_flat='.50',unchanged=['BUY','NO_TARGET_DROP','V7'],
              class_rule='按相邻纽约共同收盘的单币最终目标权重判断。清仓含单币归零，普通漂移不调整。',live='卖价向同一时点卖一靠近，向上取整。无新鲜盘口时只保留原参考及待核标记。',historical='开盘成交价外一跳为代理，独立记录实盘与影子差异。'),
        validation=dict(regular=a['decision'],qualified=False,forward='PENDING',insurance=study.RULE,calibration='Z3.93@0.1.0'),evidence=evidence)
    with catalog_lock(REG):
        ensure(not ACTIVE.exists() and not RECORD.exists(),'已有影子登记，禁止覆盖')
        official.ready.put_new(RECORD,config)
        atomic_write(ACTIVE,canonical(dict(id=config['id'],strategy=STRATEGY,parent=PARENT,record=RECORD.name,version=config['version'],sha256=q.digest(RECORD),read_only=True,orders_enabled=False)))
def verify():
    point=read_json(ACTIVE)
    ensure(point['record']==RECORD.name and point['strategy']==STRATEGY and point['parent']==PARENT and point['sha256']==q.digest(RECORD) and point['read_only'] and not point['orders_enabled'],'影子登记校验失败')
    rec=read_json(RECORD)
    ensure(rec['strategy']==STRATEGY and rec['parent']==PARENT and not rec['orders_enabled'] and not rec['auto_promote'],'影子身份不一致')
    for path,h in rec['evidence'].items():ensure(q.digest(q.REPO/path)==h,'证据不一致 '+path)
    return rec
def targets(day=None):
    verify()
    latest=official.review()['outputs']['main']
    day=day or latest['day']
    ensure(day==latest['day'],'所需共同收盘尚未载入或日期已过，请先补齐正式账本')
    schedule=sorted(official.x.PH.F.schedule((date.fromisoformat(day)-timedelta(days=15)).isoformat(),day))
    ensure(schedule[-1]==day,'非交易日')
    previous=schedule[-2]
    old=official.HOME/'closes'/(previous+'.json')
    if old.exists():prior=read_json(old)['outputs']['main']
    elif previous==read_json(official.HOME/'checkpoint.json')['outputs']['main']['day']:prior=read_json(official.HOME/'checkpoint.json')['outputs']['main']
    else:
        tail=read_json(study.ROOT/'z3-dual-inputs_20261220/complete.json')['main']
        ensure(day==tail[-1]['frame']['day'] and tail[-2]['frame']['day']==previous,'缺少相邻共同收盘')
        # Use the paired targets verified against the official checkpoint.
        plans=read_json(data_plans())
        j=plans['dates'].index(previous)
        ensure(plans['dates'][j+1]==day,'日期断档')
        prior=dict(day=previous,target=plans['plans']['main']['20'][0][j])
        ensure(max(abs(x-y) for x,y in zip(plans['plans']['main']['20'][0][j+1],latest['target']))<1e-9,'目标不一致')
    ensure(prior['day']==previous,'上一日不一致')
    return dict(day=day,previous=previous,weights=latest['target'],prior=prior['target'])
def data_plans():
    f=study.ROOT/'z3-size-80_20261220/plans.json'
    ensure(q.digest(f)==read_json(f.parent/'protocol.json')['data_visibility']['inputs'][f.relative_to(q.REPO).as_posix()],'冻结目标损坏')
    return f
def grade(sym,side,reduce,targets):
    if sym not in real.SYMS or side!='SELL' or not reduce:return '不变',D('0')
    i=real.SYMS.index(sym);v=targets['weights'][i];old=targets['prior'][i]
    if v==0:return ('整仓归零' if not any(targets['weights'][:4]) else '单币归零'),D('.50')
    if v<old-1e-12:return '目标下调',D('.25')
    return '普通再平衡',D('0')
def pair(order,book,ms):
    amount=D(order['quantity']);tick=D(order['tick']);raw=D(order['limit']);rate=D(order['rate'])
    ensure(amount>0 and tick>0 and raw>0 and raw%tick==0 and rate in (D('0'),D('.25'),D('.5')),'价格、数量或比例异常')
    buy=order['side']=='BUY'
    ensure(not (rate and (buy or order['symbol'] not in real.SYMS or not order['reduce_only'])),'不得调整其他方向')
    if book is None:
        orig=raw;shadow=None if rate else raw
    else:
        bid,ask=D(book['bidPrice']),D(book['askPrice'])
        ensure(0<bid<ask and bid%tick==0 and ask%tick==0 and 0<=ms-int(book['time'])<=2000 and book['symbol']==order['symbol'],'无效或过期盘口')
        orig=min(raw,bid) if buy else max(raw,ask)
        shadow=orig if not rate else ((orig+(ask-orig)*rate)/tick).to_integral_value(rounding=ROUND_CEILING)*tick
        ensure((buy and shadow==orig<=bid) or (not buy and ask<=shadow<=orig),'跨价')
    return dict(**order,original=str(orig),original_usdt=str(orig*amount),shadow=str(shadow) if shadow else None,
        shadow_usdt=str(shadow*amount) if shadow else None,book=book,observed=ms,book_valid=bool(book),orders_enabled=False)
def read_events():
    out=[];previous=q.digest(RECORD)
    for file in sorted(JOURNAL.glob('*.json')):
        record=read_json(file)
        ensure(record.get('checksum')==textsha(canonical({k:v for k,v in record.items() if k!='checksum'})),'记录摘要不一致')
        ensure(record.get('parent')==previous and record['n']==len(out)+1 and file.stem==str(record['n']).zfill(8),'日志断链')
        out.append(record);previous=q.digest(file)
    return out
def append(kind,key,value):
    JOURNAL.mkdir(exist_ok=True,parents=True)
    with catalog_lock(JOURNAL):
        rows=read_events()
        for row in rows:
            if (kind,key)==(row['kind'],row['key']):
                ensure(row['value']==value,'同标识的记录不可改写')
                return row
        n=len(rows)+1
        parent=q.digest(JOURNAL/f'{n-1:08d}.json') if rows else q.digest(RECORD)
        event=dict(kind=kind,key=key,value=value,parent=parent,n=n,recorded_ms=now(),orders_enabled=False)
        event['checksum']=textsha(canonical(event))
        atomic_write(JOURNAL/f'{n:08d}.json',canonical(event))
        return event
def public(route,**kw):
    import requests
    ensure(route in ('exchangeInfo','bookTicker','ticker/bookTicker','time'),'不支持的行情')
    for domain in ('fapi.binance.com','www.binance.com'):
        try:
            r=requests.get('https://'+domain+'/fapi/v1/'+route,params=kw,headers={'Cache-Control':'no-cache'},timeout=5)
            if r.status_code==200:return r.json()
        except requests.RequestException:pass
    raise ValueError('公开行情不可用')
def proxy():
    import yaml
    proxyurl=yaml.safe_load((q.REPO/'config.agent.yaml').read_bytes()).get('data_center',{}).get('proxy')
    if proxyurl:os.environ['HTTPS_PROXY']=proxyurl
def clock_offset():
    def measure(i):
        start=now()
        try:ms=int(public('time',_=start+i)['serverTime'])
        except Exception:return (10000,0)
        finish=now()
        return (finish-start,ms-(start+finish)//2)
    with ThreadPoolExecutor(3) as pool:
        lag,offset=min(pool.map(measure,range(3)))
    ensure(lag<=1500 and abs(offset)<30000,'时钟未校准')
    return offset
def snapshot(o,offset=0):
    try:
        book=public('ticker/bookTicker',symbol=o['symbol'])
        return pair(o,{k:book[k] for k in ('symbol','bidPrice','askPrice','time')},now()+offset)
    except (ValueError,KeyError,ArithmeticError,TypeError):
        return pair(o,None,now()+offset)
def latest_completed(ms):
    day=datetime.fromtimestamp(ms/1000,q.UTC).date()
    cal=official.x.PH.F.schedule(str(day-timedelta(days=15)),str(day))
    return max(d for d,(_,close) in cal.items() if close<=ms)
def plan(data):
    target=targets(data['day'])
    ensure(data.get('reconciled') is True,'必须先核对实仓、在途和V7退出')
    orders=data['orders'];ms=now()
    ensure(ms>=q.periods('V7',date.fromisoformat(data['day']))[0][-1][1],'纽约共同收盘未完成')
    ensure(0<=ms-int(data['account_ms'])<900000,'需最近15分钟内的账户对账')
    ensure(data['day']==latest_completed(ms),'缺少最新共同收盘')
    ensure(len({o['symbol'] for o in orders})==len(orders),'同一标的只登记一次')
    proxy()
    specs={r['symbol']:{v['filterType']:v for v in r['filters']} for r in public('exchangeInfo')['symbols'] if r['status']=='TRADING'} if orders else {}
    rows=[];pending=[]
    for o in orders:
        sym=o['symbol']
        ensure(o['signal_date']==data['day'] and isinstance(o['reduce_only'],bool),'日线或减仓标志不正确')
        if sym in real.SYMS and o['side']=='SELL':ensure(o['reduce_only'],'加密仅允许减多')
        fields={k:o[k] for k in ('symbol','side','quantity','reduce_only','signal_date')}
        try:val=q.advise(fields,ms,specs)
        except Exception as e:
            pending.append([sym,type(e).__name__]);continue
        if 'planned_limit' not in val or '低于' in val['status']:
            pending.append([sym,val['status']]);continue
        name,rate=grade(sym,o['side'],o['reduce_only'],target)
        windows,start,end=q.periods(val['sleeve'],date.fromisoformat(o['signal_date']))
        op=q.crypto_reprice_at(start,end) if sym in real.SYMS else None
        row=dict(fields,quantity=val['quantity'],tick=specs[sym]['PRICE_FILTER']['tickSize'],lot=specs[sym]['LOT_SIZE']['stepSize'],
            limit=val['planned_limit'],anchor=val['anchor'],reason=name,rate=str(rate),start=start,end=end,opening=op,
            open_limit=val['opening_plan'].get('reference_limit'),status=val['status'])
        rows.append(row)
    try:offset=clock_offset() if rows else 0
    except ValueError:preview=[pair(o,None,now()) for o in rows]
    else:
        def live(o):
            for _ in range(3):
                v=snapshot(o,offset)
                if v['book_valid']:break
            return v
        with ThreadPoolExecutor(5) as pool:preview=list(pool.map(live,rows))
    value=dict(account_ms=int(data['account_ms']),target=target,quotes=preview,pending=pending,original_policy=q.POLICY,candidate=STRATEGY,asof=ms,preview=True)
    value['note']='仅检阅快照，盘前影子估值不代表08点或开盘实际报价'
    return append('review',str(ms),value)
if __name__=='__main__':
    if sys.argv[1:]==['install']:install()
    if len(sys.argv)==3 and sys.argv[1]=='plan':out=plan(read_json(Path(sys.argv[2])))
    else:out=dict(active=verify()['strategy'],official=PARENT,orders_enabled=False,latest=targets(),records=len(read_events()))
    print(json.dumps(out,ensure_ascii=False,indent=2))

