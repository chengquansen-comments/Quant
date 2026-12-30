"""GET-only reconstruction of signed open inventory from venue fills; no inferred opening balance."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal as D
from .z8_ms109b_snapshot import snap,account,synced_get,HOME,read_json,write_frozen
from .z8_ms109b_official import identity,check

def trace(raw):
    client=snap.pm.ReadOnlyPM()
    start=account.now()
    client.offset=int(synced_get(client,'/api/v3/time')['serverTime'])-(start+account.now())//2
    check(abs(client.offset)<30000,'时钟偏差过大')
    def symbol(row):
        s=row['symbol'];qty=D(row['positionAmt']);records=[];end=raw['end']+client.offset
        for _ in range(29):
            first=end-6*86400000
            trades=synced_get(client,'/papi/v1/um/userTrades',dict(symbol=s,startTime=first,endTime=end,limit=500))
            check(isinstance(trades,list)and len(trades)<500,'成交明细不足或需分页')
            for fill in sorted(trades,key=lambda x:(x['time'],x['id']),reverse=True):
                change=D(fill['qty'])*(1 if fill['side']=='BUY'else -1)
                prior=qty-change
                records.append(dict(time=fill['time'],qty=str(change),price=fill['price'],quote=fill.get('quoteQty'),remaining=str(qty)))
                if prior==0:return dict(symbol=s,complete=True,trades=records)
                check(qty*prior>0,'反向成交须额外复核')
                qty=prior
            end=first-1
        raise ValueError('可查区间内未见空仓')
    with ThreadPoolExecutor(2)as pool: return list(pool.map(symbol,raw['data']['positionRisk:']))
def main():
    identity()
    act=read_json(max(HOME.glob('activity-*.json')))
    raw=read_json(HOME/act['snapshot'])
    check(not act['missing']and account.now()-raw['end']<900000,'快照或订单不完整')
    facts=trace(raw)
    out=HOME/f"verified-since-flat-{raw['end']}.json"
    write_frozen(out,dict(snapshot=act['snapshot'],positions=facts))
    print('核实库存',len(facts),'笔数',sum(len(x['trades'])for x in facts))
if __name__=='__main__':main()