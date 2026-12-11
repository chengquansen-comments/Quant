"""Build a standalone I0 report from the registered public and local evidence."""
from argparse import ArgumentParser
from html import escape
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tools.market.all_weather_instrument_i0 import DIR,ROOT,VERSION,END
from tools.market.all_weather_stage1r import csv,js,md,sha
from tools.market.all_weather_stage1r_report import CSS,chart,table

COMT_2020='https://www.sec.gov/Archives/edgar/data/1524513/000119312519304412/d815071d497.htm'
COMT_2021='https://www.sec.gov/Archives/edgar/data/1524513/000119312520324675/d36362d497.htm'
DBC_2025='https://www.sec.gov/Archives/edgar/data/1328237/000119312526083563/dbc-20251231.htm'
INDEX_RULE='https://www.spglobal.com/spdji/en/documents/methodologies/methodology-sp-gsci-dynamic-roll.pdf'


def coverage_chart(q,a,s):
    codes=['QQQ','VTI','RSP','VTV','QUAL','USMV','DBC','PDBC','GSG','COMT','IAU','SGOV']
    fig,(ax,b)=plt.subplots(2,1,figsize=(10.8,7.7),layout='constrained',gridspec_kw={'height_ratios':[2.3,1]})
    sources=[('restated total-return receipt','#087f68',-.15),('split only','#9b7954',.15)]
    for i,key in enumerate(codes):
        p=q[q.symbol.eq(key)]
        for basis,color,offset in sources:
            z=p[p.return_basis.eq(basis)]
            if not z.empty:
                r=z.iloc[0]
                ax.plot(pd.to_datetime([r.common_first,r.common_last]),[i+offset,i+offset],
                        lw=4,color=color,solid_capstyle='butt')
        e=a.loc[a.symbol.eq(key),'mechanism_effective'].iloc[0]
        if '2008-06-02'<e<END:
            ax.scatter(pd.Timestamp(e),i,marker='|',color='#a43b28',s=100,zorder=5)
    ax.set_yticks(np.arange(len(codes)),codes)
    ax.set_xlim(pd.Timestamp('2008-01-01'),pd.Timestamp('2027-02-01'))
    ax.invert_yaxis()
    for color,label in [('#087f68','Local adjusted receipt'),('#9b7954','Catalogue split-only'),('#a43b28','Current mechanism start')]:
        ax.plot([],[],color=color,label=label,lw=3)
    ax.legend(frameon=False,ncols=3,loc='lower right',fontsize=8)
    ax.set_xlabel('Observed file span')
    lengths=[s['diagnostic_cases']['PDBC']['current_mechanism_common_span_years'],
             s['diagnostic_cases']['GSG']['common_span_years'],s['COMT_max_possible_current_mechanism_years']]
    names=['PDBC since index change','GSG common adjusted history','COMT passive-strategy upper bound']
    b.barh(names,lengths,color=['#087f68','#285389','#a43b28'])
    b.invert_yaxis()
    b.axvline(10,color='#666',ls='--',label='10-year guide')
    b.set_xlim(0,21)
    b.set_xlabel('Calendar years')
    b.legend(loc='lower right',frameon=False)
    for i,k in enumerate(lengths):
        b.text(k+.20,i,f'{k:.2f}',va='center',fontsize=9)
    for z in (ax,b):
        z.grid(axis='x',alpha=.20)
        z.spines[['top','right']].set_visible(False)
    return chart(fig,'基金行情时段及策略生效边界',
                 '线段展示本地日期跨度，缺口、零成交和分红口径另列。COMT 为当前策略起点推算的理论上界。')


def render(out):
    s=json.loads((out/'diagnostic_summary.json').read_text('utf-8'))
    a=pd.read_csv(out/'instrument_registry.csv',dtype=str,keep_default_na=False)
    q=pd.read_csv(out/'data_coverage.csv',keep_default_na=False)
    m=pd.read_csv(out/'economic_mechanism_comparison.csv')
    p,g,c=(s['diagnostic_cases'][x] for x in ('PDBC','GSG','COMT'))
    f=table(['工具','已有行情','本轮主要限制','裁决'],[
      ('DBC','4,654 个冻结日','2025-11-10 后商品成分、权重和择月规则一起变化','冻结原基线'),
      ('PDBC',f"{p['common_calendar_dates']:,} 个归档调整日，{p['zero_volume']} 日零成交",
       f"同基准改版后约 {p['current_mechanism_common_span_years']:.2f} 年，缺实际期货移仓及抵押归因",'旧替换已有证据，暂停'),
      ('GSG',f"{g['common_calendar_dates']:,} 个共同调整日",'标准 GSCI 权重与 DBC 篮子不同，能源暴露可能解释差额','普通滚动参照'),
      ('COMT',f"本地拆股价 {c['common_calendar_dates']:,} 日，至 {c['common_last']}",
       f"现行被动策略最多 {s['COMT_max_possible_current_mechanism_years']:.2f} 年，总回报未核实",'暂缓 I1')])
    detail=table(['工具','资产','成立日','披露费率 %','本地含分配价格','主要混淆'],[
      (i.symbol,i.asset_class,i.inception,i.fee_pct+'／'+i.fee_basis,
       '已核归档' if q[q.symbol.eq(i.symbol)].return_basis.str.contains('total.return').any() else '仅有拆股价',
       m.loc[m.symbol.eq(i.symbol),'confounding_exposures'].iloc[0]) for i in a.itertuples()])
    sources=(
       ('DBC 与 PDBC','2025-11-10','共同 DBIQ 改版，沿用旧版本分段',DBC_2025),
       ('COMT','2020-01-31','业绩比较基准改为动态 GSCI，并不计作现行被动策略起点',COMT_2020),
       ('COMT','2021-03-01','约此日期转为现行指数跟踪',COMT_2021),
       ('S&P GSCI Dynamic Roll','2011-01-27','正式指数起点，上市基金和指数历史分开','https://www.spglobal.com/spdji/en/documents/commentary/MarketAttributes_Commodities_Apr_2012.pdf#page=10'),
       ('QQQ','2025-12-22','信托转开放式，费率 20bp 至 18bp，同一指数','https://www.invesco.com/qqq-etf/en/market-outlook/whats-new-about-qqq.html'),
       ('VTI 与 VTV','2026-07-29','CRSP 和相关基金更名，目标保持','https://www.sec.gov/Archives/edgar/data/36405/000003640526000386/f45788d1.htm'),
       ('QUAL','2015-09-01','普通质量转行业中性质量','https://www.sec.gov/Archives/edgar/data/1100663/000119312516478702/d116649d497.htm'),
       ('GLD','2015-03-20','NAV 黄金定价参考从 London PM Fix 迁至 LBMA PM','https://www.ssga.com/us/en/individual/etfs/spdr-gold-shares-gld'))
    csv(out/'public_source_timeline.csv',pd.DataFrame(sources,columns=['symbol_or_index','effective_date','audit_treatment','public_source']))
    body=f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>QuantSaaS 全天候收益载体 I0</title><style>{CSS}</style>
