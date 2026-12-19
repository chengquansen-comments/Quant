"""Supplemental delayed resizing stress for daily constant exposure."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z3_trend_leverage as study
from .backtest_catalog import catalog_lock,read_json

RUN=study.RUN.with_name('z3-scale-delay_20261219')


def resize(base,gross,m,fee,lag):
    # Signed borrowing gap to the last observed equity, measured in currency.
    equity=base[0]
    invested=equity*m
    history=[equity]
    factors=[m]
    for i in range(1,len(base)):
        previous=invested
        invested*=base[i]/base[i-1]
        equity+=invested-previous
        before=equity
        for _ in range(8):
            goal=m*(equity if lag==0 else history[-1])
            equity=before-abs(goal-invested)*gross[i]*fee
        assert equity>0
        invested=goal
        history.append(equity)
        factors.append(invested/equity)
    return np.array(history),np.array(factors)


def run():
    hashes=study.z.pool.shared.old.verified(study.RUN)
    parent=read_json(study.RUN/'protocol.json')
    versions={k:v for k,v in study.CASES.items() if v[0]=='scale'}
    protocol=dict(parent,strategy_id='z3-scale-delay',variants=versions,execution='每日按上一共同收盘权益确定下一收盘放大仓位金额，保留原底层净值收益和敞口，调节按净名义扣费。额外时滞敏感性。',
        scoring='原版恒定倍数逐日对账，复核延迟后最大实际倍数、回撤、Calmar、联合冲击。',
        parent_hashes=hashes,script=study.x.Z1.digest(Path(__file__)))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        refs=read_json(study.RUN/'ledger.json')['paths']
        books=read_json(study.z.pool.source.RUN/'ledger.json')
        results={}
        lines=['# Z2 恒定放大金额延迟复核 v0.1.0','','基准 z2@1.3.0。上一收盘权益决定本次目标金额，模拟组合层调节滞后，原策略内部信号固定。','',
               '|版本|成本|年化|最大回撤|Calmar|实际最高倍数|联合冲击最大损失|','|---|---|---:|---:|---:|---:|---:|']
        for c,b in books.items():
            base=np.array(b['base'])
            dates=b['dates']
            gross=np.array(refs[c][study.BASE]['gross'])
            assets=np.einsum('ij,ijk->ik',np.repeat(b['shares'],4,axis=1),b['signed'])
            results[c]={}
            for k,(_,m) in versions.items():
                original,_=resize(base,gross,m,study.x.Z1.FEES[c],0)
                np.testing.assert_allclose(original,refs[c][k]['nav'],rtol=1e-10)
                nav,factors=resize(base,gross,m,study.x.Z1.FEES[c],1)
                stress=study.stress(nav,assets*factors[:,None],dates)
                stats=study.z.stats(dates,nav,base)
                results[c][k]=dict(stats=stats,stress=stress,peak=float(factors.max()))
                lines.append(f"|{k}|{c}|{stats['cagr']:.2%}|{stats['drawdown']:.2%}|{stats['calmar']:.3f}|{max(factors):.3f}|{stress['joint']['worst']:.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=study.x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={'report.md':study.x.Z1.digest(RUN/'report.md')},results=results))


if __name__=='__main__':
    run()
