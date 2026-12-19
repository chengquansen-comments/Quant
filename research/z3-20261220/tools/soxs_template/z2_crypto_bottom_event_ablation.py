"""Remove each recorded protection episode once as a concentration diagnostic."""
from dataclasses import asdict
from datetime import date
from pathlib import Path

from tools.data_center.storage import canonical, atomic_write
from . import z2_crypto_bottom_defense as core
from .backtest_catalog import read_json
from .outer_research_study import save

SOURCE=core.RUN
RUN=core.ROOT/'research/z2-crypto-bottom-defense-event-ablation_20261205'

def main():
    RUN.mkdir(parents=True,exist_ok=True)
    r=read_json(SOURCE/'results.json')
    assert core.digest(SOURCE/'protocol.json')==r['protocol_sha256']
    assert all(core.digest(SOURCE/n)==h for n,h in r['artifacts_sha256'].items())
    core_policy=next(k for k in r['early_rank'] if k in r['screening_pass'])
    controls=[core_policy,'z2-floor-v7-volume-cut100-d5@0.1.0','z2-floor-shock-cut100-d10@0.1.0']
    data=read_json(SOURCE/'guard_events.json')
    switches={k:{c:[e['start'] for e in data[c][k]] for c in core.COSTS} for k in controls}
    protocol=dict(strategy_id='z2-crypto-bottom-defense-episode-ablation',strategy_version='0.1.0',
      baseline='z2@1.0.0',variants={k:asdict(core.RULES[k]) for k in controls},
      windows={'crypto':[core.START,core.END]},
      data_visibility={'parent_results_sha256':core.digest(SOURCE/'results.json'),'historical':'previously seen'},
      capital=52000,costs={'fee':.0005,'slip':{'main':.0005,'stress':.0025}},
      execution='Frozen hourly replay. Restore baseline targets only for one originally triggered epoch at a time, with the original later episodes intact.',
      scoring='For every selected variant, remove each episode exactly once. Report the minimum relative Calmar, remaining returns and drawdown lags. No selection after removal.',
      episodes=switches)
    if (RUN/'protocol.json').exists():
        assert read_json(RUN/'protocol.json')==protocol
    else:
        save(RUN,'protocol.json',protocol)
    _,_,source=core.frozen_inputs()
    model,old=source.model,source.old
    hype,_,_,_,groups=model.prior.fetch_all()
    env=groups[0][0]
    market,opts=model.prior.input_frames(env,hype)
    hours={s:[x for x in rows if core.utc_stamp(core.START)<=x[0]<core.utc_stamp(core.END)] for s,rows in market.items()}
    replay=old.four_leg_engine()
    plans=read_json(SOURCE/'daily_targets.json')
    out={}
    for cfg,c,slip,_ in groups:
        out[c]={}
        baseline=plans[c][core.BASE]
        ref=r['crypto'][c][core.BASE]['windows']['full']
        for k in controls:
            out[c][k]=[]
            target=plans[c][k]
            for event in data[c][k]:
                start=event['start']; stop=event['released'] or core.END
                applied=[d for d in target if start<=d<stop and target[d]!=baseline[d]]
                assert applied
                perturbed={d:(baseline[d] if start<=d<stop else target[d]) for d in target}
                book,aux=replay(hours,perturbed,slip,parent_targets=cfg['parent'],**opts)
                assert book['status']=='complete' and not aux['alerts']
                m=core.score(book['ledger'])['full']
                out[c][k].append(dict(start=start,stop=stop,cagr=m['cagr'],drawdown=m['drawdown'],
                                       worst_7d=m['worst_7d'],delta_calmar=m['calmar']-ref['calmar']))
    lines=['# Z2 底部保护逐次剔除 v0.1.0','',
        '在原冻结路径中，每次把一个保护阶段恢复为 JM8 v1.1.0 的原目标。保留其余事件，逐笔重放。'
        '这是收益集中度诊断，样本为已见历史。','',
        '| 候选 | 成本 | 事件数 | 最差剩余 Calmar 增量 | 对应剔除事件 | 年化 | 最大回撤 |',
        '| --- | --- | ---: | ---: | --- | ---: | ---: |']
    for c, rows in out.items():
        for k, x in rows.items():
            worst=min(x,key=lambda q:q['delta_calmar'])
            lines.append(f"| {k} | {c} | {len(x)} | {worst['delta_calmar']:+.3f} | {worst['start']} | {worst['cagr']:.2%} | {worst['drawdown']:.2%} |")
    atomic_write(RUN/'report.md', ('\n'.join(lines)+'\n').encode())
    save(RUN,'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',cases=out,
                                  protocol_sha256=core.digest(RUN/'protocol.json'),report_sha256=core.digest(RUN/'report.md')))
    print(RUN/'report.md',flush=True)

if __name__=='__main__':
    try:
        main()
    except Exception as e:
        save(RUN,'failed_run.json',dict(error=type(e).__name__,detail=str(e)))
        raise

