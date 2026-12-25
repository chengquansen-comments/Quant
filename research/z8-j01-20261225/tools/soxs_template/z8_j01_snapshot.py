"""Private input for J01 review. Read-only PM endpoints, no order submission."""
from concurrent.futures import ThreadPoolExecutor
from . import binance_positions as pm
from .z8_j01_official import ASSETS,PRIV,now,check,jf,write_frozen

def snapshot():
    client=pm.ReadOnlyPM()
    get=jf.locally(pm.ReadOnlyPM.get,TARGETS=ASSETS)
    start=now()
    t=int(get(client,'/api/v3/time')['serverTime'])
    client.offset=t-(start+now())//2
    check(abs(client.offset)<30000,'时钟未对齐')
    asof=now()
    def read(item):
        kind,s=item
        obj=get(client,'/papi/v1/um/'+kind,dict(symbol=s))
        if isinstance(obj,dict):obj=obj.get('orders',obj.get('algoOrders'))
        check(isinstance(obj,list),'委托列表待核')
        return [{k:q[k]for k in 'symbol side positionSide price origQty cumQuote executedQty status algoStatus orderId algoId time timeInForce updateTime triggerPrice quantity'.split()if k in q}for q in obj]
    pairs=[(kind,s)for s in ASSETS for kind in ['openOrders','algo/openAlgoOrders']]
    with ThreadPoolExecutor(5)as pool:rows=list(pool.map(read,pairs))
    data={kind+':'+s:v for (kind,s),v in zip(pairs,rows)}
    acc=get(client,'/papi/v1/account')
    data['account:']={k:acc[k]for k in ('actualEquity','accountEquity','accountStatus','uniMMR','totalAvailableBalance')}
    pos=get(client,'/papi/v1/um/positionRisk')
    check(isinstance(pos,list),'仓位列表待核')
    marks={r['symbol']:[r['markPrice'],r.get('updateTime')]for r in pos if r['symbol'] in ASSETS}
    data['positionRisk:']=[{k:r[k]for k in ('symbol','positionSide','positionAmt','markPrice','notional','updateTime')}for r in pos if float(r['positionAmt'])]
    for (kind,s),v in zip(pairs,rows):
        if v and kind=='openOrders'and s not in marks:
            import requests
            response=requests.get('https://fapi.binance.com/fapi/v1/premiumIndex',params={'symbol':s},timeout=8)
            response.raise_for_status()
            raw=response.json()
            check(raw['symbol']==s and float(raw['markPrice'])>0,'缺在途单标记价')
            marks[s]=[raw['markPrice'],raw['time']]
    end=now()
    check(0<=end-asof<=60000,'快照跨时过长')
    PRIV.mkdir(parents=True,exist_ok=True)
    path=PRIV/('live-'+str(end)+'.json')
    write_frozen(path,dict(asof=asof,end=end,data=data,marks=marks))
    return path
if __name__=='__main__':print(snapshot())
