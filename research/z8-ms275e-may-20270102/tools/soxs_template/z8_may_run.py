from .z8_may_engine import *
import traceback
def run(tag,c,grid=False):
    p=H/(tag+'-'+c)
    freeze(p,'双核1.075，主版本按历史价量格及5U新开下限、BTC/ETH 0.001 SOL 1。SOL价格格5月11日03:30UTC从0.0001改0.001。独立旧网格对照。原有10月6日以后规则全保留。本次为'+('网格对照'if grid else '历史补全'),[C])
    try:
        f=install(c,grid)
        print('loaded',c,flush=True)
        with Session('backtest',dict(Cost=c))as port:
            x,mm,ctx=nb.run(c,port)
            print('engine',port.count,port.matches,len(ctx.ledger),len(ctx.orders))
            from .z8_may_settle import settle
            settle(p,c,x,mm,ctx,port)
        finish(p,minutes=int(sum(mm['minutes'])),decisions=len(x['book']))
    except Exception:failed(p);raise
if __name__=='__main__':
    with reserve(maximum=1,startup_mib=1900,per_process_mib=1300)as status:
        print(status,flush=True)
        run(sys.argv[1],sys.argv[2],'grid'in sys.argv)
