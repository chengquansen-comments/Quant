"""Replay two intermediate constant targets with the existing frozen engine."""
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_soxs_direct_target as direct
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .soxx_duration_policy import export_account
from .weather_study import cells

three, recent, sizes = direct.three,direct.recent,direct.sizes
SOURCE = three.ROOT/'research/weather_soxs_direct_target_20261106T085251_788507Z'


def run():
    frozen = three.read(SOURCE/'protocol.json')['inputs']
    verify_hashes(frozen)
    days,bars,ends,prices,dividends,pred,_,strict,hashes,_ = sizes.previous.inputs()
    signal_path = direct.timed.prior.PREVIOUS/'signals.json'
    active = three.read(signal_path)['active']
    assert active==three.read(sizes.SOURCE/'signals.json')['active'] and not any(active[d] for d in ends)
    levels = {s:{d:max(1. if v['extra_active'] else .25 if v['original_active'] else 0.,
                       .75 if active[d] else 0.) for d,v in rows.items()} for s,rows in strict.items()}
    stats_path = SOURCE/'results.json'
    old = three.read(stats_path)['scenarios']
    price = three.relative_features(days,prices,ends)
    funding = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    folder = three.ROOT/'research'/('weather_soxs_targets_90_95_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    folder.mkdir(parents=True)
    references = [SOURCE/'accounts'/f'direct{n}.json' for n in (85,100)]
    hashes.update({str(p):sha(p) for p in (signal_path,stats_path,Path(direct.__file__),Path(__file__),*references)})
    save(folder,'protocol.json',dict(inputs={**frozen,**hashes},fixed_targets=[.85,.9,.95,1.],
        new_targets=[.9,.95],cover=.75,execution='next_open',start=three.START,end=recent.END))
    next_day = dict(zip(days,days[1:]))
    results = {}
    parity = 0
    for neutral in (True,False):
        dv = dividends['SOXS'] if neutral else {}
        for mode,(fund,slip) in {'main':(funding,.001),'stress':(2*funding,.003)}.items():
            scenario = ('neutralized' if neutral else 'raw')+'_'+mode
            main = scenario=='neutralized_main'
            rows = {}
            for n in (85,90,95,100):
                sleeves = {}
                for s in three.SYMBOLS:
                    a = direct.replay(bars,ends,price,dv,pred,levels[s],n/100,fund,slip)
                    assert all(next_day[f['signal_date']]==f['execution_date'] for f in a['fills'])
                    sleeves[s] = three.sleeve_account(a)
                    if main and n in (90,95):
                        save(folder,f'sleeves/{n}_{s}.json',export_account(sleeves[s],neutral,fund))
                a = three.combine(sleeves)
                summary = sizes.summarize(a,bars,ends,days)
                if n in (85,100):
                    expected = old[scenario][f'direct{n}']
                    assert all(v==expected[k] for k,v in summary.items())
                    parity+=1
                summary['maximum_close_exposure'] = max(r['exposure'] for r in a['ledger'] if r['date']>=three.START)
                rows[str(n)] = summary
                if main:
                    exported = export_account(a,neutral,fund)
                    if n in (85,100):
                        assert exported==three.read(SOURCE/'accounts'/f'direct{n}.json')
                    save(folder,f'accounts/{n}.json',exported)
            results[scenario] = rows
            print(scenario+' complete',flush=True)
    verify_hashes(hashes)
    save(folder,'results.json',dict(scenarios=results,benchmark_parities=parity))
    lines = ['# SOXS 固定目标 85% 至 100% 同窗比较','',
        f'窗口 {three.START} 至 {recent.END}，最近波段自 {recent.WAVE} 收盘。',
        '沿用原75%防守与恢复规则。唯一新增比较为固定目标90%和95%。',
        '', '|目标|全期年化|全期回撤|Calmar|近期收盘回撤|近期不利价回撤|最高收盘敞口|',
        '|---|---:|---:|---:|---:|---:|---:|']
    for n,m in results['neutralized_main'].items():
        wave = m['wave']
        recent_dd = [f'{wave[k]["drawdown"]:.2%}' for k in ('close','intraday')] if wave['status']=='PASS' else ['失败']*2
        lines.append('|'+ '|'.join([n+'%',*cells(m['full']),*recent_dd,f'{m["maximum_close_exposure"]:.2f}×'])+'|')
    lines += ['',f'旧档指标复现 {parity} 项，主情景账本逐笔复现。四情景和完整账本见 JSON。',
              '使用历史 ETF 价格和资金费代理。']
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))
    print('COMPLETE '+str(folder),flush=True)


if __name__=='__main__':
    run()
