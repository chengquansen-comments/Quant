"""Render ROLL-0 findings without fetching data or producing a strategy NAV."""
from argparse import ArgumentParser
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market.all_weather_roll0 import DIR,ROOT,VERSION
from tools.market.all_weather_stage1r import js,md,sha
from tools.market.all_weather_stage1r_report import CSS,chart,table


def example_chart(receipt):
    fig,(a,b)=plt.subplots(2,1,figsize=(10.6,6.2),layout='constrained',
                          gridspec_kw={'height_ratios':[1.05,1]})
    t=np.arange(5,10)
    a.bar(t,[80,60,40,20,0],label='Old delivery month',color='#285389')
    a.bar(t,[20,40,60,80,100],bottom=[80,60,40,20,0],label='New delivery month',color='#087f68')
    a.set_xticks(t)
    a.set_ylabel('Reference roll weights (%)')
    a.set_xlabel('Typical S&P GSCI business day')
    a.legend(ncols=2,frameon=False,loc='upper left')
    x=receipt['cases']['fee_and_slippage']
    labels=['Held PnL','Trade to settlement','Commissions','Collateral interest','Cash change']
    values=[float(x['prior_position_mark_pnl']),float(x['trade_to_mark_pnl']),
            -float(x['explicit_fees']),float(x['collateral_pnl']),float(x['ending_cash'])-10000]
    b.bar(np.arange(len(labels)),values,color=['#285389','#a43b28','#a43b28','#087f68','#183656'])
    b.set_xticks(np.arange(len(labels)),labels,fontsize=9)
    b.set_ylabel('Synthetic cash effect (USD)')
    b.axhline(0.,color='#888',lw=.8)
    for j,v in enumerate(values):
        b.text(j,v+(.5 if v>=0 else -.7),str(v),ha='center',va='bottom' if v>=0 else 'top',fontsize=8)
    b.set_ylim(-26,6)
    for z in (a,b):
        z.grid(axis='y',alpha=.22)
        z.spines[['top','right']].set_visible(False)
    return chart(fig,'常规展期名义比例与人工账本现金变化',
                 '上图是常规指数窗口，遇市场例外以对应历史公告为准。下图是完全人工的换仓账本，未使用真实行情。')


def build(out):
    j=lambda n:json.loads((out/n).read_text('utf-8'))
    d=lambda n:pd.read_csv(out/n,keep_default_na=False)
    s=j('diagnostic_summary.json')
    test=j('synthetic_accounting_tests.json')
    methods=d('roll_methodology_registry.csv')
    providers=d('futures_data_source_registry.csv')
    inst=d('instrument_selection.csv')
    m=table(['展期规则','选择','决策时钟','实施窗口','版本缺口'],
        [(r.method,r.eligible_contract,r.decision_clock,r.execution_clock,r.historical_gap) for r in methods.itertuples()])
    w=table(['品种','场所','乘数','状态','可行性限制'],
        [(r.symbol,r.venue,r.multiplier,r.check_result,r.screen_limitation) for r in inst.itertuples()])
    providers_table=table(['数据源','公开覆盖／字段发现','价格与访问','未补齐的数据'],
        [(r.provider,r.from_to,r.access_budget_and_cost,r.reproducibility_gap) for r in providers.itertuples()])
    st='https://www.spglobal.com/spdji/en/documents/methodologies/'
    s10='https://www.sec.gov/Archives/edgar/data/1328237/000119312525270307/dbc-20250930.htm'
    public='https://www.cftc.gov/media/5296/InterimStaffReportNYMEX_WTICrudeOil/download#page=26'
    h=f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>QuantSaaS 商品展期 ROLL-0</title><style>{CSS}</style>
