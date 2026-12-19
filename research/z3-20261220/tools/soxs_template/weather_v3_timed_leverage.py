"""Test prior-close gates for financing the actual V3 book above 100% gross."""
import datetime as dt
import math
from pathlib import Path
import statistics

from tools.data_center.storage import UTC, atomic_write
from . import weather_leg_reset3_champion as champion
from . import weather_v3_kline_extension as extension
from . import weather_v3_limit_prices as trade_inputs
from . import weather_v3_leverage_inputs as exposures
from . import weather_v3_timed_leverage_account as account
from .backtest_catalog import read_json
from .current_independent_monitor import load_active
from .outer_research_study import save, sha
from .weather_v3_extreme_soxl import metrics


TARGETS = (1.10, 1.25, 1.50)
MIN_BASE_GROSS = .65
MAX_CAPITAL_MULTIPLE = 1.75
CUTOFF = '2023-12-29'
GATES = ('permission','trend','leader_calm','attack')
NAMES = dict(permission='原策略许可',trend='趋势共振',leader_calm='低波动领涨',attack='回调进攻',
             base='原 V3',constant='恒定融资',matched='同平均敞口')


def gate_flags(bundle, inputs):
    days = bundle['days']
    market = bundle['market']
    closes = {s:[market[s][d]['close'] for d in days] for s in ('QQQ','SOXX')}
    gauges = champion.parent.two.GAUGES
    result = {}
    for i,d in enumerate(days):
        if d not in bundle['signals']:
            continue
        signals = bundle['signals'][d]
        states = [inputs['new_long'][s]['ledger'][d]['state'] for s in gauges]
        risks = [inputs['native_status'][s][d] for s in gauges]
        permission = (signals['SOXX']['bull'] and all(state in ('NORMAL','ATTACK') for state in states)
                      and all(s['new_allowed'] and not (s['weather'] or s['trend'] or s['ml']) for s in risks))
        def rising(rows):
            return sum(rows[s]['above20'] and rows[s]['rising20'] for s in ('SOXX','SMH','XSD')) >= 2
        trend = permission and rising(signals) and all(signals[s]['above200'] for s in gauges)
        q,s = closes['QQQ'],closes['SOXX']
        vol = statistics.stdev(math.log(q[j]/q[j-1]) for j in range(i-19,i+1))*math.sqrt(252)
        yesterday = bundle['signals'].get(days[i-1])
        result[d] = dict(permission=permission, trend=trend,
            leader_calm=trend and vol < .30 and s[i]/s[i-20]>q[i]/q[i-20],
            attack=bool(permission and 'ATTACK' in states and rising(signals) and yesterday and rising(yesterday)))
    return result


def policy(days, market, flags, gate, level):
    targets = {}
    for d in days:
        gross = market[d]['gross_close']/market[d]['nav']
        if gate=='constant':
            multiple = level
        elif gate=='base' or gross < MIN_BASE_GROSS or not flags[d][gate]:
            multiple = 1.
        else:
            multiple = min(MAX_CAPITAL_MULTIPLE,max(1.,level/gross))
        targets[d] = multiple
    return targets


def diagnostics(book, market, baseline, windows):
    ledger = book['ledger']
    out = {}
    for key,(left,right) in windows.items():
        rows = [r for r in ledger if left<=r['date']<=right]
        new_cross,active,shock_loss = 0,0,0.
        for r in rows:
            d=r['date']
            new_cross += r['gross_close']>1.+1e-10 and baseline[d]<=1.+1e-10
            active += r['capital_multiple_open']>1.+1e-10
            signed=market[d]['close_signed_notional']
            loss=r['units']*(-.25*signed['SOXS']+.25*signed['SOXL']+.10*signed['SPY'])
            shock_loss=max(shock_loss,loss/r['nav'])
        out[key] = dict(sessions=len(rows), leveraged_days=active, new_gross_over_one_days=new_cross,
            gross_over_one_days=sum(r['gross_close']>1.+1e-10 for r in rows),
            mean_gross_open=statistics.mean(r['gross_open'] for r in rows),
            mean_gross_close=statistics.mean(r['gross_close'] for r in rows),
            peak_gross_close=max(r['gross_close'] for r in rows), peak_gross_post_open=max(r['gross_post_open'] for r in rows),
            max_shock_loss_fraction=shock_loss,mean_annualized_extra_cost=252*statistics.mean(
                (r['overlay_fee']+r['borrow_cost'])/r['before_open'] for r in rows))
    return out


