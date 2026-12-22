"""Local-only calibration. Read the user's previously submitted GTX orders. No trading."""
from . import z3_calibration93 as z,z3_shadow84_watch as watch,z3_priorityflip as study
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
import sys
P=z.PRIVATE/'v18-execution-20261223'
def snapshot():
    known=z.discover();cache={}
    for file in sorted((z.PRIVATE/'exchange').glob('*.json')):
        for obj in z.read_json(file):
            v=obj.get('order',{})
            k=(v.get('symbol'),str(v.get('orderId')))
            if k in known and v.get('clientOrderId')==known[k]['ack'].get('clientOrderId'):cache[k]=v
    ids=[k for k in known if cache.get(k,{}).get('status') not in z.ENDSTATES]
    if ids:
        client=z.sync()
        for key in ids:
            v=z.lookup(client,*key)
            if v and v.get('clientOrderId')==known[key]['ack'].get('clientOrderId'):cache[key]=v
    z.jm.write_frozen(P/'observations.json',dict(cut=z.now(),records=[cache.get(k) for k in known]))
def run():
    P.mkdir(exist_ok=True,parents=True)
    proto=dict(strategy_id='z3-v29-private',strategy_version='0.1.0',baseline=study.uid(18),scoring='仅历史已知订单，按订单号和实际限价去重。固定60、1440分钟，首尾分钟排除。终态晚于窗口的全成按窗内未全成，未到期或提前撤单不可推测。另测触价与严格整分钟穿价。只作执行假设诊断，无V18前瞻认证。',code=z.sha(Path(__file__)))
    if not (P/'protocol.json').exists():z.jm.write_frozen(P/'protocol.json',proto)
    assert z.read_json(P/'protocol.json')==proto
    if not (P/'observations.json').exists():
        if '--read-known' not in sys.argv:raise RuntimeError('missing local observations')
        snapshot()
    t=study.tape();a=t[0];lots=t[4];origin=t[-1]
    data=z.read_json(P/'observations.json')
    observations=data['records'];results={}
    status=watch.status()
    print('read-only tracked/paired',status['tracked'],status['paired'])
    print('records',len(observations),Counter('pending' if not v else v['status'] for v in observations))
    for h in (60,1440):
        skip=Counter();rows=[]
        for v in observations:
            if not v or v.get('status') not in z.ENDSTATES:
                skip['unknown']+=1;continue
            if v.get('type')!='LIMIT' or v.get('timeInForce')!='GTX' or v.get('symbol') not in z.SYMS:
                skip['type']+=1;continue
            start=int(v['time'])//60000*60000;end=start+h*60000
            idx=(start-origin)//60000;j=z.SYMS.index(v['symbol'])
            if end>data['cut'] or idx<0 or idx+h>len(a):
                skip['cutoff']+=1;continue
            if v['status']!='FILLED' and int(v['updateTime'])<end:
                skip['cancel']+=1;continue
            actual=int(v['status']=='FILLED' and int(v['updateTime'])<end)
            bars=a[idx:idx+h,j]
            qty=float(v['origQty']);price=float(v['price'])
            if not(qty>0 and price>0 and (bars[:,:4]>0).all()):skip['data']+=1;continue
            pred={}
            for mode in ('strict','touch'):
                series=bars.copy()
                if mode=='touch':series[:,[1,2]]=series[:,[2,1]]
                for cost,share in [('main',.01),('stress',.005)]:
                    pred[mode+'_'+cost]=int(z.filled(series,v['side'],price,qty,lots[j],share)>=qty-1e-10)
            rows.append(dict(side=v['side'],day=start//86400000,actual=actual,first=int(actual and int(v['updateTime'])<start+60000),pred=pred))
        stats={}
        for side in ('ALL','BUY','SELL'):
            vs=[v for v in rows if side=='ALL' or side==v['side']]
            for mode in ('strict_main','strict_stress','touch_main','touch_stress'):
                stats[side+mode]=dict(n=len(vs),days=len(set(v['day'] for v in vs)),actual=sum(v['actual'] for v in vs),pred=sum(v['pred'][mode] for v in vs),miss=sum(v['pred'][mode]<v['actual'] for v in vs),false=sum(v['pred'][mode]>v['actual'] for v in vs),first=sum(v['first'] for v in vs))
        print(h,skip,{k:v for k,v in stats.items() if k in ('ALLstrict_main','ALLstrict_stress','ALLtouch_main','BUYstrict_main')})
        results[h]=dict(skips=dict(skip),stats=stats)
    z.jm.write_frozen(P/'results.json',dict(aggregate=results,inputs=z.sha(P/'observations.json'),protocol=z.sha(P/'protocol.json')))
if __name__=='__main__':run()
