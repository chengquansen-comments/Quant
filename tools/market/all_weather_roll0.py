"""ROLL-0. Existing-data audit and synthetic-only futures accounting checks."""
import argparse
import gzip
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import duckdb
import pandas as pd

from tools.market.all_weather_stage1r import csv, js, sha

ROOT=Path(__file__).resolve().parents[2]
DIR=ROOT/'reports/research/all-weather-commodity-roll'
PRIOR=ROOT/'reports/research/all-weather-instrument-selection'
I0='2c2e2e46ecda5581205ee1f0048167856803c4f7'
I0_CLOSE='6a679ffa3ff44dd427a583e36f86016b4bb1c5ba'
I0_URL=f'https://github.com/chengquansen-comments/Quant/blob/{I0}/reports/research/all-weather-instrument-selection'
VERSION='AW-NG-ROLL@1.0.0'
CUTOFF='2026-11-30'
SYMBOLS=('CL','GC','HG','ZC','NG')


def freeze(out):
    js(out/'protocol.json',dict(version=VERSION,stage='ROLL-0',research_chain='all-weather-commodity-roll',
      i0_evidence=I0,i0_closure=I0_CLOSE,baseline='ERC100-M4375@1.2.0',cutoff=CUTOFF,
      review_scope=['ROLL-0A rule vintages','ROLL-0B existing local data and bounded public sample evidence',
                    'ROLL-0C five-instrument selection by documented quality only','ROLL-0D synthetic ledger checks'],
      methods=['M0 S&P GSCI standard','M1 S&P GSCI Dynamic Roll','M2 DBC DBIQ Optimum Yield as reference only'],
      candidate_symbols=SYMBOLS,priority='CL first for feasibility, no return ranking',
      minimum_years=10,minimum_conditions=2,contango_and_backwardation_min_each=8,event_years=3,
      external_budget_usd=0,paid_orders=False,new_production_collection=False,bulk_download=False,
      historical_strategy_pnl=False,portfolio_replacement=False,roll_1_authorized=False,
      time_rule='Compare documented effective_at, first receipt and decision clock. Date-only public notices conservatively available next eligible full trading session.',
      synthetic_tests='Signed settlement differences and independent trade-to-mark legs, nonnegative cash/fully collateralized notional, separate margin, fees, collateral, delivery, timing. Neither real prices nor returns enter tests.'))


def catalogue(out):
    market=ROOT/'data/local/data_center/catalog.duckdb'
    conn=duckdb.connect(str(market),read_only=True)
    conn.execute('set threads=4')
    q=conn.execute("""select upper(symbol) as symbol, market, source, adjustment, interval,
       count(*) as marks, min(session) as first, max(session) as last
       from bars
       where (lower(market) like '%future%' or lower(market) like '%commodit%'
          or regexp_full_match(upper(symbol), '(CL|GC|HG|ZC|NG)[FGHJKMNQUVXZ][0-9]{1,4}'))
          and session<=?
       group by all order by 1,2,3,4,5""",[CUTOFF]).fetchdf()
    conn.close()
    csv(out/'local_catalog_findings.csv',q)
    q['classification']='catalogue hit, contract identity needs verification'
    references=[]
    for path in (ROOT/'data/local/ai_all_weather/history/raw/GC-F.json.gz',):
        if not path.is_file():
            continue
        a=json.loads(gzip.decompress(path.read_bytes()))['chart']['result'][0]
        ticks=pd.to_datetime(a['timestamp'],unit='s',utc=True).tz_convert('America/New_York').strftime('%Y-%m-%d')
        references.append(dict(symbol='GC=F',source='archived Yahoo chart',classification='continuous; no back-adjustment independently verified',
                          mark_count=len(ticks),first=min(ticks),last=max(ticks),exchange_metadata=a['meta'].get('exchangeName'),
                          source_sha256=sha(path),raw_ref=path.relative_to(ROOT).as_posix()))
    csv(out/'local_continuous_archive.csv',references or pd.DataFrame(columns=['symbol','classification','mark_count']))
    return q,references


