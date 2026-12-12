"""Recompute the first work item's CAGR and risk gates from pinned net ledgers."""
from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd


def main():
    here = Path(__file__).resolve().parent
    evidence = here.parent / 'rr-2c'
    expected = json.loads((evidence/'manifest.sha256.json').read_text('utf8'))['files']
    results = []
    for route in ('S95-J-MV', 'S95-RB40'):
        name = f'fixed-scale/paths/{route}.csv.gz'
        file = evidence/name
        assert hashlib.sha256(file.read_bytes()).hexdigest() == expected[name]
        data = pd.read_csv(file, usecols=['bps','mode','date','nav'])
        for (cost,clock), group in data.groupby(['bps','mode']):
            dates = pd.to_datetime(group.date)
            assert len(group)==4654 and dates.is_monotonic_increasing and dates.is_unique
            nav = np.r_[100000.,group.nav.to_numpy()]
            returns = nav[1:]/nav[:-1]-1.
            years = ((dates.iloc[-1]-dates.iloc[0]).days+1)/365.2425
            results.append(dict(route=route,bps=cost,clock=clock,cagr=(nav[-1]/nav[0])**(1/years)-1,
                                max_drawdown=np.max(1-nav/np.maximum.accumulate(nav)),
                                daily_es95=-np.mean(np.sort(returns)[:int(np.ceil(.05*len(returns)))])))
    result = pd.DataFrame(results)
    result.to_csv(here/'001_execution.csv',index=False,float_format='%.12g',lineterminator='\n')
    primary=result[(result.clock=='regular') & (result.bps==10)].set_index('route')
    edge=primary.loc['S95-J-MV','cagr']-primary.loc['S95-RB40','cagr']
    alt=result[(result.route=='S95-J-MV') & (result.bps==20) & (result.clock!='regular')]
    doc=f"""# AW-RR-LOOP-001 执行记录

用 RR-2C 冻结账本的逐日扣费净值复算两条路径。区间为 2008-06-02 至 2026-11-30，初始本金 100,000 美元。按自然日计算年化，以初始本金及历日最高净值计算回撤。

| 10bp 常规开盘 | 净年化 | 最大回撤 | 日 ES95 |
|---|---:|---:|---:|
"""
    for route,row in primary.iterrows():
        doc+=f'| {route}@1.0.0 | {row.cagr:.4%} | {row.max_drawdown:.4%} | {row.daily_es95:.4%} |\n'
    doc+=f'\n原始净年化增量为 {edge*100:+.4f} 个百分点。20bp 下两种额外一日延迟的 S95-J-MV 最大回撤分别为 '+ '、'.join(f'{x:.4%}' for x in alt.max_drawdown)+'。日期均来自已见历史。\n'
    doc+='\n[全成本与时钟复算表](001_execution.csv) · [复算源码](check_001.py)\n'
    (here/'001_execution.md').write_text(doc,encoding='utf8')


if __name__=='__main__':
    main()
