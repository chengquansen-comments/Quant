"""Z3.93 local order calibration. Only GET by known order; never post, cancel or modify."""
from pathlib import Path
import time,json,hashlib,math,os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from types import FunctionType
from datetime import datetime,timezone
from . import binance_positions as b
from .z3_unfilled82 import cachedir,sha,read_json,ROOT,engine,atomic_write,canonical,jm,catalog_lock,off,np
import pickle
PRIVATE=ROOT.parent/'private/z3-shadow84'
RUN=ROOT/'z3-execution-calibration-93_20261220'
MANUAL=ROOT.parents[1]/'manual_execution'
SYMS=['BTCUSDT','ETHUSDT','SOLUSDT','HYPEUSDT']
ENDSTATES={'CANCELED','EXPIRED','EXPIRED_IN_MATCH','FILLED'}
def now():return int(time.time()*1000)
def freeze():
    RUN.mkdir(exist_ok=True)
    meta=dict(strategy_id='z3-execution-calibration-93',strategy_version='0.1.0',baseline='Z3.73-20@0.1.0',variants=['Z3.84-risk-50@0.1.0'],capital='历史实单，仅本机',costs='成交状态校准，不估收益',windows=['2026-12-07','2026-12-19'],
        parameters=dict(horizon_minutes=60,participation=[.01,.005],symbols=SYMS),execution='已知Z2加密GTX实单按标的与订单号去重，成交模拟以实际限价和原始数量按每张订单分别比较，改单不重复累计成交。自提交分钟起60分钟，排除首尾分钟；提前撤单、终态不清或时间不明的样本不猜测。',scoring='预定义一小时是否全成交和数量比例差，分方向列一致率、漏判及误判。仅成交模型校准，不作为影子前瞻。',data_visibility=dict(code=sha(Path(__file__)),private=True))
    if (RUN/'protocol.json').exists():assert read_json(RUN/'protocol.json')==meta
    else:jm.write_frozen(RUN/'protocol.json',meta)
def discover():
    orders={}
    for folder in sorted(MANUAL.glob('20*-z[23]*')):
        for file in sorted(folder.glob('*-ack.json')):
            a=read_json(file)
            if a.get('symbol') not in SYMS or a.get('timeInForce')!='GTX' or not a.get('orderId'):continue
            key=(a['symbol'],str(a['orderId']))
            orders[key]=dict(folder=folder.name,ack=a)
    return orders
def sync():
    client=b.ReadOnlyPM()
    import requests
    for host in ('www.binance.com','fapi.binance.com'):
        try:
            t=now()
            ms=requests.get('https://'+host+'/fapi/v1/time',params={'_':t},timeout=5).json()['serverTime']
            delta=round(ms-(now()+t)/2)
            if abs(delta)<30000:client.offset=delta-300;break
        except Exception:pass
    return client
def lookup(client,sym,oid):
    route='/papi/v1/um/order'
    if sym not in SYMS or not str(oid).isdigit():raise ValueError('unknown order')
    get=FunctionType(b.ReadOnlyPM.get.__code__,dict(vars(b),PRIVATE=frozenset([route])),argdefs=(None,))
    for _ in range(3):
        try:
            row=get(client,route,dict(symbol=sym,orderId=oid))
            if str(row['orderId'])==str(oid) and row['symbol']==sym:return row
        except Exception as e:last=type(e).__name__
    return None
def history():
    orders=discover();client=sync()
    def call(item):
        (sym,oid),source=item
        row=lookup(client,sym,oid)
        if row is not None and row.get('clientOrderId')==source['ack'].get('clientOrderId'):
            source['order']=row
        return source
    with ThreadPoolExecutor(4) as pool:rows=list(pool.map(call,orders.items()))
    folder=PRIVATE/'exchange'
    folder.mkdir(parents=True,exist_ok=True)
    target=folder/(str(now())+'.json')
    atomic_write(target,canonical(rows))
    print('local order count',len(rows),'confirmed',sum('order' in a for a in rows),'status',Counter(a.get('order',{}).get('status','unknown') for a in rows),flush=True)
    return rows