def matched_multiple(book, baseline):
    # Match gross exposure just after resizing V3 units, before the base strategy's own open trades.
    lo = [r['gross_open'] for r in book['ledger'][1:] if r['date']<=CUTOFF]
    ref = [r['gross_open'] for r in baseline['ledger'][1:] if r['date']<=CUTOFF]
    return max(1.,math.fsum(lo)/math.fsum(ref))


def run():
    check = getattr(exposures,'check',None)
    if check:
        check()
    record,_,record_path=load_active(champion.ACTIVE,version=champion.VERSION)
    sealed=champion.load_bundle()
    trade,trade_hash,_=trade_inputs.load_trade_bars(sealed)
    bundle,_,extension_hash=extension.extend(sealed,trade)
    days=bundle['sample']
    train_days=[d for d in days if d<=CUTOFF]
    windows=dict(full=(days[0],days[-1]),train=(days[0],CUTOFF),holdout=('2024-01-01',days[-1]),
        year2022=('2022-01-01','2022-12-31'),native=(champion.full.FIRST,days[-1]),
        recent=('2026-10-05',days[-1]))
    settings={f'{g}_{round(level*100)}':(g,level) for g in (*GATES,'constant') for level in TARGETS}
    settings={'base':('base',1.),**settings}
    candidates=[k for k,(g,_) in settings.items() if g!='constant' and g!='base']
    costs={s:dict(underlying=c,external_borrow=.10 if s=='stress' else .05,
                  external_trade_fee=.001+c[1]) for s,c in champion.v2.base.SCENARIOS.items()}
    folder=champion.v2.three.ROOT/'research'/dt.datetime.now(UTC).strftime('weather_v3_timed_leverage_%Y%m%dT%H%M%S_%fZ')
    save(folder,'protocol.json',dict(strategy_id=record['id']+'-timed-gross-exposure',baseline=record['id'],
        baseline_sha256=sha(record_path),parameters=dict(cases=settings,base_parameters=record['parameters'],
            capital_multiple_cap=MAX_CAPITAL_MULTIPLE,minimum_base_gross=MIN_BASE_GROSS,qqq_vol_limit=.30),
        initial_capital=1.,windows=windows,costs=costs,data_visibility=dict(end=days[-1],native_start=champion.full.FIRST,
            hashes={**record['inputs'],**record['evidence'],**trade_hash,**extension_hash,
                    **{m.__file__:sha(m.__file__) for m in (exposures,account)},str(Path(__file__)):sha(__file__)}),
        execution='每个完成收盘判断，次开盘按当时净值增减整个原V3持仓包。总名义为实际标的名义绝对值之和除净值。'
                  '许可要求QQQ确认牛市、两份长腿均为常态或回调进攻、两份空腿均允许新增且无晴雨、趋势或模型防守。'
                  '趋势组再要求两持仓尺站上年线且三尺至少两尺在上升MA20上。领涨组额外要求QQQ二十日年化波动低于30%、'
                  'SOXX二十日跑赢QQQ。回调组需至少一份回调进攻且连续两个收盘至少两尺在上升MA20上。'
                  '原敞口至少65%时才向目标110/125/150%放大；已有更高仓位保留原账本。'
                  '放大倍数以收盘总名义确定，介于1和1.75，每个次开盘按扣费后权益重设；未满足回到原V3。'
                  '新增外部借款按日历日计息，所有底层收益及市场成本按持有单位缩放。原成交时钟，非限价分支。',
        scoring='2017–2023 四成本最低年化增量排序，仅含各成本至少20个融资且实际收盘超过100%的交易日。'
                '另选逐成本最大收盘回撤相对原版恶化不超过5个百分点的收益首选。'
                '冻结后再比2024年至今和真实合约段。以训练期主成本平均开盘敞口相同的恒定融资另作对照。'
                '额外展示关闭时点下 SOXS涨25%、SOXL跌25%、SPY跌10%的单次同步冲击。'))
    print('RUN',folder,flush=True)
    try:
        account.check()
        archived=read_json(Path(record['ledger']))
        data,results,training={}, {}, {}
        for scenario,cost in costs.items():
            inputs=champion.scenario_inputs(bundle,scenario)
            raw=champion.fixed_replay(bundle,inputs)
            assert champion.full.score([r for r in raw['ledger'] if r['date']<=record['through_date']],
                {'full':(days[0],record['through_date'])})['full']==record['scenarios'][scenario]['full']
            if scenario=='main':
                assert [r for r in raw['ledger'] if r['date']<=record['through_date']]==archived['ledger']
            market=exposures.market_rows(bundle,inputs,raw)
            flags=gate_flags(bundle,inputs)
            baseline={d:v['gross_close']/v['nav'] for d,v in market.items()}
            terms=dict(trade_fee=cost['external_trade_fee'],borrow_rate=cost['external_borrow'])
            data[scenario]=market,flags,baseline,terms
            training[scenario]={}
            for k,(gate,level) in settings.items():
                targets=policy(train_days,market,flags,gate,level)
                book=account.replay(train_days,market,targets,**terms)
                if book['status']!='ok':
                    training[scenario][k]=dict(failure=book['failure'])
                    continue
                t=metrics(book['ledger'],{'train':windows['train']})['train']
                trained=sum(r['capital_multiple_open']>1.+1e-10 and r['gross_close']>1.+1e-10 for r in book['ledger'])
                training[scenario][k]=dict(cagr=t['cagr'],drawdown=t['drawdown'],active_over_one=trained)
        eligible=[k for k in candidates if all(t[k].get('active_over_one',0)>=20 for t in training.values())]
        def gain(k):
            return min(t[k]['cagr']-t['base']['cagr'] for t in training.values())
        def rank(cases):
            return max(cases,key=lambda k:(gain(k),-settings[k][1])) if cases else 'base'
        best=rank(eligible)
        bounded=rank([k for k in eligible if all(t[k]['drawdown']<=t['base']['drawdown']+.05
                                                   for t in training.values())])
        finalists=list(dict.fromkeys((best,bounded)))
        market,flags,_,terms=data['main']
        unlevered=account.replay(train_days,market,{},**terms)
        matches={}
        for key in finalists:
            t=policy(train_days,market,flags,*settings[key])
            book=account.replay(train_days,market,t,**terms)
            matched=matched_multiple(book,unlevered)
            matches[key]=matched
            settings['matched_'+key]=('constant',matched)
        for scenario,(market,flags,baseline,terms) in data.items():
            cases={}
            for k,(gate,level) in settings.items():
                t=policy(days,market,flags,gate,level)
                book=account.replay(days,market,t,**terms)
                if book['status']!='ok':
                    cases[k]=dict(status=book['status'],failure=book['failure'])
                    continue
                if k=='base':
                    assert all(r['nav']==market[r['date']]['nav'] for r in book['ledger'])
                if k in finalists:
                    prefix=account.replay(train_days,{d:market[d] for d in train_days},
                        {d:t[d] for d in train_days},**terms)
                    assert prefix['ledger']==book['ledger'][:len(train_days)]
                cases[k]=dict(metrics=metrics(book['ledger'],windows),exposure=diagnostics(book,market,baseline,windows),
                              costs=book['costs'],counts=book['counts'],latest_target=t[days[-1]])
                if scenario in ('main','stress') and k in {'base',*finalists,*('matched_'+s for s in finalists)}:
                    save(folder,f'{scenario}_{k}_ledger.json',book)
            if scenario=='main':
                for k in finalists:
                    assert math.isclose(cases[k]['exposure']['train']['mean_gross_open'],
                        cases['matched_'+k]['exposure']['train']['mean_gross_open'],abs_tol=1e-10)
            results[scenario]=cases
            print(scenario,'verified',flush=True)
        report(folder,results,best,bounded)
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'),results=results,
            selection=dict(max_return=best,drawdown_budget=bounded,match_multiples=matches,
                           training=training,eligible=eligible)))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),error=type(exc).__name__,detail=str(exc)))
        raise


