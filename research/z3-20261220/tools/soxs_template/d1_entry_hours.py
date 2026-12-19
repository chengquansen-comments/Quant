"""Compare completed signal bars on the frozen D1 research window."""
from datetime import datetime
import argparse
from types import FunctionType

from tools.data_center.storage import UTC, atomic_write
from . import d1_intraday as d1, d1_inputs as sip
from . import dual_tactical_indicators as basis, dual_tactical_shorts as direct
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


SOURCE = 'd1_intraday_20261124T031045_637148Z'
PERIODS = (5, 10, 15, 30)


HOURS = {'original': (0,180), 'first_hour': (0,60), 'second_hour': (60,120),
         'third_hour': (120,180), 'midday': (180,270), 'afternoon': (270,360)}


def signals(markets, features, sector, step, window=(0,180)):
    bars = markets['SOXL']['minutes']
    start, end = bars[0]['time'], bars[-1]['time'] + direct.MIN
    cutoff = min(start + window[1]*direct.MIN, end - 30*direct.MIN)
    entry = next(((t-start)//direct.MIN for t in range(start+window[0]*direct.MIN+step, cutoff+1, step)
                  if sector < 0 and basis.triggered(features[t],
                  [features[t-n*step] for n in (3, 2, 1)])['trend_all']), None)
    return {'SOXL': {**markets['SOXL'], 'entries': {'daily_sector': entry}}}


def run(by_hour=False):
    root = direct.ROOT / 'research'
    source = root / SOURCE
    old = read_json(source/'results.json')
    reference = read_json(source/'protocol.json')
    hashes = {**reference['data_visibility']['hashes'], str(source/'protocol.json'): old['protocol_sha256'],
              str(source/'ledgers.json'): old['ledger_sha256'], str(source/'results.json'): sha(source/'results.json'),
              __file__: sha(__file__)}
    verify_hashes(hashes)
    prefix = 'd1_entry_hours' if by_hour else 'd1_timeframes'
    folder = root / datetime.now(UTC).strftime(prefix+'_%Y%m%dT%H%M%S_%fZ')
    save(folder, 'protocol.json', dict(strategy_id='d1-entry-hours-v1' if by_hour else 'd1-intraday-timeframes-v1', baseline='daily_sector_SOXL',
        source_run=SOURCE, initial_equity=1., windows=reference['windows'], costs=reference['costs'],
        parameters={**reference['parameters'], **({'entry_windows_minutes_since_open': HOURS} if by_hour else
                     {'test_timeframes_minutes': PERIODS})},
        data_visibility=dict(hashes=hashes, as_of=direct.LAST, case=direct.CASE),
        execution=('固定5分钟。每组只允许在指定时段确认首次入场，按开盘后分钟计，左开右闭，收盘前30分钟停止新信号。沿用原执行账本。'
                   if by_hour else '仅改变已完成信号K线周期。指标周期以根数计，固定开盘后三小时入场窗口，沿用原执行账本。'),
        scoring='已看历史敏感性检验，逐档列收益、回撤和入场数，原前瞻参数维持冻结。'))
    print('RUN', folder, flush=True)
    try:
        calendar = direct.mark_inputs.schedule(direct.mark_inputs.PREVIOUS, direct.LAST)
        data = {a:direct.load_asset(a,calendar)[0] for a in direct.ASSETS}
        sessions,case = direct.assemble(data,calendar,root/direct.CASE_SOURCE/'session_inputs.json')
        reference,_,_ = d1.read_reference()
        _,_,_,daily,_ = sip.load()
        dates = sorted(daily['SOXX'].keys() & daily['QQQ'].keys())
        sector = {}
        import math
        for day in (*sessions,direct.CASE):
            i = dates.index(day)-1
            prev, lag = dates[i], dates[i-20]
            sector[day] = math.log(daily['SOXX'][prev]/daily['SOXX'][lag])-math.log(daily['QQQ'][prev]/daily['QQQ'][lag])
        closes,_ = basis.historical_marks('SOXL', calendar)
        weekend = read_json(reference/'case_weekend_marks.json')['SOXL']
        closes.update({r[0]+basis.FIVE:float(r[4]) for r in weekend})
        closes.update({b['time']+direct.MIN:b['close'] for b in case['SOXL']['minutes']
                       if (b['time']+direct.MIN)%basis.FIVE==0})
        # The frozen indicator warmup starts 320 minutes before the prior close.
        # Use the official July archive for earlier completed bars needed at longer periods.
        _,july,_ = direct.mark_inputs._archive('SOXL','2026-07',None)
        early = {r['time']+direct.MIN:r['close'] for r in july if (r['time']+direct.MIN)%basis.FIVE==0}
        scan = FunctionType(direct.scan_day.__code__,{**direct.scan_day.__globals__,
                            'entry_order':lambda market,rule:market['entries'].get(rule)})
        results, ledgers = {k:{} for k in direct.COSTS}, {k:{} for k in direct.COSTS}
        variants = [(label,5,window) for label,window in HOURS.items()] if by_hour else [
            (f'{period}m',period,(0,180)) for period in PERIODS]
        feature_cache = {}
        first_close = min(closes)
        for label,period,window in variants:
            step = period*direct.MIN
            if period not in feature_cache:
                prices = closes if period==5 else {**{t:p for t,p in early.items() if t<first_close},**closes}
                indicators = FunctionType(basis.technicals.__code__,{**basis.technicals.__globals__,'FIVE':step})
                feature_cache[period] = indicators({t:p for t,p in prices.items() if t%step==0})
            features = feature_cache[period]
            decorated = {d:signals(m,features,sector[d],step,window) for d,m in sessions.items()}
            single = signals(case,features,sector[direct.CASE],step,window)
            for cost,terms in direct.COSTS.items():
                row,ledger,_ = d1.evaluate(decorated,single,'daily_sector_SOXL',terms,scan)
                if label in ('5m','original'):
                    assert row['metrics']==old['results'][cost]['daily_sector_SOXL']['metrics']
                results[cost][label],ledgers[cost][label] = row,ledger
        lines = ['# D1 日内入场时段' if by_hour else '# D1 信号 K 线周期敏感性','',
            '|方案|成本|全段收益|训练收益|10月起收益|最大收盘回撤|入场日|','|---|---|---:|---:|---:|---:|---:|']
        for cost,rows in results.items():
            for period,row in rows.items():
                m = row['metrics']
                lines.append(f"|{period}|{cost}|{m['full']['return_in_window']:.2%}|{m['train']['return_in_window']:.2%}|"
                             f"{m['holdout']['return_in_window']:.2%}|{m['full']['drawdown']:.2%}|{row['entry_days']}|")
        atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))
        save(folder,'ledgers.json',ledgers)
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'),
             ledger_sha256=sha(folder/'ledgers.json'),results=results))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),detail=str(exc)))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--by-hour', action='store_true')
    run(parser.parse_args().by_hour)
