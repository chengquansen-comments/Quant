"""Stage 1R frozen-input verification and shared output utilities."""
import argparse
import gzip
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_stage1 as s
from tools.market import all_weather_stage1_evidence as ev
from tools.market.all_weather_v21 import metrics

PIN = '23c615af40a6d3562d9a0ab378cb73d95a206f73'
VERSION = 'AW-NG-stage1R@1.0.0'
REPO = Path(__file__).resolve().parents[2]
ROOT = s.ROOT
REC = ROOT / 'stage1-recovery'
DUR = ROOT / 'duration-diagnostic'
MAC = ROOT / 'macro-forward'
STAGE = ROOT / 'stage1'
PRIOR_MAC = ROOT / 'macro-risk'
BASELINE = 'ERC100-M4375@1.2.0'
EXPECTED = dict(cagr=.074406338, max_drawdown=.157747603, volatility=.081912858,
                sharpe=.7591165, calmar=.4716797)
REPLAY = ('S0', 'R2-SYNC', 'S-CASH', 'S-CASH-WF', 'S-RISK', 'FIX-IEF5',
          'R1-GOLD63', 'G-MATCH', 'G-MATCH-WF')
INPUTS = ('stage0', 'stage1', 'macro-risk')


def js(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False,
                               default=lambda value: value.item()) + '\n', encoding='utf-8')


def md(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + '\n', encoding='utf-8')


