"""I0-only verification of existing fund data and point-in-time eligibility.

Reads frozen local receipts and the data catalog in read-only mode. No live market
request, portfolio replacement, strategy optimization, or production writes.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import duckdb
import exchange_calendars as xc
import numpy as np
import pandas as pd

from tools.market.all_weather_stage1r import csv, js, sha

VERSION='AW-NG-INSTRUMENT@1.0.0'
BASE='ERC100-M4375@1.2.0'
START='2008-06-02'
END='2026-11-30'
B0='74c87553eb82c3f0ee76da07819216d2618554c5'
ARCHIVE='87167475e8519c28dfeca9ba2bbf2b75ffde6fe1'
R1='e56aee0e01f7821ebf1567b5612b653063c6a7a7'
BASE_ASSETS=('SPY','TLT','IEF','GLD','DBC','BIL')
EQUITY=('QQQ','VTI','RSP','VTV','QUAL','USMV')
COMMODITY=('PDBC','GSG','COMT')
REFERENCES=('IAU','SGOV')
FROZEN=f'https://github.com/chengquansen-comments/Quant/blob/{R1}/reports/research/all-weather-next-generation'
CODE='tools/market/all_weather_instrument_i0.py'
ROOT=Path(__file__).resolve().parents[2]
DIR=ROOT/'reports/research/all-weather-instrument-selection'
AI=ROOT/'data/local/ai_all_weather'
AW=ROOT/'reports/research/all-weather-next-generation'


def freeze(out):
    js(out/'protocol.json',dict(version=VERSION,stage='I0',research_chain='all-weather-instrument-selection',
      baseline=BASE,baseline_assets=BASE_ASSETS,baseline_period=[START,END],baseline_main_cost_bps=10,
      baseline_evidence=R1,architecture_evidence=B0,architecture_archive=ARCHIVE,
      authorized_scope=['prior archival search','read-only coverage and timing audit','mechanism comparison','I1 protocol draft'],
      equity_candidates=EQUITY,commodity_candidates=COMMODITY,
      wrapper_references_only=REFERENCES,treasury_terms=['TLT','IEF'],
      candidate_screen='No return ranking. Existing-adjusted regular-session source with verifiable method, sufficient common history, identifiable independent mechanism and a replicable risk-matched control.',
      coverage_method='no pre-inception observation; exact XNYS intersections to 2026-11-30 with baseline; separately filter positive volume and require usable adjusted price. Show gaps and mechanism effective dates.',
      history_floor_years=10,macro_segments_minimum=2,case_selection_maximum=1,
      regime_diagnostics_only=True,ops=dict(new_data_collection=False,backtests=False,
        execution=False,production=False,leverage=False,automatic_next_stage=False)))


def source_bytes(path):
    payload=path.read_bytes()
    return gzip.decompress(payload) if path.suffix=='.gz' else payload


def raw_sha(path):
    return hashlib.sha256(source_bytes(path)).hexdigest()


def read_yahoo(path,symbol):
    raw=json.loads(source_bytes(path))['chart']['result'][0]
    meta=raw['meta']
    assert meta['symbol']==symbol,(path,meta['symbol'])
    px=raw['indicators']['quote'][0]
    adj=raw['indicators'].get('adjclose',[{}])[0].get('adjclose')
    t=pd.to_datetime(raw['timestamp'],unit='s',utc=True).tz_convert('America/New_York').strftime('%Y-%m-%d')
    f=pd.DataFrame(dict(date=t,close=px['close'],open=px['open'],volume=px['volume'],
                        adjusted=adj if adj is not None else np.nan))
    assert f.date.is_unique,(symbol,path,'duplicate timestamps')
    events=raw.get('events',{})
    d=events.get('dividends',{})
    split=events.get('splits',{})
    capital=events.get('capitalGains',{})
    order=[]
    for kind,items in [('cash_dividend',d),('split',split),('capital_gains',capital)]:
        for item in items.values():
            day=pd.Timestamp(item['date'],unit='s',tz='UTC').tz_convert('America/New_York').strftime('%Y-%m-%d')
            order.append(dict(date=day,kind=kind,amount=item.get('amount'),split_ratio=item.get('splitRatio')))
    defects=f[['close','open','adjusted']].isna().any(axis=1)|f[['close','open','adjusted']].le(0).any(axis=1)
    good=f[~defects].copy()
    return good,order,int(defects.sum())


def registry(out):
    assets=pd.read_csv(out/'reference/instrument_facts.csv',dtype=str,keep_default_na=False)
    universe=set(BASE_ASSETS+EQUITY+COMMODITY+REFERENCES)
    assert set(assets.symbol)==universe and assets.symbol.is_unique
    assert assets.primary_source.str.startswith('https://').all()
    csv(out/'instrument_registry.csv',assets)
    parts=pd.read_csv(out/'reference/mechanism_requirements.csv',dtype=str,keep_default_na=False)
    assert set(parts.symbol)==universe and parts.symbol.is_unique
    csv(out/'economic_mechanism_comparison.csv',parts[['symbol','reference','economic_mechanism','confounding_exposures',
        'diversification_tradeoff','pre_covered_or_novel','I0_verdict']])
    csv(out/'risk_exposure_requirements.csv',parts[['symbol','reference','common_risk_controls','additional_point_in_time_inputs',
        'simple_comparison','falsifier','I0_verdict']])
    return assets,parts


def visibility(assets,out):
    db=ROOT/'data/local/data_center/catalog.duckdb'
    quotes=ROOT/'data/local/ai_all_weather/market/prices.csv'
    rcpt=AI/'market/market_manifest.json'
    ai_meta=json.loads(rcpt.read_text('utf-8'))
    assert ai_meta['csv_sha256']==sha(quotes)
    frozen=AW/'stage0/normalized_total_return_panel.csv.gz'
    assert sha(frozen)==json.loads((AW/'stage0/protocol.json').read_text('utf-8'))['data_sha256']
    panel=pd.read_csv(frozen).date.astype(str)
    anchor=set(panel[panel.between(START,END)])
    assert len(anchor)==4654
    calendar=set(xc.get_calendar('XNYS',start='1993-01-01',end=END).sessions.strftime('%Y-%m-%d'))
    assert anchor=={d for d in calendar if START<=d<=END}
    universe=assets.symbol.to_list()
    scan=ROOT/'data/local/ai_all_weather'
    bars=[]
    for symbol in universe:
        raws=list(dict.fromkeys([scan/'market/raw'/f'{symbol}.json.gz',
                                 scan/'history/raw'/f'{symbol}.json.gz',
                                 scan/'clock_validation/local-raw'/f'{symbol}.price.json.gz']))
        source_meta=ai_meta['series'].get(symbol,{})
        if source_meta.get('raw_path'):
            archive=(ROOT/source_meta['raw_path']).resolve()
            assert archive.is_relative_to(ROOT)
            if archive.is_file():
                assert raw_sha(archive)==source_meta.get('raw_sha256'),symbol
                raws.insert(0,archive)
        raw_file=next((p for p in raws if p.is_file()),None)
        if raw_file is not None:
            bars.append((symbol,raw_file))
    selected=pd.read_csv(quotes)
    selected=selected[selected.symbol.isin(universe)].copy()
    cat=duckdb.connect(str(db),read_only=True)
    cat.execute('set threads=4')
    local=cat.execute("""select symbol,source,adjustment,visibility,quality,session as date,open,close,volume,
        close_time,available_at,collected_at from bars
        where upper(symbol) in (select unnest(?::VARCHAR[]))
          and interval in ('1d','1Day','1D') and session<=?
        order by symbol,session,source,adjustment""",[universe,END]).fetchdf()
    obs=cat.execute("""select market,source,interval,adjustment,count(*) as n from bars
        where lower(market) like '%commodity%' or lower(market) like '%future%'
        group by all order by 1,2,3,4""").fetchdf()
    cat.close()
    csv(out/'risk_source_catalog_audit.csv',obs)
    records=[]
    audits=[]
    action_rows=[]

    def track(row, frame, evidence, basis, tick_meta=None, defects=0):
        label=row.symbol
        f=frame.copy()
        f=f[f.date.le(END)]
        pre=int(f.date.lt(row.inception).sum())
        attempts=f[f.date.ge(row.inception)]
        duplicated=int(attempts.date.duplicated().sum())
        data=attempts.drop_duplicates('date').sort_values('date')
        d=set(data.date)
        first,last=(data.date.min(),data.date.max()) if len(data) else ('','')
        late=len({day for day in anchor if day>last}) if len(data) else len(anchor)
        splits=int(data.volume.eq(0).sum())
        volumes_missing=int(data.volume.isna().sum())
        positive=set(data.loc[data.volume.gt(0),'date'])
        common=sorted(d&anchor)
        ready=sorted(positive&anchor)
        inside_days={day for day in calendar if first<=day<=last}
        gaps=sorted(inside_days-d)
        if common:
            common_period=(pd.Timestamp(common[-1])-pd.Timestamp(common[0])).days/365.2425
        else:
            common_period=0.
        eligible=sorted(day for day in common if day>=row.mechanism_effective)
        regime=(pd.Timestamp(eligible[-1])-pd.Timestamp(eligible[0])).days/365.2425 if len(eligible)>1 else 0.
        clean=sorted((inside_days&anchor)&positive)
        start_clean=''
        elapsed_clean=0.
        if clean:
            full=sorted(day for day in inside_days&anchor if day<=clean[-1])
            last_bad=max((i for i,day in enumerate(full) if day not in positive),default=-1)
            start_clean=full[last_bad+1]
            elapsed_clean=(pd.Timestamp(clean[-1])-pd.Timestamp(start_clean)).days/365.2425
        records.append(dict(symbol=label,source=evidence,return_basis=basis,start=first,end=last,
             valid_marks=len(data),bad_ohlc_or_adjusted=defects,pre_inception_rows_removed=pre,
             duplicate_dates=duplicated,missing_xnys_inside=len(gaps),away_from_xnys=len(d-calendar),
             missing_tail_to_freeze=late,zero_volume=splits,volume_missing=volumes_missing,
             common_calendar_dates=len(common),common_first=common[0] if common else '',common_last=common[-1] if common else '',
             common_span_years=common_period,common_positive_volume_dates=len(ready),
             last_missing_xnys_inside=gaps[-1] if gaps else '',terminal_positive_volume_start=start_clean,
             terminal_clean_span_years=elapsed_clean,current_mechanism_first_local=eligible[0] if eligible else '',
             current_mechanism_common_span_years=regime,
             median_reported_share_volume_last_21=data.volume.tail(21).median(),
             median_quote_notional_last_21=(
                 (data.close*data.volume).tail(21).median() if basis in ('restated total-return receipt','split only') else np.nan),
             quote_notional_definition=('Yahoo quote close may already be split adjusted' if basis=='restated total-return receipt'
                                       else 'split adjusted price × reported shares' if basis=='split only' else 'not retained')))
        mdict={} if tick_meta is None else tick_meta
        audits.append(dict(symbol=label,input_kind=evidence,dates_meaning='US session date, no pre-inception values',
                           adjustment_basis=basis,**mdict))
    for symbol,path in bars:
        row=assets[assets.symbol.eq(symbol)].iloc[0]
        frame,events,n=read_yahoo(path,symbol)
        for e in events:
            if row.inception<=e['date']<=END:
                action_rows.append(dict(symbol=symbol,source_route=path.relative_to(ROOT).as_posix(),**e))
        manifest=ai_meta['series'].get(symbol,{})
        official_sidecar=path.with_name(path.name.removesuffix('.gz')+'.source.json')
        if official_sidecar.is_file():
            assert json.loads(official_sidecar.read_text('utf-8'))['sha256'] in {sha(path),raw_sha(path)},symbol
        track(row,frame,path.relative_to(ROOT).as_posix(),'restated total-return receipt',
              dict(input_sha256=sha(path),source_payload_sha256=raw_sha(path),raw_artifact_capture_date=manifest.get('fetched_at_utc') or 'archived research receipt, source-specific capture date varies',
                   historical_arrival_status='UNVERIFIED: archived adjusted history',
                   distributions_recorded=sum(e['kind'] in ('cash_dividend','capital_gains') for e in events),
                   splits_recorded=sum(e['kind']=='split' for e in events),
                   distribution_timing_verified=False,
                   price_adjustment_method='Yahoo adjusted close; vendor back-adjustment. Corporate actions in same receipt are not independent verification.'),
              defects=n)
    for row in assets.itertuples():
        symbol=row.symbol
        a=selected[selected.symbol.eq(symbol)]
        if len(a):
            digest=ai_meta['series'][symbol]
            venue_zero=int(a.volume.eq(0).sum())
            assert venue_zero>=0 and a.date.is_unique
            assert a.close.gt(0).all() and a.open.gt(0).all()
            track(row,a,quotes.relative_to(ROOT).as_posix(),'restated total-return derived panel',
                  dict(input_sha256=sha(quotes),raw_artifact_capture_date=digest.get('fetched_at_utc','see AI market manifest'),
                       historical_arrival_status='UNVERIFIED: archived adjusted history',
                       distributions_recorded=np.nan,splits_recorded=np.nan,distribution_timing_verified=False,
                       price_adjustment_method='adjusted close and same-ratio synthetic adjusted open; price-unit comparison only'))
        a=local[local.symbol.eq(symbol)]
        if len(a):
            a=a[a.quality.eq('PASS')]
            usable=a.open.gt(0)&a.close.gt(0)
            result=a[usable]
            if len(result):
                for (source,adj),b in result.groupby(['source','adjustment']):
                    post=(b.available_at>b.close_time)
                    lag=(b.available_at-b.close_time)/(1000*60*60*24.)
                    track(row,b,db.relative_to(ROOT).as_posix()+'::'+source,
                          'split only' if adj=='split' else adj,
                          dict(input_sha256=sha(db),raw_artifact_capture_date=pd.to_datetime(b.collected_at.min(),unit='ms',utc=True).isoformat(),
                               historical_arrival_status='catalogue first observed by QuantSaaS; archive batches are not exchange-original receipts',
                               min_available_at_utc=pd.to_datetime(b.available_at.min(),unit='ms',utc=True).isoformat(),
                               max_available_at_utc=pd.to_datetime(b.available_at.max(),unit='ms',utc=True).isoformat(),
                               rows_available_after_close=int(post.sum()),median_arrival_delay_days=float(lag.median()),
                               distributions_recorded=np.nan,splits_recorded=np.nan,distribution_timing_verified=False,
                               price_adjustment_method='Alpaca split-adjusted catalogue column; dividends must be incorporated separately'),
                          defects=int((~usable).sum()))
    # The baseline panel uses the original homogeneous adjustment pipeline.
    for row in assets[assets.symbol.isin(BASE_ASSETS)].itertuples():
        elected=panel[panel.between(START,END)]
        track(row,pd.DataFrame(dict(date=elected,volume=np.nan)),frozen.relative_to(ROOT).as_posix(),
              'frozen baseline total return',
              dict(input_sha256=sha(frozen),raw_artifact_capture_date='frozen Stage 0 data receipt',
                   historical_arrival_status='historical archive; not new true forward data',
                   distributions_recorded=np.nan,splits_recorded=np.nan,distribution_timing_verified=False,
                   price_adjustment_method='verified from Stage 0 protocol; previous read-only audits also preserve exact NAV'))
    cov=pd.DataFrame(records)
    dat=pd.DataFrame(audits)
    csv(out/'data_coverage.csv',cov.sort_values(['symbol','return_basis'],kind='stable'))
    csv(out/'data_visibility_audit.csv',dat.sort_values(['symbol','adjustment_basis'],kind='stable'))
    csv(out/'corporate_action_audit.csv',pd.DataFrame(action_rows).sort_values(['symbol','date'],kind='stable'))
    assert len(set(cov.symbol))==len(universe)
    return cov,dat


def prior_inventory(out):
    root=ROOT/'data/local/market_research/classic_all_weather'
    ai=AI/'runs/v0.1.0/marginal.csv'
    a=pd.read_csv(ai)
    cases=['B5','SUB-IGV-QQQ','SUB-IEF-VGIT','SUB-IEF-TLT','SUB-IEF-VGLT',
           'SUB-GLD-IAU','SUB-DBC-PDBC','SUB-DBC-CPER','SUB-SGOV-BIL','SUB-SGOV-SHV']
    metric=a.query("bps==10 and window=='full' and case in @cases").set_index('case')
    assert set(metric.index)==set(cases)
    assert metric[['start','end','n']].nunique().eq(1).all()
    original=metric.loc['B5']
    rows=[]
    known=[
        ('SUB-DBC-PDBC','DBC→PDBC','同窗收益接近，资产替换收益不是可识别的展期效率。',
         '商品名义、月份、抵押、税费差并未分别识别；不重复无控制的PDBC替换'),
        ('SUB-DBC-CPER','DBC→CPER','商品宽基替换单一铜，暴露改变大，不是同篮子。',
         '铜的供需敏感性说明浓度风险；本轮不新增该候选'),
        ('SUB-IEF-VGIT','IEF→VGIT','既有AI组合里的中期国债替换。',
         '不同名义久期，不能直接作为M4375独立工具收益'),
        ('SUB-IEF-TLT','IEF→TLT','同类别内期限改变已有回测和防御对比。',
         '要求关键期限DV01和凸性配平，动态利率研究继续关闭'),
        ('SUB-IEF-VGLT','IEF→VGLT','长久期在旧AI底仓有正式替换。',
         '不重复国债动态择时和单类敞口搜索'),
        ('SUB-GLD-IAU','GLD→IAU','已比较实物黄金不同包装，旧回测差值很小。',
         '小费率差、交易溢折、真实共同持仓，现列为参考'),
        ('SUB-SGOV-BIL','SGOV→BIL','短债替换已比较，资料仅覆盖2021起共同窗。',
         '0–3与1–3月期限桶需匹配，SGOV上市未满10年'),
        ('SUB-SGOV-SHV','SGOV→SHV','既有短债替换。',
         '不同期限亦非包装因果差，I0不纳入新候选'),
        ('SUB-IGV-QQQ','IGV→QQQ','既有AI组合中的QQQ替代和科技β对照。',
         '不是当前冻结SPY→QQQ单腿实验；不把股风差异说成工具效率')]
    for case,pair,result,confound in known:
        m=metric.loc[case]
        rows.append(dict(study='AI全天候@0.1.0',case=case,pair=pair,window=m.start+'..'+m.end,bps=10,
                         evidence_type='existing one-leg AI portfolio comparison, no new run',
                         original_cagr=original.cagr,replacement_cagr=m.cagr,cagr_delta=m.cagr-original.cagr,
                         original_vol=original.vol,replacement_vol=m.vol,original_mdd=original.mdd,
                         replacement_mdd=m.mdd,conclusion=result,unverified=confound,
                         source=ai.relative_to(ROOT).as_posix(),source_sha256=sha(ai)))
    docs=[
      ('Stage 0',AW/'stage0/protocol.json','六资产冻结及SPY/BIL对照','固定底仓参数与完整扣费账本','当前基线只能引用原版本'),
      ('Stage 1',AW/'stage1/stage1_index.md','固定IEF、固定BIL及原工具风险','固定对照与R2风险配平已登记','未分解商品合同/展期与抵押收益'),
      ('Stage 1M',AW/'macro-risk/macro_candidate_verdicts.md','宏观观察','前瞻条件、首发资料与依赖保留','不能把同期通胀解释为商品择时'),
      ('Stage 1R',AW/'stage1-recovery/stage1r_index.md','名义利率与债券久期','P-NOM未超过纯价格模型，原研究链关闭','这里只登记期限/结算构造而非择时'),
      ('BASE-0',ROOT/'reports/research/all-weather-base-architecture/prior_research_inventory.csv','16项历史查重','原底仓结构和恢复证据已验收','此轮只扩机制及数据可行性'),
      ('v2.1',root/'risk-parity-v2_1_0/report.md','长期代理与反转价值','基于既有ETF、久期风险和商品期限结构数据缺口','代理和ETF实盘样本分开'),
      ('v3.0',root/'risk-parity-v3_0_0/duration.md','静态缩久期与动态对照','同久期控制需保留，未升级动态久期','研究上没有新的动态利率授权'),
      ('v4.0',root/'risk-parity-v4_0_0/report.md','稳健战略底仓与工具暴露','沿用六资产和已有历史代理，模组无自动升级','宏观暴露归因不代表不同工具alpha'),
      ('v5.0',root/'risk-parity-v5_0_0/conclusions.md','DBC边际价值和等风险SPY基准','现有资产前沿已审查，DBC边际机会成本较高','不等价于同篮子更优展期'),
      ('AI资产档案',AI/'asset_research/asset_selection.md','同类ETF费率、流动性和持仓快照','已有IAU、PDBC、国债候选及SGOV对照','2026当前持仓仅横截面，历史合约暴露缺'),
      ('AI市场时钟',AI/'clock_validation/delivery/assets/README.md','VTV、USMV、QQQ 风格输入','VTV、USMV用于非AI组股票暴露；QQQ宽池或科技β','未找到完整原冻结六资产单腿风格替换'),
      ('AI历史扩展',AI/'history/数据血缘.md','GSG和指数代理','留有实际GSG总回报来源及指数/其他基金历史','指数组不能混为可交易历史。未见COMT合约级roll'),
      ('AI宏观类比',AI/'clock_research/analogues.md','PDBC和DBC曲线解释','既有风格、供需与预期经济放缓角色登记','对应风险非手续费因子，不复做故事')]
    for study,source,pair,desc,gap in docs:
        assert source.is_file(),source
        if source.suffix=='.md':
            assert source.read_text('utf-8').strip()
        rows.append(dict(study=study,case='read-only review',pair=pair,window=START+'..'+END if study.startswith('Stage') or study=='BASE-0' else 'see versioned archive',
                         evidence_type='archived research review',conclusion=desc,unverified=gap,
                         source=source.relative_to(ROOT).as_posix(),source_sha256=sha(source)))
    x=pd.DataFrame(rows)
    csv(out/'prior_research_inventory.csv',x)
    return x


def run(out):
    freeze(out)
    a,mechanisms=registry(out)
    q,v=visibility(a,out)
    priors=prior_inventory(out)
    valid=q[q.return_basis.str.startswith('restated ')]
    summary=dict(version=VERSION,stage='I0',decision='NO_MAIN_CANDIDATE',asset_rows=len(a),
        original_baseline=BASE,prior_inventory_records=len(priors),original_stage1r_evidence=R1,
        orig_base0_evidence=B0,original_base0_closure=ARCHIVE,main_candidate=None,next_task=None,
        diagnostic_cases={},market_collector_started=False,replacement_backtest_run=False,
        new_prices_fetched=False,production_changed=False,safe_to_run_I1=False)
    for ticker in ('PDBC','GSG','COMT'):
        choices=valid[valid.symbol.eq(ticker)].sort_values('return_basis',ascending=False)
        selected=(choices.iloc[0] if len(choices) else q[q.symbol.eq(ticker)].iloc[0])
        summary['diagnostic_cases'][ticker]={k:selected[k] for k in [
          'return_basis','common_first','common_last','common_span_years','common_calendar_dates',
          'common_positive_volume_dates','zero_volume','terminal_positive_volume_start',
          'current_mechanism_first_local','current_mechanism_common_span_years','missing_tail_to_freeze']}
    for ticker in EQUITY+REFERENCES:
        summary['diagnostic_cases'][ticker]=dict(local_TR=bool(valid.symbol.eq(ticker).any()),
                                               status=mechanisms.loc[mechanisms.symbol.eq(ticker),'I0_verdict'].iloc[0])
    # Calendar arithmetic only. Earlier COMT fund prices cannot extend the tracked regime.
    summary['COMT_max_possible_current_mechanism_years']=(pd.Timestamp(END)-pd.Timestamp('2021-03-01')).days/365.2425
    summary['market_catalogue_commodity_futures_rows']=int(pd.read_csv(out/'risk_source_catalog_audit.csv').n.sum())
    summary['prior_pdbc_delta_cagr']=float(priors.loc[priors.case.eq('SUB-DBC-PDBC'),'cagr_delta'].iloc[0])
    js(out/'diagnostic_summary.json',summary)
    print(json.dumps(summary,default=lambda x:x.item(),ensure_ascii=False),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=DIR)
    p.add_argument('--freeze',action='store_true')
    args=p.parse_args()
    if args.freeze:
        freeze(args.out)
    else:
        run(args.out)
