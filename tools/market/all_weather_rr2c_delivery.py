"""Assemble the final standalone report and pinned-evidence file index."""
import html
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market.all_weather_rr2c import OUT
from tools.market.all_weather_stage1r import sha,js


def finalize(out):
    supplement=out/'fixed-scale'
    c=pd.read_csv(supplement/'comparison.csv').query('bps==10 and mode=="regular" and window=="全期"')
    oracle=pd.read_csv(out/'oracle_comparison.csv').query('bps==10')
    oracle=oracle[['route','decision_interval_months','masked_forecast_fraction','cagr','max_drawdown','daily_es95','met_four_numeric_gates']]
    passed=c[c.satisfies_risk].sort_values('cagr',ascending=False)
    oracle_wins=oracle[oracle.met_four_numeric_gates]
    frozen=json.loads((out/'verdict.json').read_text('utf8'))
    doc=(supplement/'findings.md').read_text('utf8')
    mechanism=(out/'mechanism_findings.md').read_text('utf8')
    memo=(out/'oracle_methodology.md').read_text('utf8')
    winning=passed.iloc[0] if len(passed) else None
    final=dict(screened=19,post_screen_counterfactuals=6,first_screen=frozen['leading_historical_route'],
        best_supplement_meeting_dd_es=None if winning is None else str(winning.route),
        best_supplement_cagr=None if winning is None else float(winning.cagr),
        best_supplement_gap_to_SPY=None if winning is None else float(winning.spy_gap),
        numerical_terminal=int(((c.cagr>=.113693)&c.satisfies_risk&(c.calmar>=.7207)).sum())+len(frozen['final_numerical_routes']),
        oracle_numeric_passes_10bp=len(oracle_wins), production_candidate=None,
        classification='Fixed haircuts were designed after seeing J-TREND; same seen period and family-adjusted paired comparisons.')
    js(out/'final_result.json',final)
    cap=(f'六条补充路径中满足回撤和尾损约束的最高净年化为 {winning.cagr:.4%}（{winning.route}），距 SPY 尚差 {100*winning.spy_gap:.3f} 个百分点。'
         if winning is not None else '六条补充路径均未同时达到回撤和尾损约束。')
    text=('已见历史共 19 条初筛路径和 6 条追加历史反事实。'+cap+
          f' 达到终局全部数值门槛的可交易路径为 {final["numerical_terminal"]} 条。')
    marker='<!-- final evidence -->'
    index=out/'index.html'
    base=index.read_text('utf8').split(marker)[0].removesuffix('</html>')
    def section(title,body):return '<h2>'+title+'</h2>'+body
    def table(df):return '<div class="scroll">'+df.to_html(index=False,border=0,float_format=lambda x:f'{x:.5f}')+'</div>'
    def note(s):
        return '<div style="white-space:pre-wrap;font-size:.92rem">'+html.escape(s)+'</div>'
    summary='<aside style="border-left:4px solid #147261;background:#f1f7f5;padding:12px 16px">'+html.escape(text)+'</aside>'
    if summary not in base:
        base=base.replace('</h1>','</h1>'+summary,1)
    supplement_view=c[['route','cagr','max_drawdown','daily_es95','spy_gap','satisfies_risk']]
    content=(section('固定风险资本比例的补充实验',table(supplement_view)+note(doc.split('## 同比例强对照')[-1]))+
             section('配置机制的归因与边界',note(mechanism))+
             section('Oracle 的可达空间与信息代价',table(oracle)+note(memo)))
    index.write_text(base+marker+content+'</html>',encoding='utf8')
    report=out/'report.md'
    report.write_text(report.read_text('utf8').split(marker)[0].rstrip()+'\n\n'+marker+'\n\n'+text+'\n\n'+doc+'\n\n'+mechanism+'\n\n'+memo,encoding='utf8')
    names=sorted(p.relative_to(out).as_posix() for p in out.rglob('*') if p.is_file()
                 and p.name not in ('manifest.sha256.json','evidence_index.md'))
    entries=['# AW-RR RR-2C 收益风险联合配置','',text,'',
      '[中文 HTML 报告](index.html) · [Markdown 报告](report.md) · [离线复现包](reproduce-rr2c.zip) · [校验和](manifest.sha256.json)','',
      '## 研究记录','']
    for file in names:
        if '/paths/' not in '/'+file:entries.append(f'- [{file}]({file})')
    for scope in ('paths','fixed-scale/paths'):
        entries+=['',f'## {scope} 逐日结果、目标与成交','','| 方案 | 逐日持仓与净值 | 目标权重 | 成交账本 |','|---|---|---|---|']
        for file in sorted((out/scope).glob('*.csv.gz')):
            if file.name.endswith('-orders.csv.gz'):continue
            k=file.name.removesuffix('.csv.gz')
            cols=[]
            for suffix,name in [('.csv.gz','净值与持仓'),('-targets.csv','目标'),('-orders.csv.gz','成交')]:
                n=scope+'/'+k+suffix
                cols.append(f'[{name}]({n})' if (out/n).exists() else '沿用 DR-4 冻结记录')
            entries.append('| '+' | '.join([k,*cols])+' |')
    entries+=['','## 源码','']
    src=sorted(Path(__file__).parent.glob('all_weather_rr2c*.py'))
    entries.extend(f'- [{p.name}](../../../../tools/market/{p.name})' for p in src)
    (out/'evidence_index.md').write_text('\n'.join(entries)+'\n',encoding='utf8')
    js(out/'manifest.sha256.json',dict(files={k:sha(out/k) for k in [*names,'evidence_index.md']},
                                      sources={f'tools/market/{p.name}':sha(p) for p in src}))


if __name__=='__main__':
    finalize(OUT)
