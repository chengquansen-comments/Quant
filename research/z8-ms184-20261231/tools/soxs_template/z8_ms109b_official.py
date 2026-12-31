"""Independent, user-designated read-only registration for MS109b."""
import argparse,hashlib,json
from pathlib import Path
from .z8_jlr96_official import (DATA,REG,R,check,match,digest,read_json,rows,write_frozen,canonical,catalog_lock,SAFETY)
ID='Z8.MS109b@0.1.0'
VERSION='0.1.0'
KEY='109b'
ENTRY='tools.soxs_template.z8_ms109b_official'
FIRST='2026-12-29'
CLOCK='z3-after-crypto@1.0.0'
BASE=R/'z8-ms103-114_20261230'
FOLLOW=R/'z8-ms115-118_20261230'
PROOF=REG/'ms109b-v0.1.0'/'parity.json'
RECORD=REG/'MS109b-v0.1.0.json'
ACTIVE=REG/'active_ms109b.json'
PARAMS=dict(crypto='no03B',brake='plainStep',buffer=True,ceiling=.975,compact=False,cushion=.05,cycle='vote',days=3,drift=.1,joint=True,long_only=False,policy='one',release=True,retire=False,tier='both')
MODULES=['no03B','SV44-live/plainStep','105/face','63/252','age12','both/.975']
BIND='d6a011e06fcdca23a393e0060525afe6f5359603d975420c1838d457efe75596'
CHECK='2fdac12e845319fb34e2c66eb1ccd39a8b500e2577ed567b87681427fe9c4f1b'
def sealed(root,file,tag):
    p=DATA/'backtest_catalog'/root.name/file
    match(p,tag);b=read_json(p)
    for d,sha in b['seals'].items():
        check(Path(d).name==d,'归档路径异常')
        f=root/d;match(f/'results.json',sha)
        res=read_json(f/'results.json')
        match(f/'protocol.json',res['protocol_sha256'])
        for n,v in res['artifacts_sha256'].items():
            check(Path(n).name==n,'归档文件名异常')
            match(f/n,v)
    return b['seals']