def csv(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    f = data if isinstance(data, pd.DataFrame) else pd.DataFrame(data)
    if path.suffix == '.gz':
        path.write_bytes(gzip.compress(f.to_csv(index=False).encode(), mtime=0))
    else:
        f.to_csv(path, index=False, encoding='utf-8')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(['git', *args], cwd=REPO).decode().strip()


def verify_inputs(preflight=False):
    # In a source bundle there is no Git object store. The receipt records exact SHA256 bytes.
    receipt = REC / 'frozen_input_receipt.json'
    if not preflight or not (REPO / '.git').exists():
        items = json.loads(receipt.read_text(encoding='utf-8'))['files']
        for relative, hashes in items.items():
            assert sha(REPO / relative) == hashes['sha256'], relative
        return len(items)
    scope = [str((ROOT / p).relative_to(REPO).as_posix()) for p in INPUTS]
    lines = git('ls-tree', '-r', PIN, '--', *scope).splitlines()
    items = {}
    for line in lines:
        meta, relative = line.split('\t')
        tagged_hash = meta.split()[-1]
        path = REPO / relative
        size = path.stat().st_size
        raw = path.read_bytes()
        git_blob = hashlib.sha1(f'blob {size}\0'.encode() + raw).hexdigest()
        if git_blob != tagged_hash:
            # Git text working-tree checkout may translate LF to CRLF.
            raw = raw.replace(b'\r\n', b'\n')
            git_blob = hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()
        assert git_blob == tagged_hash, relative
        items[relative] = dict(git_blob=tagged_hash, sha256=sha(path))
    js(receipt, dict(pinned_commit=PIN, files=items))
    return len(items)


def years(dates):
    return ((pd.Timestamp(dates.iloc[-1]) - pd.Timestamp(dates.iloc[0])).days + 1) / 365.2425


def load_audited():
    audit = json.loads((REC / 'baseline_reproduction.json').read_text(encoding='utf-8'))
    if audit['status'] != 'PASSED' or audit['source'] != PIN:
        raise RuntimeError('Stage 1R-A has not passed')
    return s.frozen()


def capture(frame, bench):
    r, b = (s.spy.months(f) for f in (frame, bench))
    up, u = s.spy.capture(r, b, lambda x: x > 0)
    down, d = s.spy.capture(r, b, lambda x: x < 0)
    return dict(up_capture=up, down_capture=down, up_months=u, down_months=d)


def audit(preflight):
    REC.mkdir(parents=True, exist_ok=True)
    js(REC / 'baseline_reproduction.json', dict(status='BLOCKED', source=PIN, version=VERSION))
    ninputs = verify_inputs(preflight)
    m, base, guard, _, shade = s.frozen()
    s.states_test()
    s.replay_tests(m, base, shade)
    s.prefix_tests(m, base, guard, shade)
    specs, levels, _, _, features = s.specs(m, base, guard, shade)
    archive = pd.read_csv(STAGE / 'comparison.csv')
    nav_ref = pd.read_csv(STAGE / 'all_daily_nav.csv.gz')
    c0 = pd.read_csv(ROOT / 'stage0/comparison.csv')
    prior = c0.query("case == @s.old.BASE and bps == 10 and window == '全期'").iloc[0]
    checked = []
    for bps in s.FEES:
        for key in REPLAY:
            f, o = s.replay(m, specs[key], bps, audit=(key == 'R2-SYNC' and bps == 10))
            ref = archive.query("case == @key and bps == @bps and delay == 0 and window == '全期'").iloc[0]
            # The compressed archived NAV is serialized to ten decimal places.
            name = f'{key}_{bps}_0'
            deviation = np.max(np.abs(f.nav - nav_ref[name]))
            assert f.date.equals(nav_ref.date) and deviation < 1e-5, (key, bps, deviation)
            stats = metrics.risk_metrics(metrics.returns(f), m.cash_returns[m.start:], years(f.date))
            stats.update(turnover=f.turnover.sum()/years(f.date),
                         total_cost=f.cost.sum(), avg_BIL=f.w_BIL.mean())
            for name, v in stats.items():
                np.testing.assert_allclose(v, ref[name], rtol=1e-10, atol=1e-9,
                                           err_msg=f'{key}/{bps}/{name}')
            assert np.max(np.abs(f[['w_'+a for a in s.old.ASSETS]].sum(axis=1)-1.)) < 1e-12
            checked.append(dict(case=key, bps=bps, max_nav_error_dollars=float(deviation), **stats))
            if key == 'R2-SYNC' and bps == 10:
                cycle = ev.audit_cycles(f, shade, pd.DataFrame(o), levels[key])
    pinned_cycle = pd.read_csv(STAGE / 'guard_cycles.csv')
    pd.testing.assert_frame_equal(cycle, pinned_cycle, check_exact=False, atol=1e-9, rtol=1e-9)
    full = cycle.loc[~cycle.right_censored]
    assert len(full) == 14 and (full.rebound_gain < 0).all()
    main = next(c for c in checked if c['case']=='S0' and c['bps']==10)
    for k, v in EXPECTED.items():
        np.testing.assert_allclose(main[k], v, atol=6e-8, rtol=0)
    by = archive.query("case == 'S0' and bps == 10 and delay == 0 and window == '全期'").iloc[0]
    spy = pd.DataFrame(dict(date=nav_ref.date, nav=nav_ref['SPY_10_0']))
    c = capture(shade, spy)
    stage0_nav = pd.read_csv(ROOT/'stage0/all_variants_daily_nav.csv.gz',
                             usecols=['date','ERC100-M4375_10bp','SPY_10bp'])
    assert stage0_nav.date.equals(nav_ref.date)
    recomputed = capture(stage0_nav[['date']].assign(nav=stage0_nav['ERC100-M4375_10bp']),
                         stage0_nav[['date']].assign(nav=stage0_nav.SPY_10bp))
    cross_nav_gap = max(abs(stage0_nav['ERC100-M4375_10bp']-nav_ref.S0_10_0).max(),
                        abs(stage0_nav.SPY_10bp-nav_ref.SPY_10_0).max())
    assert cross_nav_gap < 1e-6
    for k in ('up_capture','down_capture'):
        np.testing.assert_allclose(c[k], by[k], atol=1e-10)
        np.testing.assert_allclose(c[k], recomputed[k], atol=1e-10)
    md(REC / 'capture_definition_audit.md', f"""
# 上涨与下跌捕获率复核

| 口径 | 上行 | 下行 | 区间 |
|---|---:|---:|---|
| Stage 0 归档表 | {prior.up_capture:.4%} | {prior.down_capture:.4%} | {prior.start} 至 {prior.end} |
| Stage 0 逐日净值重算 | {recomputed['up_capture']:.4%} | {recomputed['down_capture']:.4%} | {prior.start} 至 {prior.end} |
| Stage 1 S0 | {c['up_capture']:.4%} | {c['down_capture']:.4%} | {by.start} 至 {by.end} |

两版源码均按日净收益复利到自然月，按含成本 SPY 当月净收益正负分组。各组捕获率等于策略月收益的几何均值除以 SPY 月收益的几何均值。正组 {c['up_months']} 月、负组 {c['down_months']} 月，零收益月份排除。分段如切在月中，使用当段内实际交易日形成该月片段。

对照两版逐日基线和 SPY，净值最大的绝对差为 {cross_nav_gap:.2g} 美元。由两份净值分别重算均吻合 Stage 1。Stage 0 已发布对照表的两个捕获率无法由其冻结净值和现存公式复现，具体历史生成原因缺少证据。差异属于旧汇总字段。Stage 1R 全部捕获率重新由同一日账本计算，且使用同一 SPY 基准，此差异不影响晋级裁决。既有 Stage 0 文件原样保留。

保护周期计算独立于月度捕获。谷底为首次保护实际成交至完全恢复实际成交窗口内的 S0 收盘净值最低点。首段包含谷底日，第二段从下一交易日起并包含完全恢复成交日。逐策略完整收益为两段毛收益因子相乘减一，增量是两策略的复利收益差。数据库中净值已反映费用，费用差仅作归因。
""")
    md(REC / 'execution_delay_audit.md', """
# 延迟成交与风险匹配复核

Stage 0 DELAY1 固定原目标，推迟至第二个常规开盘，按延迟开盘前最近可见收盘净值与价格重算份额。Stage 1 固定信号日份额及原目标，到第二个常规开盘按实际开盘价成交。Stage 1R 分别保留 A 和 B。两者都使用可用 BIL 资金、实际成交费和原预算约束。延迟期间不改变队列中原目标；常规信号继续按延迟后的实际持仓独立运行。通过信号日、成交日和份额规则区分执行敏感性。

事后等波动以 BIL 日收益为余量，将风险资产超额日收益乘以区间 [0,1] 内的系数，比较相同实现波动率，无法作为当时可实行的权重规则。事前 8% 对照使用此前 252 日实现波动，于月末更新，仅向下调整并重放持仓、费用和交易。首个观测不足的窗口保留原敞口。

纽约交易所常规收盘出信号，下一普通开盘成交。月末与保护、商品状态同日合并成唯一订单目标，先保留原商品保护后求保护比例。入场风险特征用独立 S0 影子账本，前 252 日不足时为 UNKNOWN。历史前缀验证通过。逐日资产权重与 BIL 总和为 1，逐笔现金约束及逐日资金守恒通过。ETF 总回报面板与 BIL 储备收益均沿用冻结数据。
""")
    js(REC / 'baseline_reproduction.json', dict(status='PASSED', source=PIN, version=VERSION,
       baseline=BASELINE, days=len(shade), monthly_targets=223, input_files=ninputs, checked=checked,
       capture=c, stage0_recomputed_capture=recomputed,
       stage0_published_capture=dict(up=prior.up_capture,down=prior.down_capture),
       stage0_stage1_max_spy_or_s0_nav_diff_dollars=cross_nav_gap,
       complete_cycles=len(full), right_censored_cycles=int(cycle.right_censored.sum()),
       cycles_mean={k:float(full[k].mean()) for k in ('to_trough_gain','rebound_gain','net_increment')},
       positive_cycles=int(full.net_increment.gt(0).sum()), cash_conservation=True, prefix_test=True))
    print(f'Stage 1R-A PASSED: {len(shade)} sessions, {len(checked)} replays, {len(full)} complete cycles', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--bundle', action='store_true', help='verify portable bundle SHA256 receipt')
    audit(not parser.parse_args().bundle)
