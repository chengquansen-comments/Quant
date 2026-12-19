"""Freeze Z1 falsification inputs and export source observations for independent accounting."""

import shutil
import sys
from datetime import datetime
from pathlib import Path

from tools.data_center.storage import UTC
from tools.market import jm8
from . import weather_independent_v7_low_frequency as v7
from .backtest_catalog import read_json
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


ROOT = v7.ROOT
REGISTRY = ROOT / 'research_champions'
GRID = 'jm8-v7-allocation_20261129T124718_500908Z'
SEARCH_DIRS = ('jm7-rsi-v7-portfolio', 'jm7-rsi-v7-weight-band', 'jm7-rsi-v7-extended-allocation',
               'jm7-rsi-v7-aligned-2022', 'jm8-v7-allocation')
COSTS = {'main': .001, 'stress': .003}
SEED = 2026112901
END = '2026-11-18'
SCOPE = dict(primary=['2022-01-03', END], full=['2020-10-05', END], since2021=['2021-01-04', END],
             proxy=['2022-01-03', '2026-07-28'], native=['2026-07-29', END])
WALK = (('2020-10-05','2021-06-30','2021-12-31','2022-01-03','2022-12-30'),
        ('2021-01-04','2022-06-30','2022-12-30','2023-01-03','2023-12-29'),
        ('2022-01-03','2023-06-30','2023-12-29','2024-01-02','2024-12-31'),
        ('2023-01-03','2024-06-28','2024-12-31','2025-01-02','2025-12-31'),
        ('2024-01-02','2025-06-30','2025-12-31','2026-01-02',END))
ASSETS = ('BTCUSDT','ETHUSDT','SOLUSDT','SOXX','SMH','XSD','QQQ','SPY','SOXL','SOXS')


def read_sources():
    zpath = REGISTRY/'Z1.json'
    z = read_json(zpath)
    archive = Path(z['run'])
    grid = ROOT/'research'/GRID
    child, _, path = load_active(v7.ACTIVE, version=v7.VERSION)
    if z['parameters']['semiconductor']['id'] != child['id']:
        raise ValueError('active V7 version differs from Z1')
    j = read_json(jm8.REGISTRATION)
    hashes = {**z['source_sha256'], **z['evidence'], **child['inputs'], **child['evidence']}
    hashes.update({str(jm8.ROOT/n):h for n,h in {**j['source_sha256'],**j['evidence_sha256']}.items()})
    hashes.update({str(p):sha(p) for p in (zpath,jm8.REGISTRATION,path,Path(__file__))})
    hashes[z['validation']] = z['validation_sha256']
    locate = dict(z1=str(zpath),z1_run=str(archive),grid=str(grid),jm8=str(jm8.REGISTRATION),v7=str(path),
                  v7_book=child['ledger'], validation=z['validation'])
    return locate, hashes


def freeze():
    files, hashes = read_sources()
    folder = ROOT/'research'/f'z1-independent-falsification_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    folder.mkdir(parents=True,exist_ok=False)
    save(folder,'protocol.json',dict(strategy_id='z1-independent-falsification',baseline='z1_v1.0.0',
        parameters=read_json(Path(files['z1']))['parameters'],costs=COSTS,seed=SEED,windows=SCOPE,
        source_files=files,data_visibility=dict(hashes=hashes,as_of=END,contract_start='2026-07-29'),
        experimentation=dict(walk=WALK,purge_sessions=5,embargo_sessions=5,cscv_blocks=8,
           bootstrap_replications=999,bootstrap_blocks=[5,20,60],dsr_independent_trials=[10,100,2189,10000,100000],
           relative_parameter_perturb=[.05,.10,.20,.30],joint_perturbations=400,
           assets=ASSETS,liquidity_series='NFCI',
           timing_sessions=[1,2,3],cost_multipliers=[1,2,3,5],execution_fill_fraction=[.5,.8],
           portfolio_gross_diagnostics=[1.,1.5],correlation_target=.8,adverse_jump=[-.35,-.20],
           maintenance_proxy=[.03,.08,.15],late_market_limit_participation=[.005,.01,.02],
           prospective_months=[3,6,12]),
        evidence_scope='全部已观察可用区间只作历史证伪。2021纳入。代理与真实合约分开。资金复杂规则无法复现或缺数据时显式记录。'
                       '独立引擎不调用原交易、记账或收益函数。原引擎仅用于导出原始可核对中间输入，并注明条件边界。',
        scoring='固定Z1，不依据本审计调整参数。恢复外层全集，按冻结流程评价。多重检验条件于幸存记录，不代替真实历史搜索。'))
    digest = sha(folder/'protocol.json')
    print(folder,flush=True)
    try:
        verify_hashes(hashes)
        for name in ('z1','jm8','v7','validation'):
            shutil.copyfile(files[name],folder/f'frozen_{name}.json')
        for name in ('z1_run','grid'):
            shutil.copyfile(Path(files[name])/'protocol.json',folder/f'frozen_{name}_protocol.json')
        save(folder,'input_audit.json',dict(protocol_sha256=digest,verified_count=len(hashes),sources=files))
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    return folder


def export(folder):
    protocol=read_json(folder/'protocol.json')
    files=protocol['source_files']
    record=read_json(Path(files['v7']))
    book_path=Path(files['v7_book'])
    original=read_json(book_path)
    expected=read_json(book_path.with_name('results.json'))
    bundle=v7.load_bundle()
    if bundle['end']!=record['through_date']:
        raise ValueError('V7 源资料截止日期变化')
    out={}
    for c in COSTS:
        replay,_,_=v7.replay(bundle,v7.scenario_inputs(bundle,c))
        book,_,market,orders,targets,*_=replay
        if c=='main' and book!=original:
            raise ValueError('原 V7 主账本不一致')
        if v7.original.study.selected.metrics(book['ledger'],read_json(book_path.with_name('protocol.json'))['windows'])!=expected['scenarios'][c]['metrics']:
            raise ValueError('原 V7 费用场景未逐窗复现')
        out[c]=dict(book=book,market=market,targets=targets,orders=orders)
        print('V7 SOURCE EXPORTED',c,flush=True)
    save(folder,'v7_input_export.json',out)


if __name__=='__main__':
    if len(sys.argv)==1:
        freeze()
    else:
        export(Path(sys.argv[1]).resolve())
