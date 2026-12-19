"""Read-only paired comparison of the signal quote cutoff. No optimization."""
from pathlib import Path
from types import SimpleNamespace,FunctionType
from datetime import date
import numpy as np
from . import z3_b60_direction as direction,z3_b60_quote_engine as model,z2_review_orders as quote
from .z3_b60_qualification import x,z,ROOT,read_json,HIGH,p,d,engine,src,catalog_lock,SEED,tape,g,digest
from . import z3_b60_qualification as qa
from .z3_btc_short_lots import OFF

RUN=ROOT/'z3-no-short-clock_20261220'
MARKS=ROOT/'z3-b60-inputs_20261219/utc20.json'
KEY='Z3.51-no-short-utc20@0.1.0'


def run():
    pins=z.pool.shared.old.verified(qa.last.RUN)
    source=read_json(src.TARGETS/'ledger.json')
    original=read_json(qa.last.RUN/'ledger.json')['paths']
    orig={}
    for cost,t in source['paths'].items():
        row=original[cost][OFF]
        orig[cost]=dict(normal=row['nav'],delay=row['delay'],small=row['small'])
        for v,btc in zip(t[HIGH]['target'],row['btc_target']):
            assert btc>=0
            v[0]=btc
    dates=source['dates']
    closes=x.PH.F.schedule(dates[0],dates[-1])
    utc=read_json(MARKS)
    quote.verify_model()
    delta=[closes[t][1]-x.r.closes(t) for t in dates[:-1]]
    proto=dict(strategy_id='z3-no-short-clock',strategy_version='0.1.0',baseline=OFF,controls=[HIGH],variants=[KEY],
      windows=[dates[0],dates[-1]],capital=SEED,costs=x.Z1.FEES,
      parameters=dict(equal=sum(v==0 for v in delta),late=sum(v>0 for v in delta),early=sum(v<0 for v in delta)),
      execution='不动持仓信号、数量锚和估值，沿用双向压力检查，仅加密报价改为UTC20标记价及三完整日振幅。提前收盘时当日加密日线尚未完成，旧日线报价已过期，模拟当轮不发加密单。V7保留原口径。',
      scoring='合规差异诊断。先逐日重现原版路径，再变更报价锚，记录双成本变化。非独立前瞻，不以本次选择参数。',robustness=qa.gate.ID,
      data_visibility=dict(pins=pins,files={f.name:digest(f) for f in (MARKS,Path(__file__),Path(model.__file__),Path(quote.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',proto)
        _,_,data=tape.load(dates)
        a,funds,terms,ticks,lots,minimum,fidx,groups,origin=data
        for cost,t in source['paths'].items():
            _,b=direction.replay()(data,dates,np.array(t[HIGH]['target']),np.array(t[HIGH]['semi']),x.Z1.FEES[cost],direction.KEY)
            np.testing.assert_allclose(b['nav'],orig[cost]['normal'],rtol=1e-10)
        prices={};diff=[]
        for i,day in enumerate(dates[:-1]):
            windows,opening,expiry=quote.periods('crypto',date.fromisoformat(day))
            t,m,o,e,depth=terms[i]
            end=windows[-1][1]
            assert origin+m*60000==opening
            if closes[day][1]<end:
                prices[day]=None
                continue
            prices[day]=utc[day]
            if t:
                for j,price in enumerate(utc[day]):
                    if price:diff.append(abs(price/a[t-1,j,3]-1))
            if t>=4380:
                k=(end-origin)//60000
                assert k<=t
                candles=a[k-4320:k,:4].reshape(3,1440,4,6)
                vol=np.sqrt((np.log(candles[:,:,:,1].max(axis=1)/candles[:,:,:,2].min(axis=1))**2).mean(axis=0)/(4*np.log(2)))
                depth[:4]=np.clip(.18*vol,.001,.006)
            else:assert end==closes[day][1]
        guard=SimpleNamespace(SEVERE=g.SEVERE,SYMS=g.SYMS,stress=direction.adverse,overview=g.overview)
        runone=FunctionType(model.replay.__code__,dict(vars(model),g=guard),'review_proxy',model.replay.__defaults__)
        results={};ledger={}
        lines=['# Z3.51-no-short-utc20@0.1.0 与 Z3.51-no-short@0.1.0','','只读报价时钟差异复核。','','|成本|情景|年化|逐日回撤|相对原版终值|','|---|---|---:|---:|---:|']
        for cost,items in source['paths'].items():
            w=np.array(items[HIGH]['target'])
            v=np.array(items[HIGH]['semi'])
            rows=results[cost]={};l=ledger[cost]={}
            for tag in ('normal','delay','small'):
                stat,b=runone(data,dates,w,v,x.Z1.FEES[cost],KEY,tag='normal' if tag=='small' else tag,
                  seed=10000. if tag=='small' else SEED,risk=tag=='normal',full=tag=='normal',quotes_utc=prices)
                if tag=='normal':
                    assert not any(order[2]<4 and prices[order[0]] is None for order in b['orders'])
                    stat['early_orders']=0
                stat['relative']=stat['ending']/orig[cost][tag][-1]-1
                rows[tag]=stat;l[tag]=b['nav']
                lines.append(f"|{cost}|{tag}|{stat['cagr']:.2%}|{stat['calendar_dd']:.2%}|{stat['relative']:+.2%}|")
        d.save(RUN,proto,dict(results=results,price_error=np.quantile(diff,[.5,.9,.99,1]).tolist()),ledger,lines)


if __name__=='__main__':run()

