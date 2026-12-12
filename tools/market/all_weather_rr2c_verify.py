"""Independently reprice reported RR-2C return paths and test the offline bundle."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
import pandas as pd

from tools.market import all_weather_rr2c as core
from tools.market.all_weather_dest1_analysis import slices
from tools.market.all_weather_stage1r import js, sha


PACKAGE = 'reproduce-rr2c.zip'
METRICS = ('cagr','return_total','volatility','max_drawdown','sharpe','sortino','calmar',
           'daily_es95','excess_vol','longest_underwater_sessions','unrecovered_sessions')


def independent_metrics(r, rf, years):
    equity = np.r_[1., np.cumprod(1. + r)]
    level = equity / np.maximum.accumulate(equity)
    excess = r - rf
    sigma = np.std(excess, ddof=1)
    downside = np.sqrt(np.mean(np.square(np.minimum(excess, 0.))))
    annual = equity[-1]**(1./years) - 1.
    worst = 1. - level.min()
    n = int(np.ceil(len(r)*.05))
    peaks = np.flatnonzero(level >= 1.-1e-12)
    gaps = np.diff(np.r_[peaks,len(equity)])-1
    return dict(cagr=annual,return_total=equity[-1]-1.,volatility=r.std(ddof=1)*np.sqrt(252.),
                max_drawdown=worst,sharpe=excess.mean()*np.sqrt(252.)/sigma if sigma else np.nan,
                sortino=excess.mean()*np.sqrt(252.)/downside if downside else np.nan,
                calmar=annual/worst if worst else np.nan, daily_es95=-np.partition(r,n-1)[:n].mean(),
                excess_vol=sigma*np.sqrt(252.),longest_underwater_sessions=max(0,int(gaps.max())),
                unrecovered_sessions=int(gaps[-1]))


def returns(nav):
    values = np.r_[100_000., nav]
    return values[1:]/values[:-1] - 1.


def static_grid_accounts(out, m, guard, compare, years):
    """Price every feasible fixed recipe concurrently with a separate accounting implementation."""
    table=pd.read_csv(out/'oracle_static_grid.csv',float_precision='round_trip').dropna(subset=['cagr'])
    raw=table[['equity','TLT','IEF','GLD','DBC']].to_numpy()
    risky=np.c_[.5*raw[:,0],raw[:,1:],.5*raw[:,0]]
    nav=np.empty((len(m.dates)-m.start,len(table)))
    units=np.zeros_like(risky)
    cash=np.full(len(table),100_000.)
    old_nav=cash.copy()
    rate=.001
    scheduled=set(m.month_ends)
    fees=np.zeros(len(table))
    turn=np.zeros(len(table))
    for day in range(m.start,len(m.dates)):
        close=m.closes[day-1]
        opening=m.opens[day]
        mark=day-1
        cash+=cash*(m.bill_open[day]/m.bill_close[mark]-1.)
        if mark in scheduled or guard[mark]!=guard[mark-1]:
            if mark in scheduled:
                w=risky.copy()
                if guard[mark]:w[:,4]*=.5
            else:
                w=units*close/old_nav[:,None]
                if guard[mark]:
                    w[:,4]=np.minimum(w[:,4],.5*risky[:,4])
                else:
                    headroom=np.minimum(.30-w[:,4],1.-w.sum(axis=1))
                    w[:,4]+=np.maximum(0.,np.minimum(risky[:,4]-w[:,4],headroom))
            change=w*old_nav[:,None]/close-units
            if mark not in scheduled:change[risky[:,4]==0.]=0.
            sell=np.maximum(-change,0.)
            buy=np.maximum(change,0.)
            gross_sell=np.sum(sell*opening,axis=1)
            gross_buy=np.sum(buy*opening,axis=1)
            # For buys beyond sells the BIL transaction also incurs a one-sided fee.
            sales_proceeds=cash+gross_sell*(1.-rate)
            capacity=np.where(sales_proceeds>=gross_sell*(1.+rate),
                (sales_proceeds+rate*gross_sell)/(1.+2.*rate),sales_proceeds-rate*gross_sell)
            fill=np.minimum(1.,np.divide(np.maximum(0.,capacity),gross_buy,
                                         out=np.ones_like(cash),where=gross_buy>0.))
            units=units-sell+buy*fill[:,None]
            gross_buy*=fill
            traded=gross_buy+gross_sell+abs(gross_buy-gross_sell)
            cash=np.maximum(0.,cash+gross_sell-gross_buy-rate*traded)
            fees+=rate*traded
            if day>m.start:turn+=traded/old_nav
        cash+=cash*(m.bill_close[day]/m.bill_open[day]-1.)
        old_nav=cash+np.sum(units*m.closes[day],axis=1)
        nav[day-m.start]=old_nav
    for i,row in enumerate(table.itertuples()):
        values=independent_metrics(returns(nav[:,i]),m.cash_returns[m.start:],years)
        values.update(fee_usd=fees[i],annual_turnover=turn[i]/years)
        compare(values,row,f'fixed recipe {row.grid_id}')
    return len(table)


def fixed_scale_metrics(out,d,rf,periods,compare):
    supplement=out/'fixed-scale'
    comp=pd.read_csv(supplement/'comparison.csv',float_precision='round_trip')
    pairs=pd.read_csv(supplement/'paired_contrasts.csv',float_precision='round_trip')
    routes=set(comp.route)
    refs=routes | set(pairs.reference) | {'SPY','A0'}
    streams={}
    fields=['date','nav','w_SPY','w_QQQ','w_BIL','cost','turnover','bps','mode']
    for k in refs:
        where=supplement if k in routes else out
        series=pd.read_csv(where/'paths'/(k+'.csv.gz'),usecols=fields,float_precision='round_trip')
        for (b,mode),g in series.groupby(['bps','mode']):
            assert g.date.tolist()==list(d)
            streams[k,b,mode]=(returns(g.nav),g)
    for row in comp.itertuples():
        q,f=streams[row.route,row.bps,row.mode]
        base,_=streams['A0',row.bps,row.mode]
        spy,_=streams['SPY',row.bps,row.mode]
        sel, years=periods[row.window]
        x=independent_metrics(q[sel],rf[sel],years)
        x.update(spy_gap=np.prod(1.+spy[sel])**(1./years)-1.-x['cagr'],
                 delta_A0=x['cagr']-np.expm1(np.log1p(base[sel]).sum()/years),
                 fees=f.cost[sel].sum(),turnover=f.turnover[sel & f.date.ne(d.iloc[0]).to_numpy()].sum()/years,
                 stock=(f.w_SPY+f.w_QQQ)[sel].mean(),cash=f.w_BIL[sel].mean())
        compare(x,row,f'{row.route}/{row.mode}/{row.window}')
    for row in pairs.itertuples():
        a=streams[row.route,row.bps,row.mode][0]
        b=streams[row.reference,row.bps,row.mode][0]
        sel,years=periods[row.window]
        x=rf+row.scale_subject*(a-rf)
        y=rf+row.scale_reference*(b-rf)
        delta=np.prod(1.+x[sel])**(1./years)-np.prod(1.+y[sel])**(1./years)
        compare({'cagr_delta':delta},row,f'{row.route} vs {row.reference}/{row.mode}/{row.window}')
    return dict(routes=len(routes),comparison_rows=len(comp),paired_contrasts=len(pairs))


def check_metrics(out):
    m, _, _, guard, _ = core.context()
    d, masks = slices(m)
    rf = m.cash_returns[m.start:]
    days = pd.to_datetime(d)
    periods = {k:(sel, ((days[sel].iloc[-1]-days[sel].iloc[0]).days+1)/365.2425)
               for k,(sel,_) in masks.items()}
    comp = pd.read_csv(out/'comparison.csv',float_precision='round_trip')
    comparison = comp.groupby('route')
    columns=['date','nav','cost','turnover','mode','bps']
    parent = pd.read_csv(out/'paths/RB40.csv.gz',usecols=columns,float_precision='round_trip')
    rb = {key:returns(q.nav) for key,q in parent.groupby(['bps','mode'])}
    diffs={}
    def compare(values, row, context):
        for k,v in values.items():
            obs = getattr(row,k)
            np.testing.assert_allclose(v,obs,rtol=1e-8,atol=2e-10,equal_nan=True,err_msg=f'{context}: {k}')
            if np.isfinite(v):
                diffs[k]=max(diffs.get(k,0.), float(abs(obs-v)))
    for route, reported in comparison:
        data = pd.read_csv(out/'paths'/(route+'.csv.gz'),usecols=columns,float_precision='round_trip')
        for key, ledger in data.groupby(['bps','mode']):
            assert ledger.date.tolist() == list(d)
            r=returns(ledger.nav)
            rows=reported.loc[reported.bps.eq(key[0]) & reported['mode'].eq(key[1])]
            assert rows.window.is_unique and len(rows)>0
            for row in rows.itertuples():
                take, years = periods[row.window]
                values = independent_metrics(r[take],rf[take],years)
                for col,v,scale in (('equal_pair_CAGR',r,row.scale),('equal_parent_CAGR',rb[key],row.parent_scale)):
                    assert 0. <= scale <= 1.
                    scaled=rf[take]+scale*(v[take]-rf[take])
                    values[col] = np.prod(1.+scaled)**(1./years)-1.
                values['costs_usd']=ledger.cost[take].sum()
                values['annual_turnover']=ledger.turnover[take & ledger.date.ne(d.iloc[0]).to_numpy()].sum()/years
                compare(values,row,f'{route}/{key}/{row.window}')

    oracle = pd.read_csv(out/'oracle_comparison.csv').set_index(['route','bps'])
    nav = pd.read_csv(out/'oracle_nav.csv.gz',float_precision='round_trip')
    years = periods['全期'][1]
    checked = set()
    for key, ledger in nav.groupby(['route','bps']):
        assert ledger.date.tolist() == list(d)
        row = oracle.loc[key]
        values=independent_metrics(returns(ledger.nav),rf,years)
        values.update(fee_usd=ledger.cost.sum(),annual_turnover=ledger.turnover.iloc[1:].sum()/years)
        compare(values,row,key)
        checked.add(key)
    assert checked==set(oracle.index)
    n_fixed=static_grid_accounts(out,m,guard,compare,years)
    supplement=fixed_scale_metrics(out,d,rf,periods,compare)
    return dict(comparison_rows=len(comp), routes=len(comparison), oracle_daily_paths=len(checked),
                independently_executed_static_oracle_recipes=n_fixed,
                fixed_scale=supplement,
                dates_per_path=len(d), maximum_absolute_errors=diffs,
                coverage='All published dated NAV paths, full windows, reported subperiods, cash-diluted return, turnover and fee totals, and independent accounting of all feasible hindsight fixed recipes.')


def write_package(out):
    root=Path(__file__).resolve().parents[2]
    relative=core.OUT.relative_to(root)
    previous=core.prev.OUT
    package=previous/'reproduce-rr2b.zip'
    pinned=json.loads((previous/'manifest.sha256.json').read_text('utf8'))['files']
    assert sha(package)==pinned[package.name]
    winner=json.loads((out/'verdict.json').read_text('utf8'))['leading_historical_route']
    with ZipFile(package) as source:
        content={name:source.read(name) for name in source.namelist() if name.startswith(('tools/','reports/'))}
        content['requirements-rr2c.txt']=source.read('requirements-rr2b.txt')
    for name in ('manifest.sha256.json','baseline_reproduction.json','monthly_budget_targets.csv','strategy_comparison.csv'):
        path=previous/name
        if name in pinned:
            assert sha(path)==pinned[name]
        content[path.relative_to(root).as_posix()]=path.read_bytes()
    for name in ('protocol.json','feasibility_protocol.json','verdict.json'):
        content[(relative/name).as_posix()]=(out/name).read_bytes()
    content[(relative/'fixed-scale/protocol.json').as_posix()]=(out/'fixed-scale/protocol.json').read_bytes()
    content['reference/selection_freeze.json']=(out/'selection_freeze.json').read_bytes()
    for path in Path(__file__).parent.glob('all_weather_rr2c*.py'):
        content[path.relative_to(root).as_posix()]=path.read_bytes()
    for tail in ('.csv.gz','-targets.csv','-orders.csv.gz'):
        name=winner+tail
        content['reference/'+name]=(out/'paths'/name).read_bytes()
    content['README-RR2C.md']=('''# RR-2C 离线复现

使用 Python 3.11。依赖版本见 requirements-rr2c.txt。所有行情、协议及策略源码随包提供。
解压到一个新建目录并在包根目录运行以下命令。已有依赖时可离线执行全部研究命令。

```text
python -m pip install -r requirements-rr2c.txt
python -m tools.market.all_weather_rr2c_verify winner
python -m tools.market.all_weather_rr2c base
python -m tools.market.all_weather_rr2c feasibility
python -m tools.market.all_weather_rr2c joint
python -m tools.market.all_weather_rr2c oracle
python -m tools.market.all_weather_rr2c analyze
python -m tools.market.all_weather_rr2c_mechanisms
python -m tools.market.all_weather_rr2c_fixed_scale
python -m tools.market.all_weather_rr2c_verify metrics
```

`winner` 按原始输入重新求解冻结的领先路径，逐行与包内历史参考持仓、净值、成交、费用、目标和时钟比较。
`metrics` 从生成的逐日净值独立复算报告使用的收益、回撤、波动率、Sharpe、Sortino、Calmar、日ES95和水下持续时间，核对等波动收益、换手和费用。Oracle 单独核对有逐日净值的路径。
原筛选收据位于 reference/selection_freeze.json。完整重建会根据包内源码在输出目录生成新的运行收据。
证据数据均来自已见历史。重建输出位于 reports/research/all-weather-return-risk-allocation/rr-2c/。
''').encode('utf8')
    hashes={k:hashlib.sha256(b).hexdigest() for k,b in content.items()}
    content['bundle-sha256.json']=json.dumps(hashes,sort_keys=True,indent=2).encode('utf8')
    p=out/PACKAGE
    with ZipFile(p,'w',compression=ZIP_DEFLATED) as z:
        for name,data in sorted(content.items()):
            attr=ZipInfo(name,(2026,12,12,0,0,0))
            attr.compress_type=ZIP_DEFLATED
            z.writestr(attr,data)
    assert p.stat().st_size<100_000_000
    return p


def winner_check(out):
    root=Path(__file__).resolve().parents[2]
    for file,expected in json.loads((root/'bundle-sha256.json').read_text('utf8')).items():
        assert sha(root/file)==expected,file
    ref=root/'reference'
    best=json.loads((ref/'selection_freeze.json').read_text('utf8'))['selected']
    from tools.market import all_weather_rr2c_feasibility as feasible, all_weather_rr2c_joint as joint
    m,books,_,g,features=core.context()
    with TemporaryDirectory() as temp:
        work=Path(temp)
        module=joint if best in joint.ROUTES else feasible
        routes=module.build(m,books['RB40'],g,features,work)
        core.replay(work,m,best,routes[best],g,'joint' if module==joint else 'feasibility',features)
        checks={}
        for suffix in ('.csv.gz','-targets.csv','-orders.csv.gz'):
            name=best+suffix
            previous=pd.read_csv(ref/name,float_precision='round_trip')
            fresh=pd.read_csv(work/'paths'/name,float_precision='round_trip')
            pd.testing.assert_frame_equal(fresh,previous,rtol=1e-11,atol=2e-9,check_exact=False)
            checks[name]=dict(rows=len(fresh), byte_exact=sha(ref/name)==sha(work/'paths'/name))
    receipt=dict(rebuilt=best, from_extracted_inputs=True, costs=[5,10,20],execution_modes=list(core.dr.MODES),
                 checked_files=checks,source_assets_sha_verified=True, original_run_outputs_used_for_comparison_only=True)
    js(out/'winner_reproduction.json',receipt)
    return receipt


def validate(out):
    metrics=check_metrics(out)
    bundle=write_package(out)
    with TemporaryDirectory() as temp:
        folder=Path(temp)
        with ZipFile(bundle) as z:
            assert z.testzip() is None
            z.extractall(folder)
        env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
        # The only allowed auxiliary PYTHONPATH entries contain installed libraries.
        extra=[p for p in env.get('PYTHONPATH','').split(os.pathsep) if p and not (Path(p)/'tools').exists()]
        env['PYTHONPATH']=os.pathsep.join(extra)
        subprocess.run([sys.executable,'-m','tools.market.all_weather_rr2c_verify','winner'],cwd=folder,env=env,check=True)
        receipt=json.loads((folder/core.OUT.relative_to(Path(__file__).resolve().parents[2])/'winner_reproduction.json').read_text('utf8'))
    result=dict(status='PASS',independent_nav_metrics=metrics,offline_reproduction=receipt,
                zip_bytes=bundle.stat().st_size,zip_sha256=sha(bundle))
    js(out/'independent_reproduction.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('validate','winner','metrics'))
    parser.add_argument('--out',type=Path,default=core.OUT)
    args=parser.parse_args()
    fun={'validate':validate,'winner':winner_check,'metrics':check_metrics}[args.action]
    print(json.dumps(fun(args.out),ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