def old_evidence(out):
    m=json.loads((PRIOR/'manifest.sha256.json').read_text('utf-8'))
    readings=[
        ('candidate_selection.md','I0 unresolved attribution, no ETF candidate'),
        ('next_experiment_protocol.md','Exposure controls, conditional design, I1 blocked'),
        ('economic_mechanism_comparison.csv','Existing comparisons PDBC, GSG and COMT'),
        ('public_source_timeline.csv','2025 benchmark change and COMT lineage'),
        ('data_coverage.csv','ETF market marks, not futures curve'),
        ('data_visibility_audit.csv','Local FIRST_OBSERVED and adjusted quote distinctions'),
        ('risk_exposure_requirements.csv','Missing point-in-time exposure matching inputs'),
        ('risk_source_catalog_audit.csv','Previously empty futures contract query'),
        ('diagnostic_summary.json','Closure context and blockers')]
    rows=[]
    for f,role in readings:
        path=PRIOR/f
        assert sha(path)==m['files'][path.relative_to(ROOT).as_posix()],path
        rows.append(dict(study='AW-NG-INSTRUMENT@1.0.0',path=f,link=f'{I0_URL}/{f}',sha256=sha(path),reason=role))
    csv(out/'prior_evidence_inventory.csv',rows)


def D(v):
    return Decimal(str(v))


def settle(cash, previous, current, position, multiplier, trades, interest, margin, stress_floor,
           known_until=None, decision=None, blackout=None, execution=None, stress_cap=True):
    """All inputs synthetic. Quantities signed at actual synthetic execution prices."""
    if known_until is not None and decision is not None and known_until>decision:
        raise ValueError('MARK_NOT_KNOWN')
    if blackout is not None and execution is not None and execution>=blackout:
        raise ValueError('DELIVERY_RISK')
    q={k:D(v) for k,v in position.items()}
    old_pnl=sum((qty*D(multiplier[k])*(D(current[k])-D(previous[k])) for k,qty in q.items()),D(0))
    exec_pnl=D(0)
    fees=D(0)
    turnover=D(0)
    for k,delta,price,fee in trades:
        change,fill=D(delta),D(price)
        exec_pnl+=change*D(multiplier[k])*(D(current[k])-fill)
        turnover+=abs(change)*D(multiplier[k])*abs(fill)
        fees+=abs(change)*D(fee)
        q[k]=q.get(k,D(0))+change
    cash_end=D(cash)+old_pnl+exec_pnl+D(interest)-fees
    marked=sum(abs(v)*D(multiplier[k])*abs(D(current[k])) for k,v in q.items())
    stress=sum(abs(v)*D(multiplier[k])*max(abs(D(current[k])),D(stress_floor)) for k,v in q.items())
    if D(margin)<0 or D(margin)>cash_end:
        raise ValueError('MARGIN_CAP')
    if stress_cap and stress>cash_end:
        raise ValueError('NOTIONAL_CAP')
    if any(v<0 for v in q.values()):
        raise ValueError('LONG_ONLY')
    return dict(ending_cash=cash_end,prior_position_mark_pnl=old_pnl,trade_to_mark_pnl=exec_pnl,
                explicit_fees=fees,collateral_pnl=D(interest),marked_gross_notional=marked,
                stress_notional=stress,encumbered_margin=D(margin),free_cash=cash_end-D(margin),
                turnover_notional=turnover,positions=q)


