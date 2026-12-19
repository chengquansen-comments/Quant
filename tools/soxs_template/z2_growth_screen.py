from pathlib import Path
import csv,gzip,json
import numpy as np

root=Path('data/local/market_research')
gold=root/'aiyuan_gold/20261127T022006_105739Z'
g1=root/'g1/20261129T220648_933483Z'
aw=root/'classic_all_weather/relative_strength_v1_0_0/daily_nav.csv.gz'
z2=Path('data/local/soxs_template/research/z2-baseline-transfer-audit_20261219/ledger.json')


def ledger(path):
    return {r['date']:r['nav'] for r in json.loads(path.read_bytes())['ledger']}


def run():
    lines=['# Z2 第三仓长期增长筛查 v0.1.0','','2017 年首个共同交易日至 2026-11-25。各策略使用原主成本净值。滚动三年为 756 个交易日，窗口重叠。2021-10-06 起与 Z2 同窗计算相关及最差 5% 共同收盘日的平均收益。','',
        '|候选|年化|截至2022年底年化|最大回撤|滚动三年盈利率|最差三年累计|与Z2相关|尾部均收益|',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    with gzip.open(aw,'rt',encoding='utf-8-sig') as f:
        weather={r['date']:float(r['nav']) for r in csv.DictReader(f) if r['case']=='P0-RV10' and r['bps']=='10'}
    assets={'G1.09':ledger(g1/'full_main_G1.09.json'),'GLD':ledger(gold/'full_main_buy_hold.json'),'P0-RV10':weather}
    book=json.loads(z2.read_bytes())['main']
    reference=dict(zip(book['dates'],book['base']))
    dates=sorted(set.intersection(*(set(v) for v in assets.values())))
    dates=[d for d in dates if d>='2017-01-01']
    same=[d for d in dates if d in reference]
    def returns(series):
        v=np.array([series[d] for d in same])
        return v[1:]/v[:-1]-1
    z=returns(reference)
    tail=np.argsort(z)[:int(np.ceil(len(z)*.05))]
    print(dates[0],dates[-1],len(dates),len(tail))
    for name,series in assets.items():
        v=np.array([series[d] for d in dates])
        def annual(arr):
            return (arr[-1]/arr[0])**(252/(len(arr)-1))-1
        early=annual(v[:dates.index('2022-12-30')+1])
        rolling=v[756:]/v[:-756]-1
        r=returns(series)
        lines.append(f'|{name}|{annual(v):.2%}|{early:.2%}|{1-min(v/np.maximum.accumulate(v)):.2%}|{np.mean(rolling>0):.2%}|{min(rolling):+.2%}|{np.corrcoef(z,r)[0,1]:.3f}|{r[tail].mean():+.3%}|')
    lines+=['','年化按 252 个交易日折算。早期 Z2 含代理，三仓联合资金调拨及实际成交尚待独立回放。','',
            '[计算代码](../../tools/soxs_template/z2_growth_screen.py)']
    print(*lines[6:9],sep='\n')
    Path('reports/z2/third-growth-screen.md').write_text('\n'.join(lines)+'\n',encoding='utf8')


if __name__=='__main__':
    run()
