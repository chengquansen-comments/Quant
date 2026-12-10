"""Independent historical labels. No prices enter the identification functions."""

from bisect import bisect_left
from itertools import product

import numpy as np
import pandas as pd

from . import spec as s


def prefix(rows, asof):
    return rows[rows.published<asof].copy()


def numeric_state(q):
    if not np.isfinite(q.aws_delta_pp) or not np.isfinite(q.azure_delta_pp):
        demand='缺测或口径断点'
    elif q.aws_delta_pp*q.azure_delta_pp<0.:
        demand='分歧'
    elif min(abs(q.aws_delta_pp),abs(q.azure_delta_pp))<s.THRESHOLDS['d_pp']:
        demand='同向但幅度不足'
    else:
        demand='加速' if q.aws_delta_pp>0 else '减速'
    physical=q.datacenter_vacancy_delta_pp
    price=q.matched_gpu_price_event_pct
    opposite=np.isfinite(physical) and np.isfinite(price) and physical*price>0
    if opposite:
        scarcity='机房与同款GPU报价反向'
    elif pd.isna(physical):
        scarcity='本季无同步机房初报'
    elif abs(physical)<s.THRESHOLDS['vacancy_pp']:
        scarcity='机房变化低于门槛'
    else:
        scarcity='机房见方向，缺同款GPU连续面板'
    return demand,scarcity,'混合' if opposite or demand=='分歧' else '未知'


def quarterly_labels(rows, asof='2026-12-01'):
    visible=prefix(rows,asof)
    periods=pd.period_range('2022Q4',pd.Period(s.END,'Q'),freq='Q')
    table=pd.DataFrame(index=periods)

    def series(kind,name,label,lag=1,change=True):
        y=visible[visible.entity.eq(kind)&visible.series.eq(name)].copy()
        y['quarter']=pd.to_datetime(y.period).dt.to_period('Q')
        y=y.sort_values('published').drop_duplicates('quarter').set_index('quarter').reindex(periods)
        table[label]=y.value
        table[label+'_release']=y.published
        if change:
            same=y.basis.fillna('').eq(y.basis.shift(lag).fillna(''))
            table[label+'_lag_value']=y.value.shift(lag).where(same)
            table[label+'_lag_release']=y.published.shift(lag).where(same)
            table[label+'_delta_pp']=y.value.diff(lag).where(same)

    series('AWS','segment_sales_yoy','aws')
    series('MSFT','azure_yoy','azure')
    series('CBRE','data_center_vacancy','datacenter_vacancy',lag=2)
    series('AWS','aws_p5_h100_on_demand_price_event','matched_gpu_price_event_pct',change=False)
    series('AMZN','cash_capex_intensity','amzn_cash_capex',change=False)
    series('AMZN','fcf_margin','amzn_fcf_margin',change=False)
    cols=['aws_release','aws_lag_release','azure_release','azure_lag_release','datacenter_vacancy_release','datacenter_vacancy_lag_release',
          'matched_gpu_price_event_pct_release']
    # Compare the ISO publication dates only. A cell represents a retrospective record of the last disclosure.
    table['last_input_release']=['' if not dates else max(dates) for dates in
                                  ([str(x) for x in r if pd.notna(x)] for r in table[cols].to_numpy())]
    table['earliest_possible_use']=pd.to_datetime(table.last_input_release,errors='coerce').add(pd.Timedelta(days=1)).dt.strftime('%Y-%m-%d')
    labels=[numeric_state(q) for q in table.itertuples()]
    table[['d_quality','s_quality','a_state']]=pd.DataFrame(labels,index=periods)
    table['state_evidence']='A 未准入'
    table['r_quality']='公司资本开支和现金流代理；AI 新增投入资本回报不可分辨'
    table.index.name='quarter'
    return table.reset_index()


def event_ledger(catalog,days):
    records=[]
    for entry in catalog['events']:
        item={**entry,'sources':' | '.join(entry['sources'])}
        if entry['tier'] in ('B','事件'):
            cut=days.searchsorted(entry['publication'],side='right')
            # Day-close starting mark. Return accrual begins on the following exchange session.
            for period in s.HORIZONS.values():
                end=cut+period
                present=end<len(days)
                records.append(dict(**item,first_eligible=days[cut] if cut<len(days) else '',
                    window_start=days[cut] if cut<len(days) else '',window_end=days[end] if present else '',
                    outcome='完整' if present else '截止日前结果未成熟',horizon=period,retrospective=True))
        else:
            available=days[(days>=entry['start'])&(days<=entry['end'])]
            records.append(dict(**item,first_eligible='',window_start=available[0],window_end=available[-1],
                outcome='完整',horizon=len(available)-1,retrospective=True))
    return pd.DataFrame(records)


def macro_states(data, days):
    """Latest individually visible first prints of GDP and CPI on each market date."""
    def vintage(name):
        rows=data[data.series.eq(name)].sort_values(['published','period'])
        shadow={r.period:(r.published,r.value) for r in rows.itertuples()}
        timeline=[]
        for r in rows.itertuples():
            if not timeline or timeline[-1][1]<r.period:
                timeline.append((r.published,r.period,r.value))
        return shadow,timeline,[r[0] for r in timeline]

    gdp,grecord,gpub=vintage('A191RL1Q225SBEA')
    cpi,crecord,cpub=vintage('CPIAUCNS')

    def cpi_yoy(period,day):
        year=str((pd.Period(period,'M')-12).start_time.date())
        current=cpi.get(period); prior=cpi.get(year)
        if current is None or prior is None or max(current[0],prior[0])>=day:
            return np.nan
        return current[1]/prior[1]-1.

    records=[]
    for day in days:
        gidx=bisect_left(gpub,day)-1
        cidx=bisect_left(cpub,day)-1
        gp,cp,gprev,cprev='', '', '', ''
        growth=inflation=np.nan
        if gidx>=0:
            gp,period,level=grecord[gidx]
            prev=str((pd.Period(period,'Q')-1).start_time.date())
            if prev in gdp and gdp[prev][0]<day:
                gprev,value=gdp[prev]; growth=level-value
        if cidx>=0:
            cp,period,_=crecord[cidx]
            prev=str((pd.Period(period,'M')-3).start_time.date())
            if prev in cpi and cpi[prev][0]<day:
                cprev=cpi[prev][0]
                inflation=(cpi_yoy(period,day)-cpi_yoy(prev,day))*100.
        state='未知'
        if np.isfinite(growth) and np.isfinite(inflation):
            if growth>=0:
                state='过热' if inflation>=0 else '复苏'
            else:
                state='滞胀' if inflation>=0 else '衰退'
        records.append(dict(date=day,macro=state,gdp_acceleration_pp=growth,cpi_yoy_change_3m_pp=inflation,
                             gdp_release=gp,gdp_previous_release=gprev,cpi_release=cp,cpi_previous_release=cprev))
    return pd.DataFrame(records).set_index('date')


def joint(events, macro):
    latest=events[events.horizon.eq(s.PRIMARY_HORIZON)&events.tier.eq('B')].copy()
    latest['macro_at_observation']=macro.macro.reindex(latest.window_start).fillna('未知').to_numpy()
    matrix=[]
    for state,cycle in product(s.CHECK_NAME,s.MACRO):
        slot=latest[latest.state.eq(state)&latest.macro_at_observation.eq(cycle)]
        matrix.append(dict(ai_environment=state,macro_environment=cycle,admitted_a_episodes=0,
                           local_b_events=len(slot),b_event_ids=';'.join(slot.id),admitted=False,
                           conclusion='证据不足，交互效应不可识别'))
    return pd.DataFrame(matrix),latest