def synthetic(out):
    b={'OLD':80,'NEAR':100,'FAR':100}
    mult={'OLD':10,'NEAR':10,'FAR':10}
    ledger=settle(10000,b,b,{'OLD':10},mult,[('OLD',-10,80,0),('FAR',8,100,0)],0,3000,20)
    assert ledger['ending_cash']==D(10000) and ledger['marked_gross_notional']==D(8000)
    standard=settle(10000,b,b,{'OLD':10},mult,[('OLD',-10,79.9,.25),('NEAR',8,100.1,.25)],2,3000,20)
    dynamic=settle(10000,b,b,{'OLD':10},mult,[('OLD',-10,79.9,.25),('FAR',8,100.1,.25)],2,3000,20)
    assert standard['ending_cash']==dynamic['ending_cash']==D('9979.5')
    assert standard['trade_to_mark_pnl']==D(-18) and standard['explicit_fees']==D('4.5')
    assert standard['ending_cash']==standard['encumbered_margin']+standard['free_cash']
    nxt=dict(OLD=80,NEAR=103,FAR=105)
    st=settle(standard['ending_cash'],b,nxt,standard['positions'],mult,[],2,3000,20)
    dr=settle(dynamic['ending_cash'],b,nxt,dynamic['positions'],mult,[],2,3000,20)
    assert dr['ending_cash']-st['ending_cash']==D(160)
    neg=settle(10000,{'OLD':2},{'OLD':-3},{'OLD':1},{'OLD':100},[],0,500,25)
    assert neg['ending_cash']==D(9500) and neg['stress_notional']==D(2500)
    roll_before=settle(10000,{'OLD':80,'FAR':100},{'OLD':82,'FAR':103},
                      {'OLD':10},{'OLD':10,'FAR':10},[('OLD',-10,81,.25),('FAR',8,102,.25)],0,3000,20)
    assert roll_before['prior_position_mark_pnl']==D(200) and roll_before['trade_to_mark_pnl']==D(-20)
    for label,kwargs in [
      ('MARK_NOT_KNOWN',dict(known_until=datetime(2020,1,2,23,tzinfo=timezone.utc),
                             decision=datetime(2020,1,2,21,tzinfo=timezone.utc))),
      ('DELIVERY_RISK',dict(blackout=datetime(2020,1,3,tzinfo=timezone.utc),
                           execution=datetime(2020,1,3,tzinfo=timezone.utc))),
      ('NOTIONAL_CAP',dict(stress_floor_override=200)),
      ('MARGIN_CAP',dict(margin_override=10001))]:
        stress=kwargs.pop('stress_floor_override',20)
        margin=kwargs.pop('margin_override',3000)
        try:
            settle(10000,b,b,{'OLD':10},mult,[],0,margin,stress,**kwargs)
        except ValueError as err:
            assert str(err)==label,(err,label)
        else:
            raise AssertionError(label)
    document=dict(synthetic_only=True,all_passed=True,
       cases=dict(contango_at_settle=ledger,fee_and_slippage=standard,dynamic_initial=dynamic,
                  standard_next=st,dynamic_next=dr,negative_mark=neg,intraday_rebalance=roll_before,
                  rejected=['MARK_NOT_KNOWN','DELIVERY_RISK','NOTIONAL_CAP','MARGIN_CAP']),
       exact_pair_ending_cash_difference_usd=160,
       unit='USD, Decimal values serialized as strings',truth='synthetic arithmetic only')
    (out/'synthetic_accounting_tests.json').write_text(json.dumps(document,indent=2,default=str)+'\n',encoding='utf-8')


