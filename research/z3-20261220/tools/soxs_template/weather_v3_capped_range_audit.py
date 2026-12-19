"""Refine unresolved ETF session bounds for the previously frozen 200% Calmar selection."""
from datetime import datetime
from itertools import product
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_v3_capped_calmar as study
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


SOURCE = 'weather_v3_capped_calmar_20261122T150819_299039Z'


def corner_bounds(row, market, bars):
    assets = [a for a,q in market['post_open_signed_quantity'].items() if q]
    quantities = {a: row['units']*market['post_open_signed_quantity'][a] for a in assets}
    cash = row['after_v3_open'] - sum(quantities[a]*bars[a]['open'] for a in assets)

    def evaluate(prices):
        marked = [quantities[a]*p for a,p in zip(assets, prices, strict=True)]
        equity = cash + math.fsum(marked)
        if equity <= 0:
            raise ValueError('Positive equity required at every corner')
        return math.fsum(abs(x) for x in marked)/equity, equity

    for field, equity, gross in [('open',row['after_v3_open'],row['gross_post_open']),
                                 ('close',row['nav'],row['gross_close'])]:
        marked_gross, marked_equity = evaluate([bars[a][field] for a in assets])
        if not (math.isclose(marked_equity,equity,rel_tol=1e-11) and
                math.isclose(marked_gross,gross,rel_tol=1e-11)):
            raise ValueError('ETF inventory/cash failed open or close reconciliation')
    corners = {}
    for fields in product(('low','high'), repeat=len(assets)):
        corners[fields] = evaluate([bars[a][field] for a,field in zip(assets,fields)])[0]
    # A positive-denominator ratio of affine functions on a box reaches its maximum at a corner.
    # When an asset does touch its reported extreme, all other prices must still lie inside the box.
    witnessed = [min(value for fields,value in corners.items() if fields[i]==field)
                 for i in range(len(assets)) for field in ('low','high')]
    return dict(cash=cash, quantities=quantities, bars={a:bars[a] for a in assets},
                upper=max(corners.values()), attainable_lower=max(row['gross_close'],row['gross_post_open'],*witnessed))


def run():
    parent = study.parent
    champion = parent.champion
    root = champion.v2.three.ROOT
    previous = root/'research'/SOURCE
    binding = read_json(root/'backtest_catalog'/SOURCE/'backtest_record.json')['artifacts_sha256']
    verify_hashes({str(previous/k):v for k,v in binding.items()})
    old, result = (read_json(previous/k) for k in ('protocol.json','results.json'))
    assert result['protocol_sha256'] == binding['protocol.json']
    verify_hashes(old['data_visibility']['hashes'])
    frozen = read_json(previous/'selection.json')['selection']['robust_best']
    assert sha(previous/'selection.json')==result['selection_sha256'] and frozen==result['selection']['robust_best']
    folder = root/'research'/datetime.now(UTC).strftime('weather_v3_capped_range_audit_%Y%m%dT%H%M%S_%fZ')
    save(folder, 'protocol.json', dict(strategy_id=old['strategy_id']+'-session-bound-audit',
        baseline=old['baseline'], baseline_sha256=old['baseline_sha256'], costs=old['costs'], windows=old['windows'],
        parameters=old['parameters'], selected=frozen, initial_equity=old['initial_equity'],
        data_visibility=dict(hashes={**old['data_visibility']['hashes'], str(Path(__file__).resolve()):sha(__file__),
                      **{str(previous/k):v for k,v in binding.items()},str(previous/'selection.json'):result['selection_sha256']}),
        execution=old['execution'], scoring='看过父研究的宽松上界后提出的仓位审计。固定原训练首选，沿用其所有交易、净值、成本和Calmar。'
        '四成本逐一重放。对原常规盘保守上界大于200%的ETF日期，以当日开盘交易后固定库存和现金，'
        '用同一价格向量计算分子分母。全资产日高低范围各顶点同时检验净值为正、取得严格上界，并以开收盘重建核对。'
        '其余日期保留原保守上界；隔夜沿用父研究结论。开盘前后与收盘越线不可用此法消除。'))
    print('AUDIT',folder,flush=True)
    try:
        sealed = champion.load_bundle()
        trades,_,_ = parent.trade_inputs.load_trade_bars(sealed)
        bundle,_,_ = parent.extension.extend(sealed,trades)
        marks = {'SOXS':bundle['etf_soxs'],'SOXL':bundle['etf_soxl'],'SPY':bundle['market']['SPY']}
        days = bundle['sample']
        rule,cap = study.cases()[frozen]
        out = {}
        for scenario, variants in result['results'].items():
            inputs = champion.scenario_inputs(bundle,scenario)
            market = study.account.add_range_bounds(bundle,parent.exposures.market_rows(bundle,inputs))
            targets = study.rules.targets(days,market,bundle,inputs)[rule]
            cost = old['costs'][scenario]
            book = study.account.replay(days,market,targets,gross_cap=cap,trade_fee=cost['external_trade_fee'],
                                        borrow_rate=cost['external_borrow'])
            ledger = book['ledger']
            assert book['status']=='ok' and study.risk(ledger)==variants[frozen]['risk']['full']
            assert parent.metrics(ledger,old['windows'])==variants[frozen]['metrics']
            corrections,upper_by_day = {},{}
            for row in ledger:
                day = row['date']
                upper = row['gross_intraday_upper']
                if upper>study.HARD_LIMIT and day<champion.full.FIRST:
                    bars = {a:{k:bars[day][k] for k in ('low','high','open','close')} for a,bars in marks.items()}
                    bounds = corner_bounds(row,market[day],bars)
                    corrections[day] = dict(coarse_upper=upper,**bounds)
                    upper=min(upper,bounds['upper'])
                upper_by_day[day]=max(upper,*(row[k] for k in study.EXPOSURE_FIELDS[:-1]))
            worst = max(upper_by_day,key=upper_by_day.get)
            out[scenario]=dict(refinements=corrections,peak_upper=upper_by_day[worst],peak_date=worst,
                days_exceeding_or_unresolved=sum(x>study.HARD_LIMIT+1e-10 for x in upper_by_day.values()),
                native_overnight=variants[frozen]['overnight'],metrics=variants[frozen]['metrics'])
        lines = ['# V3 训练首选的盘中仓位复核','',f'冻结方案 {frozen}。下表同期以一致价格计量敞口和净值。','',
                 '|成本|常规盘与开收盘敞口上界峰值|峰值日期|仍有疑问或超限的日数|全期 Calmar|',
                 '|---|---:|---|---:|---:|']
        for name,v in out.items():
            lines.append(f"|{name}|{v['peak_upper']:.2%}|{v['peak_date']}|{v['days_exceeding_or_unresolved']}|"
                         f"{v['metrics']['full']['calmar']:.3f}|")
        atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode())
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'),selected=frozen,results=out))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),error=type(exc).__name__,detail=str(exc)))
        raise


if __name__ == '__main__':
    run()
