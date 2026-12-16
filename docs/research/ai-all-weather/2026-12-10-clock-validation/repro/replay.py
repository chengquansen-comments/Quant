"""Replay the fixed research from the published normalized inputs."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd
import scipy

from . import diagnostics as dg, lead, spec as s, states

INPUTS=('assets/universe.csv','assets/holdings-overlap.csv','assets/price-lineage.json',
        'evidence/etf-prices.csv.gz','evidence/industry-observations.csv','evidence/macro-first-release.csv','evidence/events.json')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save_json(path,content):
    path.write_text(json.dumps(content,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8',newline='\n')


def register(root):
    path=root/'protocol.json'
    if path.is_file():
        raise ValueError('Frozen protocol already exists')
    body=dict(version=s.REV,registered_at_utc=datetime.now(timezone.utc).isoformat(),cutoff=s.END,
              prior_commit=s.PRIOR,prior_study='docs/research/ai-all-weather/2026-12-10',
              thresholds=s.THRESHOLDS,groups=s.GROUPS,sleeves=s.SLEEVES,theory=s.THEORY,hypothesis_pairs=s.PAIR_GROUPS,
              defence=s.DEFENCE,ai_equity=s.AI_EQUITY,price_pairs=s.PRICE_PAIRS,industrial_pairs=s.FUNDAMENTALS,horizons=s.HORIZONS,
              primary_horizon=s.PRIMARY_HORIZON,beta_lookback=s.BETA_LOOKBACK,macro_states=s.MACRO,
              min_beta=s.MIN_BETA,min_downside=s.MIN_DOWNSIDE,min_oos=s.MIN_OOS,min_train=s.MIN_TRAIN,alpha=s.ALPHA,
              hypotheses_freeze_sha256=digest(Path(s.__file__)),input_hashes={k:digest(root/k) for k in INPUTS},
              levels='L1 = ETF only; L2/L3 = archived methodological scope, no new proxy admissions; L4 = C historical tech analogy with available ETF coverage only.',
              identification={
                  'D':'AWS and Azure YoY quarter change in percentage points. Require agreement and absolute 1 pp in two same-basis first reports. Individual cloud sales measure mixed business.',
                  'S':'CBRE half-year vacancy decline means more physical scarcity. Require absolute 0.25 pp and a repeat like-for-like GPU price/inventory series with coherent sign (10% price threshold). One publisher listed-price event is diagnostics only.',
                  'R':'Issuer cash capex intensity and FCF margin as explanatory proxies, not marginal AI ROIC or a third axis.',
                  'A':'Actual industry states need same-period D and coherent independent measurable scarcity markets. At least 3 non-overlapping independently supported episodes per state for portfolio inference.',
                  'B':'Fixed local event scope, at least two contemporaneously available industrial facts where used. Conflicting domains retain mixed label. Does not count toward A or expansion/retreat cycle certification.',
                  'C':'Non-AI technology analogy based on independently dated economic context. Post-study stress diagnostic excludes from B and A counts.',
                  'missing':'Unknown, mixed, unavailable, immature or incomparable kept as such. No filling early ETF price history.'},
              returns={
                  'sample':'From the first post-publication eligible NY regular close. P3 horizons 21/63/126 sessions from the marked close; 63 primary. C and policy stress use frozen calendar events.',
                  'factors':'Prior completed 252-session OLS (min 126) with SPY log return and QQQ minus SPY log return. Realized outcome removes slopes but retains residual including intercept.',
                  'vol':'Trading year 252 sessions, CAGR by observed calendar duration. Downside beta ≥12 SPY down days, ES95 ≥40 total. Capture uses daily conditional mean. Peer wins exclude unavailable assets and split ties.',
                  'risk_match':'Both candidate and SPY mix with BIL to the minimum previous-window volatility of the two using weights in [0,1]. Historical BIL missing yields a blank. Fees are separate single-position buy/sell 10/30 bp sensitivity using positive endpoint volume.',
                  'new_candidates':'P7/P8 only after qualified causal and asset mapping evidence; no new portfolio if gate fails.'},
              validation={
                  'lead':'Only the declared pairs. At completed month ends predict beta-adjusted target future returns with lags known then; price controls include source and target trailing 126d momentum and 63d market/style. Industry release controls include target, market and style momentum.',
                  'out_of_sample':'Expanding OLS. Fit prior rows with matured target before current observation date. Need ≥24 train and ≥12 validation; signed predictor support ≥5 on each side and minimum original observations in thresholds. Assess both OOS halves separately.',
                  'error_control':'Two-sided HAC inference with lag max(3, ceil(h/21)) for ETF monthly rows and ≥2 subject to release spacing for industry. Holm controls the complete predeclared family including unavailable rows. Require positive out-of-sample MSE edge on both halves.',
                  'macro':'First usable GDP annualized QoQ initial growth acceleration, CPI unadjusted YoY acceleration over 3 months. For combined environments require A evidence. Calendar day publication from original vintage, earliest following NY day.',
                  'historical_only':True},
              environment=dict(numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__))
    save_json(path,body)


def analyze(root,output):
    protocol=json.loads((root/'protocol.json').read_bytes())
    for k,expected in protocol['input_hashes'].items():
        if digest(root/k)!=expected:
            raise ValueError(f'Frozen normalized input changed: {k}')
    if protocol['thresholds']!=s.THRESHOLDS or protocol['hypotheses_freeze_sha256']!=digest(Path(s.__file__)):
        raise ValueError('Specification differs from preregistration')
    output.mkdir(parents=True,exist_ok=True)
    events_catalog=json.loads((root/'evidence/events.json').read_bytes())
    tape=pd.read_csv(root/'evidence/etf-prices.csv.gz',low_memory=False)
    rows=pd.read_csv(root/'evidence/industry-observations.csv',low_memory=False)
    first_releases=pd.read_csv(root/'evidence/macro-first-release.csv',low_memory=False)
    if not (set(tape.symbol)==set(s.ETFS) and tape.date.max()==s.END and
            not tape.duplicated(['date','symbol']).any() and tape.close.gt(0).all()):
        raise ValueError('ETF tape is incomplete or asymmetric')
    prices=tape.pivot(index='date',columns='symbol',values='close').sort_index()
    prices=prices.loc[prices.SPY.notna()]
    vol=tape.pivot(index='date',columns='symbol',values='volume').reindex(prices.index)
    quarterly=states.quarterly_labels(rows)
    event_calendar=states.event_ledger(events_catalog,prices.index)
    rule=event_calendar.tier.isin(['B','事件']) & event_calendar.first_eligible.ne('')
    if not event_calendar.loc[rule,'first_eligible'].gt(event_calendar.loc[rule,'publication']).all():
        raise ValueError('Event enters before publication')
    macro=states.macro_states(first_releases,prices.index)
    cells,scope=states.joint(event_calendar,macro)
    metrics=dg.event_metrics(prices,vol,event_calendar)
    counterparts=dg.paired(prices,event_calendar)
    mapping=dg.mapping_assessment(metrics)
    tests,predictions=lead.tests(prices,rows)
    economics=[dict(tier='A',state=env,qualified_episodes=0,verdict='未验证') for env in s.CHECK_NAME]
    primary=metrics[metrics.horizon.eq(s.PRIMARY_HORIZON)|metrics.tier.isin(['C','宏观压力'])]
    keys=['event','tier','state','symbol','start','end','status']
    matrices={
        'matrix-raw.csv':['total','cagr','ann_vol','mdd','sharpe','peer_win_rate'],
        'matrix-spy.csv':['excess_spy','beta_spy','up_capture','down_capture'],
        'matrix-qqq.csv':['excess_qqq','beta_qqq'],
        'matrix-beta-adjusted.csv':['beta_adjusted_return','prior_market_beta','prior_tech_spread_beta','observation_beta_n'],
        'matrix-equal-vol.csv':['equal_vol_status','prior_common_vol','equal_vol_asset_return','equal_vol_spy_return','equal_vol_excess_spy','realized_equal_asset_vol','realized_equal_spy_vol'],
        'matrix-tail.csv':['es95','worst_day','mdd','conditional_down_beta','downside_n'],
    }
    tables={'economic-labelling-ledger.csv':quarterly,'event-ledger.csv':event_calendar,
            'macro-event-observations.csv':scope,'joint-4x4.csv':cells,
            'macro-month-end.csv':macro.reset_index().groupby(macro.index.str[:7],as_index=False).tail(1),
            'event-metrics.csv':metrics,'paired-tests.csv':counterparts,'mapping-difference.csv':mapping,
            'counterexamples.csv':mapping[mapping.observed_counterexample],
            'lead-lag.csv':tests,'lead-forecasts.csv':predictions,'accepted-economy.csv':pd.DataFrame(economics),
            **{name:primary[keys+selected] for name,selected in matrices.items()}}
    for name,matrix in tables.items():
        matrix.to_csv(output/name,index=False,encoding='utf-8',lineterminator='\n')
    result=dict(version=s.REV,analysis_end=s.END,etf_count=len(s.ETFS),a_episodes=0,
        local_b_slots={q:int(scope.state.eq(q).sum()) for q in (*s.CHECK_NAME,'混合')},
        joint_a_cells=int(cells.admitted.sum()),counterexamples=int(mapping.observed_counterexample.sum()),
        price_lead_passes=int(tests[tests.family.eq('价格诊断')].passes.sum()),
        industry_lead_passes=int(tests[tests.family.eq('产业观察')].passes.sum()),
        portfolio_gate='closed: A cycle identification and repeated asset mapping unavailable',
        result_hashes={name:digest(output/name) for name in sorted(tables)})
    save_json(output/'verification-result.json',result)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--delivery',type=Path,default=Path('.'))
    parser.add_argument('--output',type=Path)
    parser.add_argument('--register',action='store_true')
    args=parser.parse_args()
    if args.register:
        register(args.delivery)
    else:
        score=analyze(args.delivery,args.output or args.delivery/'recomputed')
        print(json.dumps({k:v for k,v in score.items() if k!='result_hashes'},ensure_ascii=False,indent=2))
