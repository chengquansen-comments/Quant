"""Evaluate the registered AW-RR-LOOP-002 gates on the released paired ledgers."""
import json
import hashlib
from pathlib import Path

import pandas as pd

OUT=Path(__file__).resolve().parent
PRIOR=OUT.parent.parent/'rr-2c'
BASE='S95-RB40'
CAND=BASE+'-SKIP10'


def main():
    support=json.loads((OUT/'support_gate.json').read_text('utf-8'))
    assert support['pass_gate']
    table=pd.read_csv(OUT/'comparison.csv').set_index(['bps','route'])
    frozen=json.loads((PRIOR/'manifest.sha256.json').read_text('utf-8'))
    assert hashlib.sha256((PRIOR/'comparison.csv').read_bytes()).hexdigest()==frozen['files']['comparison.csv']
    old=pd.read_csv(PRIOR/'comparison.csv').query('route=="A0" and mode=="regular" and window=="全期"').set_index('bps')
    residuals=pd.read_csv(OUT/'period_influence.csv')
    gate={}
    lines=['# AW-RR-LOOP-002 小额再平衡过滤执行结果','',
           '已见历史 2008-06-02 至 2026-11-30。两条路径各以 100,000 美元复利，使用美股常规开盘成交、原 DBC 保护与 BIL 储备。',
           '','| 单边成本 | 路径 | 净年化 | 最大回撤 | 日 ES95 | 年化换手 | 累计费用（美元） |',
           '|---|---|---:|---:|---:|---:|---:|']
    parts={}
    savings={}
    for bps in (10,20):
        base,q=table.loc[(bps,BASE)],table.loc[(bps,CAND)]
        for name,r in [(BASE+'@1.0.0',base),(CAND+'@0.1.0',q)]:
            lines.append(f'| {bps}bp | {name} | {r.cagr:.4%} | {r.max_drawdown:.4%} | {r.daily_es95:.4%} | {r.turnover:.4f} | {r.fees_usd:,.2f} |')
        net=q.cagr-base.cagr
        delta=1.-q.turnover/base.turnover
        attr=pd.read_csv(OUT/f'log_attribution_{bps}bp.csv.gz').sum(numeric_only=True)
        assert abs(attr.fees_log_edge+attr.holdings_log_edge-attr.net_log_edge)<1e-11
        top=residuals[residuals.bps.eq(bps)].sort_values('log_edge').groupby('group').tail(1)
        freq=pd.read_csv(OUT/f'decisions_{bps}bp.csv')
        assert len(freq)==221
        share=attr.fees_log_edge/attr.net_log_edge if attr.net_log_edge>0 else None
        parts[str(bps)]=dict(net_cagr_delta=net,relative_turnover_reduction=delta,
            cumulative_fee_savings_usd=base.fees_usd-q.fees_usd,fee_share_positive_log_edge=share,
            skipped=int(freq.skip.sum()),headline_small_prevented=int(((freq.routine_notional<=.1)&~freq.eligible).sum()),
            largest_contribution_removals=top.to_dict(orient='records'))
        savings[bps]=base.fees_usd-q.fees_usd
        gate[f'drawdown_{bps}bp']=bool(q.max_drawdown<=.157748)
        gate[f'ES95_{bps}bp']=bool(q.daily_es95<=1.05*old.loc[bps,'daily_es95'])
        if bps==10:
            gate.update(turnover_reduction_10pct=bool(delta>=.10),cagr_gain_0_05pp=bool(net>=.0005),
                        fees_explain_half=bool(share is not None and share>=.5),
                        leaveouts_positive=bool((top.remaining_log_edge>0.).all()))
        else:gate['20bp_gain_positive']=bool(net>0.)
    result=dict(work_item='AW-RR-LOOP-002',protocol_commit='a3f629e5fe05a9c4720b0326018d8d031e19eecf',
                verdict='HISTORICAL_SCREEN_PASSED' if all(gate.values()) else 'REJECTED',gates=gate,
                observed=parts,formal_candidate=None)
    (OUT/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8')
    f=parts['10']
    lines+=['','## 裁决','',
           f'主口径净年化增量为 {100*f["net_cagr_delta"]:+.4f} 个百分点，冻结门槛为 +0.05 个百分点。年化换手下降 {f["relative_turnover_reduction"]:.3%}，冻结门槛为 10%。实际节省费用 {savings[10]:,.2f} 美元，解释净对数财富增量的 {f["fee_share_positive_log_edge"]:.2%}，门槛为 50%。',
           '',f'10bp 候选实际跳过 {f["skipped"]} 个月末。母本前置检查有 {support["skip_months"]} 个合格小额月末。过滤改变后续实仓，两个次数分别保留。',
           '',f'20bp 净年化增量为 {100*parts["20"]["net_cagr_delta"]:+.4f} 个百分点，实际节省费用 {savings[20]:,.2f} 美元。两档均核对同档 A0 尾损门槛及最大回撤上限。',
           '',f'执行裁决为 **{result["verdict"]}**。逐项布尔判据和最大贡献剔除见 [结果记录](result.json)。',
           '','[冻结研究单](../002_plan.md) · [样本支持](support_gate.json) · [基线复现](baseline_reproduction.json) · [逐项对比](comparison.csv) · [分段](segments.csv) · [费用量级](fee_opportunity.md) · [影响度](period_influence.csv)',
           '','## 复现','',
           '使用 RR-2C 冻结行情、其固定比例 S95-RB40 目标/净值/订单、RB40 目标、总指标及其原始 SHA-256 清单。Python 3.11 和依赖版本见 RR-2C 离线复现包。在项目根目录依次运行：','',
           '```text','python -m tools.market.all_weather_awrr_skip_support','python -m tools.market.all_weather_awrr_skip10 baseline',
           'python -m tools.market.all_weather_awrr_skip10 candidate',
           'python reports/research/all-weather-return-risk-allocation/codex-loops/002/fee_opportunity.py',
           'python reports/research/all-weather-return-risk-allocation/codex-loops/002/summarize.py','```']
    (OUT/'report.md').write_text('\n'.join(lines)+'\n','utf8')
    root=OUT.parents[4]
    sources=[root/'tools/market/all_weather_awrr_skip10.py',root/'tools/market/all_weather_awrr_skip_support.py']
    artifacts=[p for p in OUT.iterdir() if p.is_file() and p.name!='manifest.sha256.json']
    digests={str(p.relative_to(root).as_posix()):hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted([*artifacts,*sources])}
    (OUT/'manifest.sha256.json').write_text(json.dumps(digests,indent=2)+'\n','utf8')


if __name__=='__main__':
    main()
