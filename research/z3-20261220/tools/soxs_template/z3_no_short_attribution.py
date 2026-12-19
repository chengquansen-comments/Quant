"""Fixed family attribution on archived windows. No reselection."""
from . import z3_no_short_gate as n
from .z3_no_short_gate import OFF,OLD,BASE,HIGH,ROOT,x,z,p,d,tape,engine,catalog_lock,read_json
from pathlib import Path
import numpy as np

RUN=ROOT/'z3-no-short-attribution_20261220'
def run():
    source=read_json(n.RUN/'ledger.json')
    prev=read_json(n.RUN/'results.json')
    frozen=read_json(n.qa.src.TARGETS/'ledger.json')
    dates=source['dates']
    prot=n.protocol()
    prot.update(strategy_id='z3-no-short-attribution',strategy_version='0.1.0',variants=[OFF],controls=[BASE,OLD],
        scoring='事后归因。复核原首尾126/252窗。按每日对数财富增量比例分到各腿和费用，另以20为中间对照。区间重叠不叠加。原决策、信号不变。')
    prot['data_visibility']['parent']=z.pool.shared.old.verified(n.RUN)
    prot['data_visibility']['script']=n.digest(Path(__file__))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',prot)
        _,_,market=tape.load(dates)
        out={};ledger={}
        lines=['# Z3.51-no-short@0.1.0 窗口归因','','对照 z2@1.3.0 和 Z3.20-p85@0.1.0。下表为落后窗，含重叠。收益差列是对数贡献百分点。','',
        '|成本|窗口|开始|结束|Z2收益|候选收益|Z2回撤|候选回撤|20相对Z2|候选相对20|追加预算放大日|追加预算收缩日|BTC|ETH|SOL|HYPE|V7|资金费|交易费|','|---|---|---|---|'+'---:|'*15]
        for cost,t in frozen['paths'].items():
            paths=source['paths'][cost]
            mult=np.array(t[HIGH]['mult'][:-1])
            comp={};ledger[cost]={}
            for k in (BASE,OLD,OFF):
                a=t[HIGH if k==OFF else k]
                weights=np.array(source['targets'][cost] if k==OFF else a['target'])
                v,b=engine.replay(market,dates,weights,np.array(a['semi']),x.Z1.FEES[cost],k,full=True)
                np.testing.assert_allclose(b['nav'],paths[k]['nav'],rtol=1e-10)
                pnl=np.array([[*q[7][:4],q[8],q[9],q[10]] for q in b['ledger']])
                endpoints=[0]+[i+1 for i,q in enumerate(b['ledger']) if q[0] in dates]
                move=np.diff(np.vstack([np.zeros(7),pnl.cumsum(axis=0)[np.array(endpoints[1:])-1]]),axis=0)
                nav=np.array(b['nav'])
                np.testing.assert_allclose(move.sum(1),np.diff(nav),atol=1e-5)
                ret=np.diff(nav)/nav[:-1]
                comp[k]=move/nav[:-1,None]*np.divide(np.log1p(ret),ret,out=np.ones_like(ret),where=abs(ret)>1e-12)[:,None]
                ledger[cost][k]=comp[k].tolist()
                print(cost,k,'verified',flush=True)
            out[cost]={}
            for mode,group in prev['audits'][BASE]['comparisons'][cost]['windows'].items():
                out[cost][mode]=[]
                for w in group['rows']:
                    i,j=dates.index(w['start']),dates.index(w['end'])
                    def stats(k):
                        y=np.array(paths[k]['nav'][i:j+1])
                        return p.engine.nav_stats(y,dates[i:j+1])
                    a,b=stats(BASE),stats(OFF)
                    assert abs(b['calmar']-w['candidate'])<1e-8
                    gap=(comp[OFF]-comp[BASE])[i:j]
                    risk=(comp[OFF]-comp[OLD])[i:j].sum(1)
                    stage=(comp[OLD]-comp[BASE])[i:j].sum()
                    np.testing.assert_allclose(gap.sum(),np.log1p(b['total'])-np.log1p(a['total']),atol=1e-9)
                    amp=mult[i:j]>1+1e-10
                    delev=mult[i:j]<1-1e-10
                    order=np.argsort(gap.sum(1))
                    row=dict(**w,ref=a,actual=b,middle=stats(OLD),contrib=gap.sum(0).tolist(),stage=float(stage),risk=float(risk.sum()),
                        up=float(risk[amp].sum()),down=float(risk[delev].sum()),flat=float(risk[~(amp|delev)].sum()),
                        worst=[dict(day=dates[i+y],end=dates[i+y+1],gap=float(gap[y].sum()),mult=float(mult[i+y]),legs=gap[y].tolist()) for y in order[:4]])
                    out[cost][mode].append(row)
                    if not w['win']:
                        values=[a['total'],b['total'],a['drawdown'],b['drawdown'],stage,risk.sum(),row['up'],row['down'],*gap.sum(0)]
                        lines.append(f"|{cost}|{mode}|{dates[i]}|{dates[j]}|"+'|'.join(f'{v:.2%}' for v in values)+'|')
        d.save(RUN,prot,dict(results=out),dict(dates=dates,paths=ledger),lines)
if __name__=='__main__':run()

