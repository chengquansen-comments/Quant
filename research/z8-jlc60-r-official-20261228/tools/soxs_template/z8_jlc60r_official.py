"""User-designated JLC60-R. No alias to live trading or to another strategy's ledger."""
import argparse
import hashlib
import json
from pathlib import Path

from .z8_jlr96_official import (DATA, REG, R, COSTS, SLEEVES, check, digest, match,
                               rows, read_json, write_frozen, canonical, catalog_lock,
                               EXTRA_CODE, STATUS, SAFETY)

KEY = 'JLC60-R'
ID = 'Z8.JLC60-R@0.1.0'
VERSION = '0.1.0'
CLOCK = 'z3-after-crypto@1.0.0'
FIRST = '2026-12-28'
ENTRY = 'tools.soxs_template.z8_jlc60r_official'
PARAMS = ['same','cool','ends','face']
SIGNALS = ['Z8.JLC57-same@0.1.0','Z8.JLC56-cool@0.1.0','ends','face']
SOURCE = R/'z8-jlv-follow_20261228'
REPORT = R/'z8-jlv-report_20261228'
CAT = DATA/'backtest_catalog'/REPORT.name
RECORD = REG/'JLC60-R-v0.1.0.json'
ACTIVE = REG/'active_jlc60_r.json'
BUNDLE = REG/'jlc60-r-v0.1.0'
BINDING = '3a6deb4eff7ecb78141de0f76bfdd2d3724caa5de5f49a6b3fda8181cf0387f3'
BINDINGS = {'JLV':BINDING, 'JLA':'f88c65412c58a483d3905cab5f255b0239ea407006fdc57404eadbe235df3a51'}
HISTORY = {
    'main-inputs.json':'dc53e6b50e1c9c79587e462aced4a46f99fc6f8248381cd42fcc94a6bdf6d9d1',
    'main-proof.json':'bb6f935f3f79ad8cc148ff8d9b5e503019686061011b8c6ebecae1d1826c6263',
    'stress-inputs.json':'b089c314d02f27cccde35c526a0300914e7e9f5f1b114c6b5c4c29e6af7620ea',
    'stress-proof.json':'28e24b1c6740095a790354f5cb3ad4c59b0a8181f6c4910490ec08377473fb67'
}
HISTORY_HASH = '1237f45b1db02f6d53d0c4d631a78c6a4dcc938ae2cfd803ba4f26d099415c4e'
CASES = {'normal','single','stuck','half','half3','exOil','native'}
MODULES = dict(
    crypto=dict(name='加密仓',module=SIGNALS[0],mode='same',execution='345',
                assets=['BTC','ETH','SOL','HYPE'],catch=False),
    v7=dict(name='半导体仓',module=SIGNALS[1],mode='cool',assets=['SOXS','SOXL','SPY'],
            shares=[.30,.30,.40],gauges=['SOXX','SMH','SMH'],retain_top_lock=True,
            rules='保留深跌进攻和等待恢复。顶部、弱势及过热防守统一采用半仓或现金。'),
    third=dict(name='第三仓',module='face',assets=['LLY','GLD','SLV','BNO'],
               instruments=['LLY','XAU','XAG','BZ'],leverage=1.,cap=.5,
               rules='沿用195月选。以已批本金为上限，未退本金继续占用。'))

def history():
    match(BUNDLE/'history.json',HISTORY_HASH)
    h=read_json(BUNDLE/'history.json')
    check(h['strategy']==ID and h['history_only'] is True and h['parity_periods']==2600 and
          set(h['reports'])=={c+'-'+k+'.csv'for c in COSTS for k in SLEEVES},'分仓清单异常')
    for name,sha in (HISTORY|h['reports']).items():
        match(BUNDLE/name,sha)
    return h


def sealed(tag,code):
    stem='z8-'+tag.lower()+'-'
    report=R/(stem+'report_20261228')
    catalog=DATA/'backtest_catalog'/report.name
    path=catalog/(tag+'.binding.json')
    match(path,BINDINGS[tag])
    b=read_json(path)
    for file,key in ((catalog/(tag+'.html'),'html'),(report/'variants.json','config'),
                     (report/'report.md','report'),(report/'state.json','state')):
        match(file,b[key])
    for name,h in b['seals'].items():
        check(name.startswith(stem) and Path(name).name==name,'研究路径异常')
        folder=R/name
        match(folder/'results.json',h)
        result=read_json(folder/'results.json')
        match(folder/'protocol.json',result['protocol_sha256'])
        for file,sha in result['artifacts_sha256'].items():
            check(Path(file).name==file,'归档路径不符')
            match(folder/file,sha)
    spec=read_json(report/'variants.json')['models'][ID]
    check(spec['params']==(PARAMS if tag=='JLA' else PARAMS[:3]) and
          spec['count']['groups']==19 and spec['count']['signals']==29,'R 版规则不符')
    protocol=read_json(report/'protocol.json')['data_visibility']
    match(R/'z8-wx02-cycle_20261226/clock.npz',protocol['clock'])
    for group,files in protocol.items():
        if group.startswith('scripts') or group=='rebuild':
            for file,h in files.items():
                match(Path(__file__).with_name(file),h)
                code[file]=h
    gates=rows(report/'gates.csv',key=KEY,ref='JLR96')
    check(len(gates)==1 and gates[0]['qualified']=='False' and gates[0]['verdict']=='未通过',
          '缺少相对 JLR96 的稳健性反证')
    return dict(seals=b['seals'],counts=spec['count'],gates=gates[0])