<header><h1>全天候资产收益载体 I0</h1><p>{VERSION} · 行情截止 2026-11-30 · 基线 ERC100-M4375@1.2.0</p>
<p>同篮子展期机制值得检验。当前没有足够资料支持正式工具替换。</p></header>
<main><nav><a href="#commodity">商品机制</a><a href="#coverage">数据覆盖</a><a href="#others">其他资产</a><a href="#decision">裁决与复现</a></nav>
<section id="commodity"><h2>商品展期与基金实施</h2><div class="grid">
<div class="metric"><strong>{s['asset_rows']}</strong>资金工具及参照</div><div class="metric"><strong>{s['prior_inventory_records']}</strong>既有证据条目</div>
<div class="metric"><strong>{s['COMT_max_possible_current_mechanism_years']:.2f} 年</strong>COMT 现行策略最长历史</div></div>
{f}
<p>DBC 已采用 Optimum Yield。PDBC 的主动合约与掉期选择、附属公司和实际抵押同样会影响收益。旧 AI 组合中 DBC 换 PDBC 的年化差为 {100*s['prior_pdbc_delta_cagr']:+.4f} 个百分点，未建立纯展期归因。GSG 与 COMT 可用于机制比对，仍须锁定各期市场品种名义与期限风险。</p>
<p><a href="{DBC_2025}">DBC 监管披露</a> · <a href="{COMT_2021}">COMT 投资目标变更</a> · <a href="{INDEX_RULE}">S&P 动态展期规则</a></p></section>
<section id="coverage"><h2>可交易历史与资料时间</h2>{coverage_chart(q,a,s)}
<p>含分配资料来自历史归档。Alpaca 目录披露的是拆股价，FIRST_OBSERVED 为本系统收到的时间。两者均列出实际日期、交易日缺口、零成交与费率口径。期货目录查询未发现用于这个商品篮子的合同级序列，对手掉期、历史保证金和抵押收益仍待核对。</p>
<p>COMT 发行人 2026-12-08 的 30 日中位价差为 0.17%，仅做样本后流动性横截面。历史买卖价差和市场冲击成本未由成交额反推。</p></section>
<section id="others"><h2>股票、国债、黄金与短债</h2>{detail}
<p>股票替换改变市场 Beta、行业、规模及风格。债券配对要求关键期限 DV01、凸性与票息滚降拆分。GLD 与 IAU 当前费差在约 21.7% 黄金敞口下仅为组合每年约 3.25bp 的费用尺度。短债期限桶、再投资与费用应分开。</p></section>
<section id="decision"><h2>裁决与后续门槛</h2><p><strong>正式主候选为空，建议阶段停在 I0。</strong> 保留在同一商品篮子、同一名义和抵押下比较标准滚动与动态展期的可证伪机制。若只能由能源暴露、抵押收益、成本或单个冲击解释，停止。</p>
<p><a href="evidence_index.md">固定证据索引</a> · <a href="next_experiment_protocol.md">I1 预注册草案</a> · <a href="data_visibility_audit.csv">可见性审计</a></p></section>
</main></html>"""
    md(out/'index.html',body)
    manifest={f.relative_to(ROOT).as_posix():sha(f) for f in sorted(out.rglob('*'))
              if f.is_file() and f.name!='manifest.sha256.json'}
    for code in ('all_weather_instrument_i0.py','all_weather_instrument_i0_report.py'):
        path=ROOT/'tools/market'/code
        manifest[path.relative_to(ROOT).as_posix()]=sha(path)
    js(out/'manifest.sha256.json',dict(version=VERSION,files=manifest))


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('--out',type=Path,default=DIR)
    render(parser.parse_args().out)
