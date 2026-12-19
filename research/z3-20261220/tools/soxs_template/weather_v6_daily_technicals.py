"""Test daily technical context for V6 quotes and ordinary position additions."""

from datetime import datetime
from pathlib import Path
from types import FunctionType, SimpleNamespace

from tools.data_center.storage import UTC, atomic_write
from . import weather_independent_v6_limits as v6
from .backtest_catalog import read_json
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v6_daily_technicals'
GAUGES = ('SOXX','SMH')
GATES = {'weak_both': ('both','weak'), 'weak_long': ('long','weak'),
         'weak_short': ('short','weak'), 'strong_both': ('both','strong')}
LABELS = dict(v6='原 V6', daily_quote='日线增强极限报价', weak_both='日线弱势拦截两腿新增',
              weak_long='日线弱势只拦长腿新增', weak_short='日线弱势只拦空腿新增',
              strong_both='两腿每日强势才允许新增')


def daily_features(bars, days):
    # The indicator helper operates on equally spaced observations. Index by completed sessions.
    days = list(days)
    available = [d for d in days if d in bars]
    if not available or available != days[days.index(available[0]):]:
        raise ValueError('Incomplete daily indicator session sequence')
    step = v6.BASE.indicators.FIVE
    indexed = {(i+1)*step:bars[day]['close'] for i,day in enumerate(available)}
    return {available[stamp//step-1]:row for stamp,row in v6.BASE.indicators.technicals(indexed).items()}


def direction(row):
    votes = (int(row['hist']>0)-int(row['hist']<0) + int(row['rsi']>=55)-int(row['rsi']<=45)
             + int(row['z']>=.75)-int(row['z']<=-.75))
    return int(votes>=2)-int(votes<=-2)


def block_addition(mode, role, asset, reducing, daily_direction):
    scope, gate = mode
    if reducing or asset=='SPY' or scope not in ('both',role):
        return False
    return daily_direction < 0 if gate=='weak' else daily_direction <= 0


def load_with_labels():
    rows = []

    def capture(bundle, calendar, marks):
        labels = v6.tail.label_rows(bundle, calendar, marks)
        rows.extend(labels)
        return labels

    scope = SimpleNamespace(label_rows=capture, tail_features=v6.tail.tail_features)
    load = FunctionType(v6.load_bundle.__code__, {**v6.load_bundle.__globals__, 'tail':scope})
    return load(), rows


def augmented_rows(rows, daily, bundle):
    out = []
    for row in rows:
        signal = bundle['previous'][row['day']]
        if bundle['v6_calendar'][signal][1] != row['cutoff']:
            raise ValueError('Daily features do not match the completed quote session')
        features = daily[row['asset']][signal]
        extra = (features['hist'],features['rsi']-50,features['z'])
        out.append({**row,'x':(*row['x'],*(row['side']*value for value in extra))})
    return out


def gated_replay(bundle, daily, mode):
    estimates = bundle['v6_estimates']
    parent = v6.tail.build_replay(estimates, v6.POLICY, bundle['v6_calendar'])
    exchange = parent.__globals__['ContinuousQuoteExchange']

    class DailyGateExchange(exchange):
        def slices(self, asset, quantity, signal, day, role, gauge, reducing):
            if day >= v6.V5.FIRST and gauge in GAUGES and block_addition(mode,role,asset,reducing,direction(daily[gauge][signal])):
                stamp = self.minutes[asset][day]['pre'][0]['time']
                if signal >= day or bundle['v6_calendar'][signal][1] != stamp:
                    raise ValueError('Daily addition gate used an incomplete session')
                anchor = self.fixed.limit_price(asset,quantity,signal,day)
                side = 1 if quantity>0 else -1
                quote = v6.tail.tail_quote(estimates,v6.POLICY,day,asset,side,anchor)
                return dict(fills=[],attempts=[dict(phase='pre',limit=quote,quantity=quantity,
                                                   from_minute=stamp,reason='DAILY_ADD_VETO')])
            return super().slices(asset,quantity,signal,day,role,gauge,reducing)

    return FunctionType(parent.__code__, {**parent.__globals__, 'ContinuousQuoteExchange':DailyGateExchange})


def execution_stats(orders, bundle, bounds):
    left,right = bounds
    relevant = [o for o in orders if left<=o['date']<=right]
    held = [o for o in relevant if any(s.get('reason')=='DAILY_ADD_VETO' for s in o['stages'])]
    submitted = [o for o in relevant if all(s.get('reason')!='DAILY_ADD_VETO' for s in o['stages'])]
    return dict(**v6.BASE.gap_study.execution_counts(submitted),
                **v6.tail.extreme_statistics(submitted,bundle,bundle['v6_actual_tails']),
                vetoed=len(held), veto_days=len({o['date'] for o in held}), veto_long=sum(o['leg']=='long' for o in held),
                veto_short=sum(o['leg']=='short' for o in held))


def run():
    record,_,path = load_active(v6.ACTIVE,version=v6.VERSION)
    source_folder = Path(record['ledger']).parent
    source_protocol = read_json(source_folder/'protocol.json')
    source = read_json(source_folder/'results.json')
    binding = read_json(v6.V5.ROOT/'backtest_catalog'/source_folder.name/'backtest_record.json')
    refs = {str(source_folder/name):digest for name,digest in binding['artifacts_sha256'].items()}
    if source['protocol_sha256'] != refs[str(source_folder/'protocol.json')]:
        raise ValueError('V6 source replay is not bound to its frozen protocol')
    evidence = {**record['inputs'],**record['evidence'],**refs,str(path):sha(path),str(Path(__file__).resolve()):sha(__file__)}
    verify_hashes(evidence)
    folder = v6.V5.ROOT/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    windows,costs = source_protocol['windows'],source_protocol['costs']
    save(folder,'protocol.json',dict(strategy_id=STUDY,baseline=v6.VERSION,baseline_sha256=sha(path),source_run=source_folder.name,
        windows=windows,costs=costs,initial_equity=source_protocol['initial_equity'],
        parameters=dict(macd=[12,26,9],rsi=14,z_period=20,minimum_warmup=60,rsi_bands=[45,55],z_votes=[-.75,.75],gates=GATES),
        data_visibility=dict(as_of=record['through_date'],hashes=evidence),
        execution='报价版用交易标的对应ETF已完成的日收盘计算MACD、RSI、Z-score，叠加到原15分钟触价模型。'
                  '仓位版用本尺SOXX或SMH日线，三指标至少两票同向。仅裁决原V6普通增加仓位意图。'
                  '全部减仓、SPY防守和四份开盘归位继续走原规则。真实合约从前收下单，ETF代理段沿用原账。',
        scoring='报价模型7至8月拟合、9月后重拟合。按各成本最差Calmar、收益和回撤比较；10月后的37日是已看历史。'
                '分开报告触价模型Brier、计划但被日线拦截的订单、实际成交与尾单。'))
    protocol_hash = sha(folder/'protocol.json')
    print('RUN',folder,flush=True)
    try:
        bundle, rows = load_with_labels()
        series = {'SOXS':bundle['etf_soxs'],'SOXL':bundle['etf_soxl'],
                  **{asset:bundle['market'][asset] for asset in (*GAUGES,'SPY')}}
        daily = {asset:daily_features(bars,bundle['days']) for asset,bars in series.items()}
        enriched = augmented_rows(rows,daily,bundle)
        parts = {key:v6.BASE.between(enriched,bounds) for key,bounds in v6.BASE.WINDOWS.items()}
        forecast = {**v6.SHARED.probabilities(parts['fit'],parts['tune']),
                    **v6.SHARED.probabilities(parts['fit']+parts['tune'],parts['validation']+parts['latest_three'])}
        val = [r for r in parts['validation'] if r['gap']==300]
        prediction = dict(v6=v6.BASE.score_probabilities(val,bundle['v6_estimates']),daily=v6.BASE.score_probabilities(val,forecast))
        print('FORECAST',prediction,flush=True)
        replays = {'v6':v6.replay, 'daily_quote':v6.replay,
                   **{name:gated_replay(bundle,daily,mode) for name,mode in GATES.items()}}
        results = {}
        for cost in costs:
            prepared = v6.scenario_inputs(bundle,cost)
            results[cost] = {}
            for name,replay in replays.items():
                model = {**bundle,'v6_estimates':forecast} if name=='daily_quote' else bundle
                book, _, _, orders, *_ = replay(model,prepared)
                if book['status']!='ok':
                    raise ValueError(f'{cost} {name} replay failed: {book.get("failure")}')
                metrics = v6.V5.limit.lab.metrics(book['ledger'],windows)
                if name=='v6' and metrics!=source['scenarios'][cost]['metrics']:
                    raise ValueError(f'{cost} registered V6 did not reproduce')
                execution = {key:execution_stats(orders,bundle,windows[key]) for key in ('native','tune','validation','latest_three')}
                results[cost][name] = dict(metrics=metrics,execution=execution)
                print('DONE',cost,name,f'{metrics["validation"]["return_in_window"]:.4%}',flush=True)

        comparison = {name:{w:v6.SHARED.comparison(results,name,'v6',w) for w in ('tune','validation','native')}
                      for name in replays if name!='v6'}
        save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=protocol_hash,baseline_verified=True,
             prediction=prediction,windows=windows,scenarios=results,comparisons=comparison))
        lines = ['# 半导体晴雨 V6 日线指标优化', '',
                 '|方案|82 日收益|37 日验证收益|验证最大收盘回撤|压力验证收益|成交／提交|拦截新增|',
                 '|---|---:|---:|---:|---:|---:|---:|']
        for key,title in LABELS.items():
            data = results['main'][key]; overall = data['metrics']['native']; val = data['metrics']['validation']
            stress = results['stress'][key]['metrics']['validation']; fills = data['execution']['validation']
            lines.append(f'|{title}|{overall["return_in_window"]:.2%}|{val["return_in_window"]:.2%}|{val["drawdown"]:.2%}|'
                         f'{stress["return_in_window"]:.2%}|{fills["filled"]}/{fills["orders"]}|{fills["vetoed"]}|')
        atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=protocol_hash,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE',folder,flush=True)


if __name__=='__main__':
    run()