def configuration():
    check(__debug__ and STATUS=='USER_DESIGNATED_OFFICIAL_READ_ONLY' and
          SAFETY['orders_enabled'] is False and SAFETY['read_only'] is True,'登记权限异常')
    code={}
    audit={k:sealed(k,code) for k in BINDINGS}
    for name in (*EXTRA_CODE,'z8_jlc60r_official','z8_jlc60r_replay','z8_jlc60r_history','z8_jlc60r_review'):
        file=name+'.py'
        code[file]=digest(Path(__file__).with_name(file))
    for folder,params in ((SOURCE,PARAMS[:3]),(R/'z8-jla-panel0_20261228',PARAMS)):
        p=read_json(folder/'protocol.json')
        check(p['variants'][KEY]==ID and p['parameters']['models'][KEY]==params,'冻结版本不一致')
    for k,mod in zip(('coin','semi'),SIGNALS):
        variants=read_json(R/f'z8-jlv-{k}_20261228/protocol.json')['variants']
        check(mod in variants.values(),'缺少对应子模块')
    h=history()
    for cost in COSTS:
        proof=read_json(BUNDLE/f'{cost}-proof.json')
        check(proof['strategy']==ID and proof['spec']==PARAMS and len(proof['paths'])==7 and
              {x['case']for x in proof['paths']}==CASES,'缺复算路径')
        for row in proof['paths']:
            check(row['cost']==cost and row['n']==(94 if row['case']=='native'else 1300),'窗口或成本不符')
            match(R/row['archive'],row['sha256'])
        normal=SOURCE/f'normal-{cost}-{KEY}.npz'
        match(R/'z8-jla-panel0_20261228'/normal.name,digest(normal))
    pbo=rows(R/'z8-jla-audit_20261228/pbo.csv',scope='unique',blocks='8')
    check(len(pbo)==1 and pbo[0]['versions']=='638','试验族不符')
    return dict(id='jlc60-r',strategy=ID,version=VERSION,selected_on=FIRST,first_close=FIRST,clock=CLOCK,
        name='JLC60-R 三仓精简双周期版',entry_point=ENTRY,**SAFETY,
        scope=dict(default_review=False,replaces_research_baseline=False,independent_journal=True),
        parameters=dict(spec=PARAMS,net_obligation=True,counts=audit['JLV']['counts'],sleeves=MODULES,
            core_scale=1.075,allocation_windows=[63,252],extra_budget=.15,age_center=12,age_window=[6,18],
            age_cap=.25,age_step=.125,crypto_admission=.8,third_admission=.8,v7_limit=.95,
            recovery=[.0625,.125],historical_execution_usdt=75000),
        validation=dict(standard='z2-robustness@1.0.0',passed=False,qualified=False,forward=0,
            through='2026-12-10',reference='Z8.JLR96@0.1.0',gates={k:v['gates'] for k,v in audit.items()},
            family_pbo8=float(pbo[0]['pbo']),unique_paths=638,
            warning='用户直接指定。执行延迟、跨期、集中度和压力检验有反证。缺独立前瞻，禁止自动委托。'),
        evidence=dict(bindings=BINDINGS,results={k:v['seals'] for k,v in audit.items()},
                      history=HISTORY_HASH,inputs=HISTORY,parity=h['parity_periods'],paths=14,code=code))


def pointer(record):
    return dict(id='jlc60-r',strategy=ID,version=VERSION,record=RECORD.name,entry_point=ENTRY,
                qualified=False,sha256=hashlib.sha256(canonical(record)).hexdigest(),**SAFETY)


def identity():
    record=configuration()
    for path,obj in ((RECORD,record),(ACTIVE,pointer(record))):
        check(path.is_file() and path.read_bytes()==canonical(obj),'正式登记未对齐 '+path.name)
    return record


def verify():
    record=identity()
    from . import z8_jlc60r_review as book
    return dict(strategy=ID,status=STATUS,read_only=True,qualified=False,sleeves=list(SLEEVES),
                history_through=record['validation']['through'],replay_paths=14,**book.status())

def designate():
    record=configuration()
    member=pointer(record)
    from . import z8_jlc60r_review as book
    check(book.clock.CLOCK==CLOCK,'时钟版本不一致')
    with catalog_lock(REG):
        outputs=((RECORD,record),(ACTIVE,member))
        for path,obj in outputs:
            check(not path.exists() or path.read_bytes()==canonical(obj),'保护既有登记 '+path.name)
        for path,obj in outputs:
            write_frozen(path,obj)
    return verify()

def main():
    check(__debug__,'不得关闭核验')
    parser=argparse.ArgumentParser(description='JLC60-R 正式只读检阅')
    parser.add_argument('action',choices=['verify','designate','replay','targets','append'])
    parser.add_argument('value',nargs='?')
    args=parser.parse_args()
    if args.action=='designate':result=designate()
    elif args.action=='verify':result=verify()
    else:
        identity()
        if args.action=='replay':
            from . import z8_jlc60r_replay as model,z8_jlc60r_history as export
            for cost in COSTS:model.replay(cost)
            export.prepare()
            result=dict(strategy=ID,paths=14,verified=True,history_only=True)
        else:
            from . import z8_jlc60r_review as book
            if args.action=='append':
                check(args.value,'缺少本版已核对的输入')
                book.append(Path(args.value))
            result=dict(strategy=ID,**book.status(strict=True))
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()