def klines(sym,start,end):
    import requests
    if end<=start:return []
    assert sym in SYMS and (end-start)%60000==0 and end<=now()
    rows=[]
    for t in range(start,end,60000000):
        stop=min(end,t+60000000)
        for host in ['www.binance.com','fapi.binance.com']*3:
            try:
                raw=requests.get('https://'+host+'/fapi/v1/klines',params=dict(symbol=sym,interval='1m',startTime=t,endTime=stop-1,limit=(stop-t)//60000),timeout=10).json()
                if [r[0] for r in raw]!=list(range(t,stop,60000)) or not all(r[6]+1==r[0]+60000 for r in raw):continue
                rows.extend([[float(r[j]) for j in (1,2,3,4,5,9)] for r in raw]);break
            except Exception:pass
        else:raise ValueError('missing public minute bars')
    return np.asarray(rows)
def filled(bars,side,limit,quantity,lot,share):
    buy=side=='BUY'
    z=bars[1:-1]
    volume=np.where(z[:,1]<limit,z[:,4]-z[:,5],0.) if buy else np.where(z[:,2]>limit,z[:,5],0.)
    amounts=np.floor(volume*share/lot)*lot
    return min(quantity,float(amounts.sum()))
def calibrate(rows):
    cache=cachedir();meta=read_json(ROOT/'z3-size-80_20261220/sources.json')
    for file in ['params.pkl','price.npy']:assert sha(cache/file)==meta['cache'][file]
    with (cache/'params.pkl').open('rb') as stream:params=pickle.load(stream)
    prices=np.load(cache/'price.npy',mmap_mode='r')
    origin=params[-1];lots=params[2]
    stats=[];skips=Counter();records=[]
    for rec in rows:
        v=rec.get('order')
        if not v:skips['订单待核']+=1;continue
        if not ('time' in v and v.get('timeInForce')=='GTX' and v.get('type')=='LIMIT'):skips['时间或类型不符']+=1;continue
        start=int(v['time'])//60000*60000;end=start+3600000
        if end>now():skips['观察未满']+=1;continue
        if v['status']!='FILLED' and (int(v['updateTime'])<end and v['status'] in ENDSTATES or float(v['executedQty'])>0):
            skips['提前撤销或部分成交时序不明']+=1;continue
        actual=int(v['status']=='FILLED' and int(v['updateTime'])<end)
        sym=v['symbol'];j=SYMS.index(sym)
        i=(start-origin)//60000
        try:bars=prices[i:i+60,j] if i>=0 and i+60<=len(prices) else klines(sym,start,end)
        except ValueError:skips['行情缺口']+=1;continue
        qty=float(v['origQty']);limit=float(v['price'])
        if qty<=0 or limit<=0 or len(bars)!=60:skips['样本异常']+=1;continue
        pred=[filled(bars,v['side'],limit,qty,lots[j],share)/qty for share in [.01,.005]]
        known=actual==1 or float(v['executedQty'])==0
        row=dict(asset=sym,side=v['side'],actual=actual,known=known,ratios=pred,pred=[int(y>1-1e-8) for y in pred],early=bool(actual and v['updateTime']<start+60000))
        stats.append(row);records.append(dict(row,orderId=v['orderId'],ts=start,source=rec['folder']))
    atomic_write(PRIVATE/'historical-calibration.json',canonical(records))
    result=dict(total=len(rows),eligible=len(stats),excluded=dict(skips),verified=sum('order' in row for row in rows),groups={})
    lines=['# Z3.93 真实订单成交校准','','历史 Z2 被动订单，仅校准 Z3.73-20 与 Z3.84-risk-50@0.1.0 共用的成交假设。首小时窗口，排除首尾分钟，实际成交为窗口结束前整单成交。主压两档按分钟参与量计。原单和重挂单分别按各自实际限价评估，不把两单当独立行情。','',f"历史委托 {len(rows)} 笔，入样 {len(stats)} 笔，未入样 {dict(skips)}。",'','|方向|样本|实收全成|模拟全成|一致|漏判|误判|','|---|---|---|---|---|---|---|']
    for label in ['ALL','SELL','BUY',*SYMS]:
        group=[u for u in stats if label in ('ALL',u['asset'],u['side'])]
        dest=result['groups'][label]={}
        for j,tag in enumerate(('main','stress')):
            known=[u for u in group if u['known']]
            ratios=[u['ratios'][j]-u['actual'] for u in known]
            out=dest[tag]=dict(n=len(group),actual=sum(u['actual'] for u in group),predicted=sum(u['pred'][j] for u in group),miss=sum(u['actual']>u['pred'][j] for u in group),false=sum(u['actual']<u['pred'][j] for u in group),first_minute=sum(u['early'] for u in group),fraction_n=len(known),bias=float(np.mean(ratios)) if known else None)
            lines.append(f"|{label} {tag}|{len(group)}|{out['actual']}|{out['predicted']}|{len(group)-out['miss']-out['false']}|{out['miss']}|{out['false']}|")
    print(result['groups']['ALL'],dict(skips))
    return result,lines
def run():
    freeze()
    rows=history()
    if not rows or not any('order' in q for q in rows):raise ValueError('no verified orders')
    t,lines=calibrate(rows)
    from .z3_factorial77 import d
    d.save(RUN,read_json(RUN/'protocol.json'),dict(results=t),dict(aggregate=t['groups']),lines)
if __name__=='__main__':run()
