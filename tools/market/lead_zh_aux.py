from tools.market.lead_zh_fetch import *
def aux(endpoint,sym,start,end):
    target=cache/f'{endpoint}_{sym}_{start}.json'
    if target.exists():return
    time.sleep(1)
    r=requests.get(base+endpoint,params=dict(symbol=sym+'USDT',startTime=start,endTime=end,limit=1000),timeout=18)
    if r.status_code in (429,418):raise SystemExit('rate limit')
    r.raise_for_status()
    data=r.json()
    if data:
        target.write_bytes(r.content)
        print(target.name,len(data),flush=True)
if __name__=='__main__':
    for s in syms[2:]:
        aux('fundingRate',s,ms('2026-10-24'),ms('2026-12-23 06:00')-1)