def configuration():
    check(__debug__ and SAFETY['read_only'] and not SAFETY['orders_enabled'],'只读身份异常')
    refs=sealed(BASE,'MTA.review.binding.json',BIND)
    follow=sealed(FOLLOW,'MTB.binding.json',CHECK)
    match(PROOF,'8ace07e6f706f3553c644323b27616b16799eae58fded74a96a3835f891d8ab6')
    replay=read_json(PROOF)
    check(replay['id']==ID and replay['history_only'] and len(replay['parity'])==2,'缺双成本复核')
    t=BASE/'13-tests';s=BASE/'20-neighbor';a=BASE/'15-comparison'
    q=read_json(t/'protocol.json');src=read_json(s/'protocol.json')
    check(q['variants'][KEY]==src['parameters']['version']==ID and q['parameters']['config'][KEY]==PARAMS,'候选与登记版本不同')
    check({v['cost']for v in replay['parity']}=={'main','stress'},'复核成本不符')
    for c in replay['parity']:
        cost=c['cost']
        match(t/f'{cost}-109b.npz',c['full'])
        check(c['n']==1409 and len(c['paths'])==7 and {v['case']for v in c['paths']}=={'normal','single','stuck','half','half3','exOil','native'},'情景或窗口不符')
        for v in c['paths']:
            check(v['n']==(94 if v['case']=='native'else 1300) and v['cost']==cost,'场景长度不符')
            match(s/(v['case']+'-'+cost+'.npz'),v['sha'])
    code=src['data_visibility']['code'].copy()
    for name,sha in code.items():match(Path(__file__).with_name(name),sha)
    for name in ('z8_ms109b_official','z8_ms109b_proof','z8_ms109b_review','z8_ms109b_snapshot','z8_ms109b_signals',
                  'z8_jlr96_official','z8_jlr96_review','z8_j01_snapshot','z8_j01_official','z3_decision_clock',
                  'z8_cw11_life','z8_jlr_net','z8_jf_data','z8_jmt_targets','z8_msupr_intraday'):
        module=Path(__file__).with_name(name+'.py')
        code[module.name]=digest(module)
    met=rows(a/'metrics.csv',key=KEY,phase='full')
    check(len(met)==2 and all(v['id']==ID and v['start']=='2021-05-03'and v['end']=='2026-12-10'for v in met),'历史区间漂移')
    audit=rows(FOLLOW/'07-comparison'/'pbo.csv',scope='all',phase='full',blocks='8')
    check(len(audit)==1 and float(audit[0]['pbo'])>.2,'缺过拟合记录')
    concentration=rows(a/'concentration.csv',key=KEY,ref='102',group='original')
    peaks={c:[v for v in rows(s/f'risk-{c}.csv',case='normal',stage='equity')][0]for c in ('main','stress')}
    check(len(concentration)==2 and all(float(v['peak'])>1 for v in peaks.values()),'风险反证缺失')
    return dict(id='ms109b',strategy=ID,version=VERSION,name='MS109b 三仓同向基础仓优先版',
      entry_point=ENTRY,selected_on='2026-12-30',first_close=FIRST,clock=CLOCK,cost='main',**SAFETY,
      scope=dict(independent_journal=True,default_review=False,replaces_research_baseline=False,production_instance=False),
      parameters=dict(spec=PARAMS,modules=MODULES,crypto_execution='345',scale=1.075,enhancement=.15,allocation_windows=[63,252],
       age=[6,18],age_step=.125,age_cap=.25,v7_line=.95,v7_recovery=[.0625,.125],new_crypto=.80,third_gate=.80,history_execution_usdt=75000,
       assets=['BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY','LLY','XAU','XAG','BZ'],third=['LLY','GLD','SLV','BNO'],month_lookback=105),
      validation=dict(standard='z2-robustness@1.0.0',qualified=False,passed=False,forward=0,through=replay['through'],paths=14,
       results=met,top3={v['cost']:float(v['top3']) for v in concentration},normal_stress={c:float(r['peak']) for c,r in peaks.items()},
       family_pbo8=float(audit[0]['pbo']),paths_unique=int(audit[0]['unique']),warning='用户直接指定。常规分钟压力超限，贡献集中，未通过量化验收。不得自动委托。'),
      evidence=dict(proof=digest(PROOF),binding=BIND,follow=CHECK,results=refs,additional=follow,code=code))
def pointer(record):
    return dict(id='ms109b',strategy=ID,version=VERSION,entry_point=ENTRY,record=RECORD.name,sha256=hashlib.sha256(canonical(record)).hexdigest(),qualified=False,**SAFETY)
def identity():
    record=configuration()
    for f,v in ((RECORD,record),(ACTIVE,pointer(record))):
        check(f.is_file() and f.read_bytes()==canonical(v),'独立正式登记不符 '+f.name)
    return record
def designate():
    record=configuration()
    with catalog_lock(REG):
        files=[(RECORD,record),(ACTIVE,pointer(record))]
        for f,v in files:check(not f.exists() or f.read_bytes()==canonical(v),'保护既有登记')
        for f,v in files:write_frozen(f,v)
    return identity()
def verify():
    from . import z8_ms109b_review as review
    r=identity()
    return dict(strategy=ID,**SAFETY,qualified=False,paths=14,through=r['validation']['through'])|review.status()
def main():
    parser=argparse.ArgumentParser(description='MS109b 独立正式只读检阅')
    parser.add_argument('action',choices=['verify','designate','replay','targets','append','capture','signals'])
    parser.add_argument('value',nargs='?');args=parser.parse_args()
    if args.action=='designate':designate()
    if args.action=='replay':
        from .z8_ms109b_proof import replay
        replay()
    if args.action in ['verify','designate','replay']:v=verify()
    else:
        identity()
        from . import z8_ms109b_review as review
        if args.action=='signals':
            from .z8_ms109b_signals import collect
            v=collect()
        elif args.action=='capture':
            from .z8_ms109b_snapshot import capture
            capture();return
        else:
            if args.action=='append':
                check(args.value,'缺少独立衔接包')
                review.append(Path(args.value))
            v=review.status(strict=True)
    print(json.dumps(v,allow_nan=False,ensure_ascii=False))
if __name__=='__main__':main()
