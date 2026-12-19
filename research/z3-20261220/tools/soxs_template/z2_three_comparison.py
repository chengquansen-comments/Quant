"""Read-only comparison of registered Z2 and three frozen Z3 execution studies."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from . import z3_confirm as c
from .z3_confirm import s,x,p,g,gate,z,inp,prev,expiry,read_json,catalog_lock
RUN=inp.ROOT/'z2-three-comparison_20261219'
BASE=s.shared.BASE
NAMES=(BASE,c.OLD,'Z3.21-p85@0.1.0','Z3.22-p85@0.1.0')


def run():
    folders=(s.shared.SOURCE,s.RUN,c.RUN,prev.RUN,expiry.RUN)
    hashes={q.name:z.pool.shared.old.verified(q) for q in folders}
    active=inp.ROOT.parent/'research_champions/active_z2.json'
    reg=read_json(active)
    assert reg['id']+'@'+reg['version']==BASE and x.Z1.digest(active.parent/reg['record'])==reg['sha256']
    parent=read_json(prev.RUN/'protocol.json')
    x.Z1.verify_hashes({x.Z1.REPO/k:h for k,h in parent['data_visibility']['files'].items()})
    protocol=dict(strategy_id='z2-three-comparison',strategy_version='0.1.0',baseline=BASE,variants=NAMES[1:],
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=parent['windows'],parameters=dict(shocks=parent['parameters']['shocks'],scenarios=c.SCENARIOS),
        execution='复用原授权及冻结三候选路径，补算同窗Z2。纽约共同收盘，整套目标延迟一日，分钟短窗北京08被动回放。沿用17标准压力日期。',
        scoring='固定对照，无新增选参。252倒波动预热。比较终值、回撤、Calmar、等平均敞口、预热60后非重叠窗。沿用原族审计，不将已筛选三者重复估算PBO。',
        robustness=gate.ID,data_visibility=dict(hashes=hashes,registration=reg,scripts={v.name:x.Z1.digest(v) for v in (Path(__file__),Path(c.__file__),Path(expiry.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        panel=read_json(inp.PANEL)
        dates=panel['dates']
        ratio=np.asarray(panel['ratio'])
        clocks=x.PH.F.schedule(dates[0],dates[-1])
        tail=[prev.long.j.v7.weather.REPORTS/('v7_'+d.replace('-','')+'_close_inputs')/'binance_completed_session.json' for d in dates if d>'2026-11-25']
        mins=prev.native_inputs(panel,read_json(prev.MAN),clocks,tail)
        old=read_json(s.OLD)
        ext=read_json(s.TAIL)['scenario']
        frozen=read_json(c.RUN/'ledger.json')
        original=read_json(c.RUN/'results.json')['results']
        inputs=read_json(s.shared.SOURCE/'ledger.json')
        results,ledger={},{}
        for cost,b in read_json(s.RUN/'ledger.json').items():
            assert b['dates']==dates==frozen['dates']
            ctx=g.reconstruct(b,cost,old[cost],ext[cost],1)
            anchor=p.replay(b,ctx,c.TABLE,c.SEED,c.STD)[:2]
            base=np.array(b['base'])
            orig=s.shared.prepare(inputs[cost],cost)
            np.testing.assert_allclose(base,orig[1]['nav'],rtol=1e-11)
            positions=np.einsum('ijk,ij->ik',np.array(b['signed']),np.repeat(b['shares'],4,axis=1))
            gross=abs(positions).sum(axis=1)
            np.testing.assert_allclose(gross,orig[1]['gross'],atol=1e-8)
            locks={int(d):v for d,v in frozen['locks'][cost].items()}
            results[cost],ledger[cost]={},{}
            for k in NAMES:
                ref=(base,positions) if k==BASE else anchor
                case=(0,1.) if k==BASE else c.NAMES[k]
                a=results[cost][k]={}
                ledger[cost][k]={}
                for tag in c.SCENARIOS:
                    sim=c.simulate(ref,ratio,x.Z1.FEES[cost],case,tag,locks)
                    item=a[tag]=c.evaluate(sim,dates,base)
                    ledger[cost][k][tag]=sim[0].tolist()
                    if k!=BASE:
                        np.testing.assert_allclose(sim[0],frozen['paths'][cost][k][tag],rtol=1e-11)
                        assert item['peak']==original[cost][k][tag]['peak']
                    if tag=='normal':nav,w=sim[:2]
                if k==BASE:np.testing.assert_allclose(nav,base,rtol=1e-10)
                a['gross']=float(abs(w).sum(axis=1).mean())
                scale=a['gross']/gross.mean()
                a['matched_scale']=scale
                a['matched']=z.stats(dates,g.p.dyn.prior.scale(base,gross,x.Z1.FEES[cost],scale)[0],base)
                a['windows']={f'{n}-{side}':gate.windows(dates[60:],nav[60:],base[60:],n,side=='tail') for n in (126,252) for side in ('head','tail')}
                a['native']={}
                for lag in (1,2):
                    u=expiry.native(mins,ref[1][-95:],(20,.85) if case[0]==22 else case,cost,lag)
                    assert u['blocked']==0
                    a['native'][str(lag)]={n:v for n,v in u.items() if n not in ('logs','journal')}
                print(cost,k,a['normal']['full']['cagr'],flush=True)
        lines=['# Z2 与三项执行候选同窗复核 v0.1.0','','|版本|成本|年化|期末倍数|相对Z2终值|回撤|10%回撤次数|最长水下期|Calmar|Sharpe|Sortino|平均敞口|等敞口Z2年化|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in NAMES:
            for cost,t in results.items():
                a=t[k]
                v=a['normal']['full']
                lines.append(f"|{k}|{cost}|{v['cagr']:.2%}|{v['ending']/c.SEED:.2f}|{v['relative']:+.2%}|{v['drawdown']:.2%}|{v['dd10']}|{v['duration']}|{v['calmar']:.3f}|{v['sharpe']:.3f}|{v['sortino']:.3f}|{a['gross']:.2%}|{a['matched']['cagr']:.2%}|")
        lines+=['','|版本|成本|情景|年化|最大回撤|100/110/115%触线日|110%最差缓冲|','|---|---|---|---:|---:|---:|---:|']
        for k in NAMES:
            for cost,t in results.items():
                for tag in c.SCENARIOS:
                    v=t[k][tag]
                    days='/'.join(str(v['peak'][n]['days']) for n in ('severe','severe110','severe115'))
                    lines.append(f"|{k}|{cost}|{tag}|{v['full']['cagr']:.2%}|{v['full']['drawdown']:.2%}|{days}|{v['peak']['severe110']['min_buffer']:+.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        p.jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=ledger))
        p.jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={v:x.Z1.digest(RUN/v) for v in ('report.md','ledger.json')},results=results))


if __name__=='__main__':
    run()