def report(folder,results,best,bounded):
    lines=['# 半导体 V3 择时融资与总名义超过净值','',
           f'训练期收益首选 {best}，回撤预算下首选 {bounded}。名义按合约和 ETF 的直接价格计算。',
           '2017–2023 选定规则，2024 年以后与 2026-07-29 起的合约段分开复核。','',
           '|成本|方案|全期年化|最大回撤|Calmar|2024年起年化|合约段收益|新增超100%日数|峰值收盘总名义|',
           '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for scenario,cases in results.items():
        for k in dict.fromkeys(('base','constant_125','permission_125',best,'matched_'+best,bounded,'matched_'+bounded)):
            case=cases[k]
            if 'metrics' not in case:
                lines.append(f"|{scenario}|{k}|{case['failure']}|—|—|—|—|—|—|")
                continue
            m,e=case['metrics'],case['exposure']['full']
            lines.append(f"|{scenario}|{k}|{m['full']['cagr']:.2%}|{m['full']['drawdown']:.2%}|"
                         f"{m['full']['calmar']:.3f}|{m['holdout']['cagr']:.2%}|"
                         f"{m['native']['return_in_window']:.2%}|{e['new_gross_over_one_days']}|{e['peak_gross_close']:.2%}|")
    atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode())


if __name__=='__main__':
    run()