def assemble(out, local, references):
    x=out/'reference'
    source=pd.read_csv(x/'sources.csv',keep_default_na=False)
    methods=pd.read_csv(x/'methods.csv',keep_default_na=False)
    timeline=pd.read_csv(x/'methodology_timeline.csv',keep_default_na=False)
    inst=pd.read_csv(x/'instruments.csv',keep_default_na=False)
    sample=pd.read_csv(x/'wti_20200420_public_sample.csv',keep_default_na=False)
    assert tuple(inst.symbol)==SYMBOLS and len(sample)==3 and sample.derived_symbol.eq('CLK20').all()
    assert sample.loc[sample.field.eq('settlement'),'value_usd_per_barrel'].iloc[0]==-37.63
    assert len(set(source.source_id))==len(source)
    assert source.source_url.str.startswith('https://').all()
    csv(out/'roll_methodology_registry.csv',methods)
    csv(out/'methodology_version_timeline.csv',timeline)
    csv(out/'futures_data_source_registry.csv',source)
    # Dated non-price documentation and one explicitly identified government event sample.
    a=source[['source_id','access_test','access_budget_and_cost','redistribution','reproducibility_gap','disposition','source_url']].copy()
    a['checked_date_china']='2026-12-11'
    a['actual_authorized_spend_usd']=0
    a['sample_sha256']=''
    a.loc[a.source_id.eq('CFTC_WTI'),'sample_sha256']=sha(x/'wti_20200420_public_sample.csv')
    a['ten_year_complete_local_receipt']=False
    csv(out/'data_access_feasibility.csv',a)
    dims=[
      ('商品和交易所','verified product sheets','schema only + product docs','market aggregate','Identity and venue matching needed; HG vs LME copper'),
      ('独立期货合约代码','CFTC one CL month; exchange UI current','schema only definitions','no dated identities','Canonical venue root full expiry, check instrument-id recycling'),
      ('交割月份','one CFTC May sample; CME specification','schema only definitions','no','Full date and deliverable mapping needed'),
      ('首次交易日','no historical interval','definition or first observation to validate','no','Day first trade is not necessarily listing effective date'),
      ('最后交易日','current rule and one CL event only','expiry metadata plus exchange schedule','no','Historical holiday, early close and rule changes needed'),
      ('第一通知日','contract rules only, no historical table','rulebook/clearing calendar join, not inferred from expiration','no','Verify each expiry and exceptions; where not applicable document basis'),
      ('每日结算价','one CFTC signed settlement','statistics settle flags, actual/theoretical and prelim/final','index level/ranked reference only','No daily complete dated-contract reconstruction'),
      ('开盘及可成交价格','one CFTC opening reference, CME reference columns','opening stat and actual trades/quotes target window','no','First print does not verify actual fills or bid/ask cost'),
      ('合约乘数','current official specifications','contract definition mapping','no','Historical multipliers and quotation units require versions'),
      ('成交量','venue public reports and definitions','session volume and cleared volume schema','weekly COT is not volume','Cleared volume as-of date and preliminary revisions'),
      ('持仓量','CME web prev day conventions','OI stat with reference timestamp','market weekly COT only','Cannot assign aggregated OI to individual expiries'),
      ('交易日历','current venue hours and index calendar','session rules and exchange closure archive needed','index business days','Record both calendars, exceptions and time zones'),
      ('合约币种','USD product specifications','definition currency and unit','no','HG and fully replicated S&P copper market not interchangeable'),
      ('历史商品篮子权重','method and some annual notes','not supplied by quote feed','current CPW and partial archives','Historical public CPW and same basket weights required'),
      ('指数规则版本','current PDFs and dated change notices','not supplied by quote feed','partial version history','Need effective/start timestamps and each yearly eligibility matrix'),
      ('抵押资产收益','FRED DTB3 reference, not actual','not supplied by quote feed','hypothetical TR collateral','Use common actual or separately frozen cash return basis'),
      ('期货交易成本','contract ticks; full execution quotes unknown','quote, fee, venue and settlement routes separately validate','no','Commission, clearing, bid/ask and market impact by contract'),
      ('发布时间和修订','website publication vs release distinct','ts_recv/ts_ref/flags only documented','COT typical schedule; method dates incomplete','No vintage-aligned audit accepted yet')]
    c=pd.DataFrame(dims,columns=['required_field','public_evidence','licensed_source_capability_unverified','non_replayable_reference','remaining_gap'])
    c['complete_dated_history_in_local_catalog']=False
    csv(out/'contract_field_coverage.csv',c)
    life=[
        ('five CME products','Databento GLBX.MDP3','2010-06 per vendor',CUTOFF,
         'in-principle dataset span, not acquired or independently validated','REAL_DATED_CONTRACT_SCHEMA_ONLY','Unknown per contract and original publication'),
        ('five CME products','CME DataMine','not independently verified',CUTOFF,
         'official route commercial history','LICENSED_NO_LOCAL_PANEL','Unknown'),
        ('CL only','FinzData offer','2007-01-02','2026-11-10','limited published claim and package ceiling, not acquired',
         'DECLARED_DATED_OHLC_NOT_VERIFIED_SETTLEMENT','Unknown'),
        ('CLK20 only','CFTC field receipt','2020-04-20','2020-04-20','one sample trade session, no contemporaneous timestamp',
         'REAL_DATED_SAMPLE_ONLY','not measurable'),
        ('M1 method change regime','published rule boundary only','2017-01-06 after close',CUTOFF,
         'less than ten years after documented eligibility change. Full-window earlier matrices unverified',
         'HISTORICAL_MATRIX_GAP','not measurable'),
        ('five products','local DuckDB','none verified','none verified','read-only qualified catalogue query',
         'NO_DATED_CONTRACT_PANEL','not measurable')]
    for row in references:
        life.append((row['symbol'],row['source'],row['first'],row['last'],'source metadata: continuous not enough',
                     'LOCAL_CONTINUOUS_ONLY','zero per-expiry observations'))
    csv(out/'historical_coverage.csv',pd.DataFrame(life,columns=['subject','source','first','last','coverage_verification',
         'type','historical_missingness']))
    timing=[
        ('M0','CPW, contract schedule, event exclusions','pre-announced, actual archived calendar unverified','Missing old matrices and notice receipt','Require before applicable roll window'),
        ('M1','third-day close DCRP and matrix','information beyond third-day close only when received','No original receipt or historical rule matrix','At least next permissible execution after decision, versioned exception path'),
        ('M2','2025 DBIQ switch','filing date precedes official effective date','Full earlier methodology editions and timestamps not obtained','Use change boundary only, not intraday signal proof'),
        ('CME public','settlements with midnight delayed publication','midnight CT public version, not exchange settlement instant','Initial exchange distribution is not identical to public webpage time','Never backdate a webpage download to trade-date close'),
        ('Databento','ts_event vs ts_recv vs ts_ref','separate exchange event, vendor arrival, observation reference','No actual entitled archive retrieved. Need flags, revision and missing settlements','Use as-of timestamps and correction precedence, not today-vintage fill'),
        ('CFTC COT','Tuesday reference normally Friday release','market report timing','Exceptional release timestamp and no tenor-level OI','Macro/position context only'),
        ('CFTC special case','trade session CLK20 2020-04-20','published later in retrospective report','Actual market announcement timestamp unknown','Historical sample verification, not executable input'),
        ('Local catalogue','FIRST_OBSERVED','QuantSaaS local receipt, not contemporaneous exchange release','Directly dated futures not verified','Do not infer a historical trading timestamp from seeing later archives')]
    csv(out/'point_in_time_audit.csv',pd.DataFrame(timing,columns=['record','value','verified_clock','gap','policy']))
    inst['main_candidate']=False
    inst['local_dated_marks_detected']=inst.symbol.map(lambda k:int(local.loc[
        local.symbol.str.match(fr'^{k}[FGHJKMNQUVXZ][0-9]+$'),'marks'].sum()))
    inst['check_result']=inst.symbol.map(dict(CL='PREFERRED_FOR_BOUNDED_DATA_REQUEST_ONLY',
         GC='BLOCKED_CONTINUOUS_ONLY',HG='BLOCKED_LME_MAPPING_AND_DATED_PANEL',
         ZC='BLOCKED_DATED_PANEL_AND_CALENDAR',NG='BLOCKED_DATED_PANEL_AND_LIQUIDITY'))
    inst['ten_year_common_rule_evidence']=False
    inst['same_notional_collateral_frame_ready']='synthetic only'
    csv(out/'instrument_selection.csv',inst)
    js(out/'diagnostic_summary.json',dict(version=VERSION,stage='ROLL-0',outcome='BLOCKED',
         initial_baseline='ERC100-M4375@1.2.0',audited_instruments=list(SYMBOLS),method_rows=len(methods),
         source_rows=len(source),required_field_rows=len(c),locally_detected_candidate_contract_marks=int(inst.local_dated_marks_detected.sum()),
         local_catalogue_scan_rows=len(local),local_continuous_sources=len(references),controlled_public_sample_fields=len(sample),
         sample_sha256=sha(x/'wti_20200420_public_sample.csv'),local_complete_ten_year_joint_window=False,
         historical_rule_vintage_complete=False,main_candidate=None,preferred_if_data_cleared='CL',
         provider_pricing='Databento exact bounded history quote pending authorization. CME DataMine quote/licence not obtained. FinzData CL USD49 product indication excludes unverified required fields.',
         spend_usd=0,historical_strategy_pnl=False,roll_1_started=False,production_modified=False))


def run(out):
    freeze(out)
    local,archive=catalogue(out)
    old_evidence(out)
    synthetic(out)
    assemble(out,local,archive)
    print('ROLL-0 evidence computed. Synthetic tests passed. Ten-year priced and point-in-time reproducibility gate is blocked.',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=DIR)
    args=p.parse_args()
    run(args.out)