<header><h1>商品期货展期与数据可行性</h1><p>{VERSION} · 研究截止 2026-11-30 · 外部支出 0 美元</p>
<p>公开资料可解释展期规则，人工账本已验证。真实合约、历史规则与可见时点无法拼出共同十年，ROLL-1 暂停。</p></header>
<main><nav><a href="#methods">规则</a><a href="#data">数据与点时</a><a href="#accounting">账本</a><a href="#decision">品种与裁决</a></nav>
<section id="methods"><h2>基准滚动、动态选月与 DBC</h2>{m}
<p>M1 依据相邻适格合约的价格差、远端价格和两个月份间隔评分。按不同商品的候选集合保留或替换。基础候选 k = 3 的 CL、k = 1 的 GC/ZC/NG，以及 S&P 铜的 LME 市场分别登记。2025 年 DBC 同时改选月与品种权重，历史前后只能分列。</p>
<p>第 3 日回看收盘参考值是 M1 主方法。附录中某些衍生指数第 2 日公告，与主方法分开。方法变更生效日可查，不代表逐年月度矩阵及当时通知都可核。</p>
<p><a href="{st}methodology-sp-gsci.pdf">S&P 标准规则</a> · <a href="{st}methodology-sp-gsci-dynamic-roll.pdf">S&P 动态规则</a> · <a href="{s10}">DBC 变更披露</a></p></section>
<section id="data"><h2>独立合约历史尚未取得</h2>
<div class="grid"><div class="metric"><strong>{s['source_rows']}</strong>来源及资料路线</div>
<div class="metric"><strong>{s['required_field_rows']}</strong>必要字段</div>
<div class="metric"><strong>{s['locally_detected_candidate_contract_marks']}</strong>本地筛查的独立合同命中</div>
<div class="metric"><strong>{s['controlled_public_sample_fields']}</strong>明确合同的公开样例字段</div></div>
{providers_table}
<p>连续合约由若干到期月按顺位或算法拼接，某个日点不足以重建当时同日的整条可选曲线。CFTC 对 CLK20 负结算的追溯案例保留为字段证据。CME 免费结算页的午夜披露与交易所原生报文时点不同，禁止使用该历史页面模拟同日收盘成交。</p>
<p><a href="{public}">WTI 公开样例来源</a> · <a href="point_in_time_audit.csv">点时比较</a></p></section>
<section id="accounting"><h2>价格差、成交和资金分开记账</h2>
<p>按逐日结算与实际执行价格，把乘数、持有数量和成交到当日结算差分项计算。显式交易费用只扣一次，实际抵押只计一次。交换名义本金不等于处分现金，负结算按带符号价格差入账。</p>
{example_chart(test)}
<p><a href="roll_accounting_protocol.md">合约级账本公式</a> · <a href="synthetic_accounting_tests.json">人工结果与拒绝条件</a></p></section>
<section id="decision"><h2>五个品种的可行性裁决</h2>{w}
<p><strong>正式主品种为空，ROLL-1 暂停。</strong> WTI 仅作为最小范围询价首选。其余四品种并无更完整的可用证据。保留标准近月、固定次近、固定远月、匹配剩余期限、同名义、同波动和同抵押七类强基准。</p>
<p>先核对 CL 合约级正式结算、发布和修订、移仓可成交价格与当年规则档案，再确定数据预算。Databento 或 CME 的精确使用权及完整报价均未取得。49 美元的第三方价格仅为不完备产品线索。</p>
<p><a href="evidence_index.md">全部固定证据</a> · <a href="minimum_data_request.md">最小采购范围</a> · <a href="next_experiment_protocol.md">后续预注册草案</a></p></section>
</main></html>"""
    md(out/'index.html',h)
    entries={f.relative_to(ROOT).as_posix():sha(f) for f in sorted(out.rglob('*'))
             if f.is_file() and f.name!='manifest.sha256.json'}
    for name in ('all_weather_roll0.py','all_weather_roll0_report.py'):
        f=ROOT/'tools/market'/name
        entries[f.relative_to(ROOT).as_posix()]=sha(f)
    js(out/'manifest.sha256.json',dict(version=VERSION,files=entries))


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('--out',type=Path,default=DIR)
    build(cli.parse_args().out)
