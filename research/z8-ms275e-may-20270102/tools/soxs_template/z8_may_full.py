"""Fresh process for each scenario. Keep official MS275E and its private journal untouched."""
from .z8_may_engine import *
from .z8_may_settle import settle
from . import z8_may_engine as lineage
from unittest.mock import patch
from contextlib import ExitStack
import time
SPECS={'carry':'Z8.MS275E-May-carry@1.1.0','grid':'Z8.MS275E-May-grid@1.1.0','empty':'Z8.MS275E-May-empty@1.1.0','standard':'Z8.MS275E-May-opening@1.1.0'}
def quote_source(src,grid,seed,vol):
    key='    price=a[0,:,0]'
    assert src.count(key)==1
    before="""    specs=(tick.copy(),lot.copy(),minimum.copy())
    tick,lot,minimum=(x.copy() for x in specs)
    def active_grid(stamp):
        tick[:],lot[:],minimum[:]=specs
        if stamp<224640 and not ISGRID:
            tick[:3]=(.01,.01,.0001 if origin+stamp*60000<CHANGE else .001)
            lot[:3]=(.001,.001,1.)
            minimum[:3]=5.
    active_grid(0)
    start_lot=lot.copy()
""".replace('ISGRID',repr(grid)).replace('CHANGE',str(change))
    src=src.replace(key,before+key)
    key='            px=a[submit,:,0]'
    assert src.count(key)==1
    src=src.replace(key,'            active_grid(submit)\n'+key)
    key='                    if remain<lot[j]*.5:break'
    assert src.count(key)>=1
    src=src.replace(key,'                    active_grid(begin)\n'+key,1)
    key='    pos=np.trunc(weights[0]*SEED/price/lot)*lot'
    assert src.count(key)==1
    src=src.replace(key,'    lot[:]=start_lot\n'+key+'\n    lot[:]=specs[1]')
    if seed is not None:
        assert src.count('weights[0]*SEED/price/lot')==2
        src=src.replace('weights[0]*SEED/price/lot',f'np.array({seed.tolist()!r})*SEED/price/lot')
    key='if t>=4320 else 0.'
    assert key in src
    src=src.replace(key,'')
    return src
def run(tag,c,scenario):
    p=H/(tag+'-'+scenario+'-'+c)
    assert scenario in SPECS and c in b.costs and tag.isalnum()
    freeze(p,dict(id=SPECS[scenario],family=SPECS,protocol='非寻优，正式主分支carry。首共同收盘按原5月3日结算前加密持有名义折算永续整手、保留原上游份额与预热。新许可、增强、三仓回收、在途从独立开账推进。10月6日不重置。empty为零初始加密，standard为冻结引擎按期初申请初始化。grid以carry开账、全段用旧固定过滤器。',clock='纽约共同收盘，次窗执行；全部资产时间对齐。开账三日报价只用截至决策完成的分钟，不使用未来信息。SOL变更按首挂及改单时钟。',tick='BTC/ETH 0.01，SOL 2021-05-11 03:30 UTC 从0.0001至0.001。',lot='0.001,0.001,1。按公开成交精度重建，非逐日交易所快照。5 U新开最小，保留旧减仓豁免。',late='从2021-10-06开始重新使用原冻结参数；后续为同口径复核，不代表逐期实盘规格。'),[C])
    try:
        grid=scenario=='grid'
        f=install(c,grid)
        original=inspect.getsource
        # Carry marked inventory at the opening close only. Do not project historical targets or policy state forward.
        seed=None
        if scenario!='standard':
            seed=np.zeros(7)
            if scenario!='empty':
                seed[:4]=u.raw(c,'275E')['early'][0,31:35]
                assert seed[3]==0 and min(seed)>=0
        target=du.settled.replay
        count=[]
        def prepare(fn):
            src=original(fn)
            if fn is target:
                count.append(1)
                src=quote_source(src,grid,seed,du.volumes)
            return src
        # Price volatility on the first decision uses the preceding 4320 minutes.
        pre=b.load(A/'market.npz')['bars']
        for i,(t,submit,op,end,depth) in enumerate(du.market[2][:cut]):
            if t>=4320:break
            recent=pre[t:t+4320].reshape(3,1440,3,6)
            val=np.log(recent[:,:,:,1].max(1)/recent[:,:,:,2].min(1))/np.sqrt(4*np.log(2))
            du.volumes[i,0,:3]=val[-1];du.volumes[i,1,:3]=np.mean(val*val,axis=0)**.5
        with Session('backtest',dict(Cost=c))as port,patch.object(inspect,'getsource',prepare):
            x,mm,ctx=nb.run(c,port)
            assert count
            assert len(x['goal'])==n and len(ctx.ledger)==2047 and port.count==n*5
            assert (len(ctx.semi),len(ctx.third))==(n,n)
            settle(p,c,x,mm,ctx,port)
            q=np.array([r[5][:4]for r in ctx.ledger])
            if not grid:np.testing.assert_allclose(q[:156,2],np.rint(q[:156,2]),rtol=0,atol=1e-9)
            for order in ctx.orders:
                day,_,j,reduce,qty,anchor,fill,notional,left,quotes=order
                if j>=4:continue
                if not grid and day<ds[cut]:
                    step=(.001,.001,1.)[j]
                    assert abs(qty/step-round(qty/step))<1e-7
                    for t,end,px in quotes:
                        tick=(.01,.01,.0001 if START+t*60000<change else .001)[j]
                        assert abs(px/tick-round(px/tick))<1.e-6
            save(p,'opening.json',dict(credential='当期收盘持有名义，期初许可不继承',seed=None if seed is None else seed.tolist(),price=du.market[0][0,:4,0].tolist(),grid=grid,trigger=len(count),first=ds[0],end=ds[-1]))
            finish(p,minutes=int(sum(mm['minutes'])),decisions=len(x['book']),scene=scenario,identity=SPECS[scenario])
    except Exception:failed(p);raise
if __name__=='__main__':
    with reserve(maximum=2,minimum=2,startup_mib=1800,per_process_mib=750)as status:
        print(status,flush=True)
        run(sys.argv[1],sys.argv[2],sys.argv[3])
