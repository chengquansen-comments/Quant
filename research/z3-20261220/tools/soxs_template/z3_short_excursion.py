from . import z3_btc_short_lots as m
import numpy as np,csv,io
from datetime import datetime,timezone,timedelta
from tools.data_center.storage import atomic_write
OUT=m.ROOT/'z3-short-excursion_20261220'
def run():
    OUT.mkdir(exist_ok=True)
    ref=m.z.pool.shared.old.verified(m.RUN)
    with m.catalog_lock(OUT):
        proto=dict(strategy_id='z3-short-excursion',strategy_version='0.1.0',baseline=m.HIGH,variants=[m.HIGH],capital=m.SEED,costs=m.x.Z1.FEES,windows=['2021-10-06','2026-12-10'],execution='原成交逐分钟收盘估值，平均成本，含费用资金费的整段净值峰谷另列。',scoring='按最高在仓成本名义归一，未平单列。',data_visibility=ref)
        m.p.jm8_v11.write_frozen(OUT/'protocol.json',proto)
        l=m.read_json(m.RUN/'ledger.json')
        _,dates,data=m.tape.load(l['dates'])
        px=data[0][:,0,3];fund=data[1][:,0]
        stamp=lambda i:datetime.fromtimestamp((data[-1]+60000*i)/1000,timezone(timedelta(hours=8))).isoformat()
        out={}
        lines=['# Z3.51-b60@0.1.0 净空历史','','|成本|开始|结束|最大浮盈|最大浮亏幅度|净峰值|结束净损益|净回吐|回吐占峰值|最高成本名义U|','|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
        for c,t in l['paths'].items():
            out[c]=[]
            fills=[v for v in t[m.HIGH]['btc_fills']]
            qty=avg=0.
            for ix,(_,_,at,price,q) in enumerate(fills):
                old=qty;qty=round(qty+q,3)
                if old>=0 and qty>=0:continue
                if old==0:
                    entry=stamp(at);peak=valley=up=loss=capital=net=0.
                if q<0:avg=(avg*old+price*q)/qty
                else:net+=q*(avg-price)
                net-=abs(q*price)*m.x.Z1.FEES[c]
                capital=max(capital,-avg*qty)
                end=fills[ix+1][2] if ix+1<len(fills) else len(px)
                v=np.r_[px[at-1],px[at:end]]
                unreal=qty*(v-avg)
                total=net+unreal-qty*np.r_[0.,np.cumsum(fund[at:end])]
                up=max(up,max(unreal));loss=max(loss,-min(unreal))
                peak=max(peak,max(total));valley=min(valley,min(total))
                net-=qty*fund[at:end].sum()
                if qty==0 or end==len(px):
                    closed=qty==0
                    close=stamp(at) if closed else '未平'
                    final=total[-1];give=peak-final
                    ratio=give/peak if peak>0 else None
                    if closed:np.testing.assert_allclose(final,t[m.HIGH]['trades'][len(out[c])]['pnl'],atol=1e-4)
                    out[c].append(dict(start=entry,end=close,capital=capital,up=up,loss=loss,peak=peak,trough=valley,net=final,give=give,ratio=ratio))
                    lines.append('|'+c+'|'+entry[:10]+'|'+close[:10]+'|'+'|'.join(f'{v/capital:.2%}' for v in (up,loss,peak,final,give))+'|'+(f'{ratio:.1%}' if ratio is not None else '—')+f'|{capital:.2f}|')
            print(c,len(out[c]),[(k,np.percentile([v[k]/v['capital'] for v in out[c][:-1]],[25,50,75,100])) for k in ('up','loss','give')],flush=True)
        m.d.save(OUT,proto,dict(results=out),out,lines)
if __name__=='__main__':run()

