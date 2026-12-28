"""Read-only JLR96 identity and the three independent research entry points."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from .backtest_catalog import catalog_lock, read_json
from tools.data_center.storage import canonical
from tools.market.jm8_v11 import write_frozen

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data/local/soxs_template'
REG = DATA / 'research_champions'
R = DATA / 'research'
SOURCE = R / 'z8-jlr-net_20261228'
AUDIT = R / 'z8-jlr-audit_20261228'
REPORT = R / 'z8-jlr-report_20261228'
CAT = DATA / 'backtest_catalog' / REPORT.name
BUNDLE = REG / 'jlr96-v0.1.0'
RECORD = REG / 'JLR96-v0.1.0.json'
ACTIVE = REG / 'active_jlr96.json'
BASELINES = REG / 'active_three_sleeve_baseline.json'
KEY = 'JLR96'
ID = 'Z8.JLR96@0.1.0'
VERSION = '0.1.0'
STATUS = 'USER_DESIGNATED_OFFICIAL_READ_ONLY'
ENTRY = 'tools.soxs_template.z8_jlr96_official'
CLOCK = 'z3-after-crypto@1.0.0'
FIRST = '2026-12-28'
PARAMS = ['two','guarded','boost',True,False,12,.95,'admit',True]
SIGNALS = ['Z8.JLR-C2-two@0.1.0','Z8.JLR-V3-guarded@0.1.0','boost']
COSTS = ('main','stress')
SLEEVES = ('crypto','v7','third')
BINDING = 'b8340045f479398341628d98d230e6131970c0e403a27f8e186b928b208b0c3c'
HISTORY = {
    'main-inputs.json':'4bd1de468a05044430f259fb48d9f72b980fdb4ca83aeb101c8ec2419ffb96a4',
    'stress-inputs.json':'2e6508fdd5817ec2ab1eec74ed59e3bc11674240c9e28ab515c5772239faa553',
    'main-proof.json':'490a46a24b8ebd47f2c9ccf8e360179338e6d1745f5cdc37f2d2c4384101ed30',
    'stress-proof.json':'1512d3084dfd3f660e987f6679761629434e7dde22fce17a39c4a411f9c7e64b'
}

def check(ok, message):
    if not ok:
        raise ValueError(message)

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def match(p,h):
    check(p.is_file() and digest(p)==h, '冻结证据缺失或已变更 '+p.name)

def rows(p, **kw):
    with p.open(encoding='utf-8-sig',newline='')as f:
        return [r for r in csv.DictReader(f) if all(r[k]==v for k,v in kw.items())]
HISTORY_HASH='aaa9cd3de70d7a59969d015257612e37fe5f9b2b89700646d9f5733f7c9d41e8'
SAFETY=dict(status=STATUS,read_only=True,orders_enabled=False,auto_promote=False)
LESSONS=dict(crypto=dict(name='加密仓',module=SIGNALS[0],mode='two',
        assets=['BTC','ETH','SOL','HYPE'],execution='345',catch=False,
        rules='保留原 BTC 轮换、底部保护、314/355、原 HYPE 入篮及打分。普通弱势与放量减档，背离独立暂停。'),
    v7=dict(name='半导体仓',module=SIGNALS[1],mode='guarded',assets=['SOXS','SOXL','SPY'],
        shares=[.30,.30,.40],gauges=['SOXX','SMH','SMH'],up=1.4,gross=.95,down=.50,
        rules='保留双短与 SMH 方向、原深跌进攻、弱势等待和分步恢复。SOXS 空头保留负号。'),
    third=dict(name='第三仓',module=SIGNALS[2],mode='parkBoost',assets=['LLY','GLD','SLV','BNO'],
        instruments=['LLY','XAU','XAG','BZ'],leverage=1.5,cap=.5,steps=[.025,.05],
        rules='195 月度正分最高者，强度用双曲正切，保留被动预留。没有独立首买限价或提前回收。'))
EXTRA_CODE = (
    'z8_jlr96_official','z8_jlr96_history','z8_jlr96_review','z8_jlr96_replay',
    'z8_jyp06_replay','z8_jyp06_review','z8_j01_official','z3_decision_clock',
    'z8_jpl_layer','z8_jpl_native','z8_jyp_lock','z8_jyp_lock_extra_r1','z8_jyp_integrate',
    'z8_jy_cyclefund','z8_jy_recombine_r3','z8_jy_recombine_guard','z8_jy_proof',
    'z8_jx140_budget','z8_jx43_guard','z8_jx43_fill','z8_cw11_life','z8_cw08_stock_r2',
    'z8_durable_run','z8_j30_engine','z8_profit_engine_r1','z3_short_lots','z8_jmn_select',
)

def history():
    match(BUNDLE/'history.json',HISTORY_HASH)
    h=read_json(BUNDLE/'history.json')
    check(h['strategy']==ID and h['history_only'] is True and h['parity_periods']==2600 and
          set(h['reports'])=={c+'-'+k+'.csv'for c in COSTS for k in SLEEVES},'分仓清单异常')
    for name,sha in (HISTORY|h['reports']).items():
        match(BUNDLE/name,sha)
    return h

def configuration():
    check(__debug__,'不得关闭核验')
    match(CAT/'JLR.binding.json',BINDING)
    binding=read_json(CAT/'JLR.binding.json')
    for file,tag in ((CAT/'JLR.html','html'),(REPORT/'variants.json','config'),
                     (REPORT/'report.md','report'),(REPORT/'state.json','state')):
        match(file,binding[tag])
    for name,h in binding['seals'].items():
        check(name.startswith('z8-jlr-')and Path(name).name==name,'研究路径异常')
        folder=R/name
        match(folder/'results.json',h)
        result=read_json(folder/'results.json')
        match(folder/'protocol.json',result['protocol_sha256'])
        for file,sha in result['artifacts_sha256'].items():
            check(Path(file).name==file,'归档路径不符')
            match(folder/file,sha)
    spec=read_json(REPORT/'variants.json')['models'][ID]
    check(spec['params']==PARAMS and spec['budget']=='net' and spec['run']==SOURCE.name and
          spec['counts']['groups']==20 and spec['counts']['signals']==32,'不是原 JLR96 净义务版')
    p=read_json(SOURCE/'protocol.json')
    check(p['variants'][KEY]==ID and p['parameters']['models'][KEY]==PARAMS,'冻结版本不一致')
    match(R/'z8-wx02-cycle_20261226/clock.npz',p['data_visibility']['clock'])
    code={}
    for protocol in (p,read_json(AUDIT/'protocol.json')):
        for group in ('scripts','rebuild'):
            for file,h in protocol['data_visibility'][group].items():
                match(Path(__file__).with_name(file),h)
                code[file]=h
    for name in EXTRA_CODE:
        file=name+'.py'
        code[file]=digest(Path(__file__).with_name(file))
    h=history()
    for cost in COSTS:
        proof=read_json(BUNDLE/f'{cost}-proof.json')
        check(proof['strategy']==ID and proof['spec']==PARAMS and len(proof['paths'])==7,'缺复算路径')
        for row in proof['paths']:
            check(row['cost']==cost and row['n']==(94 if row['case']=='native'else 1300),'窗口或成本不符')
            match(R/row['archive'],row['sha256'])
    gates=rows(REPORT/'gates.csv',key=KEY)
    check({x['ref']for x in gates}=={'JYP06','JPL37'} and all(x['verdict']=='未通过' for x in gates),'缺少稳健性反证')
    return dict(id='jlr96',strategy=ID,version=VERSION,selected_on=FIRST,first_close=FIRST,clock=CLOCK,
        name='JLR96 三仓连续仓龄与净义务审批',entry_point=ENTRY,**SAFETY,
        parameters=dict(spec=PARAMS,net_obligation=True,counts=spec['counts'],sleeves=LESSONS,
            core_scale=1.075,boost_vote=351,extra_budget=.15,age_center=12,age_window=[6,18],
            age_cap=.25,age_step=.125,crypto_admission=.8,third_admission=.8,v7_limit=.95,
            allow_linked_reduction=True,recovery=[.0625,.125],historical_execution_usdt=75000),
        validation=dict(standard='z2-robustness@1.0.0',passed=False,qualified=False,forward=0,
            through='2026-12-10',gates=gates,warning='用户直接指定。等敞口、集中度、跨期与压力检验存在反证。不得代替真实账户或自动交易。'),
        evidence=dict(binding=BINDING,results=binding['seals'],history=HISTORY_HASH,inputs=HISTORY,
                      parity=h['parity_periods'],paths=14,code=code))

def pointers(record):
    pointer=dict(id='jlr96',strategy=ID,version=VERSION,record=RECORD.name,entry_point=ENTRY,
                 sha256=hashlib.sha256(canonical(record)).hexdigest(),**SAFETY)
    hist=history()
    def entry(k):
        return dict(strategy=ID,**LESSONS[k],archive={c:dict(path=BUNDLE.name+'/'+c+'-'+k+'.csv',
            sha256=hist['reports'][c+'-'+k+'.csv'])for c in COSTS})
    baseline=dict(strategy=ID,version=VERSION,registration=ACTIVE.name,**SAFETY,
        pointer_sha256=hashlib.sha256(canonical(pointer)).hexdigest(),
        shared_ledger=True,metric='min(Calmar_main,Calmar_stress)',qualified=False,
        research=dict(start='2021-10-06',split='2025-09-05',end='2026-12-10',periods=1300,
                      execution_usdt=75000,history_only=True,independent_capital=False),
        sleeves={s:entry(s)for s in SLEEVES})
    return pointer,baseline

def identity():
    record=configuration()
    pointer,baseline=pointers(record)
    for path,obj in [(RECORD,record),(ACTIVE,pointer),(BASELINES,baseline)]:
        check(path.is_file() and path.read_bytes()==canonical(obj),'正式登记未对齐 '+path.name)
    return record

def baseline(sleeve):
    check(sleeve in SLEEVES,'分仓名不符')
    identity()
    return read_json(BASELINES)['sleeves'][sleeve]

def ledger(cost,case='normal'):
    """Load copied simulation arrays only, never an operational account."""
    check(cost in COSTS,'成本类型不符')
    identity()
    from . import z8_jlr_audit as sim
    check(case in ['normal',*sim.tests,'native'],'回放场景不符')
    return sim.ledger(cost,KEY,case)

def verify():
    record=identity()
    from . import z8_jlr96_review as book
    return dict(strategy=ID,status=STATUS,read_only=True,qualified=False,sleeves=list(SLEEVES),
                history_through=record['validation']['through'],replay_paths=14,**book.status())

def designate():
    record=configuration()
    member,baseline=pointers(record)
    from . import z8_jlr96_review as book
    check(book.clock.CLOCK==CLOCK,'时钟版本不一致')
    with catalog_lock(REG):
        outputs=((RECORD,record),(ACTIVE,member),(BASELINES,baseline))
        for path,obj in outputs:
            check(not path.exists() or path.read_bytes()==canonical(obj),'保护既有登记 '+path.name)
        for path,obj in outputs:
            write_frozen(path,obj)
    return verify()

def main():
    check(__debug__,'不得关闭核验')
    parser=argparse.ArgumentParser(description='JLR96 正式只读检阅和三仓研究基准')
    parser.add_argument('action',choices=['verify','designate','baseline','replay','targets','append'])
    parser.add_argument('value',nargs='?')
    args=parser.parse_args()
    if args.action=='designate':result=designate()
    elif args.action=='verify':result=verify()
    elif args.action=='baseline':
        result=baseline(args.value) if args.value else (identity() and read_json(BASELINES))
    else:
        identity()
        if args.action=='replay':
            from . import z8_jlr96_replay as model,z8_jlr96_history as export
            for cost in COSTS:model.replay(cost)
            export.prepare()
            result=dict(strategy=ID,paths=14,verified=True,history_only=True)
        else:
            from . import z8_jlr96_review as book
            if args.action=='append':
                check(args.value,'缺少本版已核对的输入')
                book.append(Path(args.value))
            result=dict(strategy=ID,**book.status(strict=True))
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()

