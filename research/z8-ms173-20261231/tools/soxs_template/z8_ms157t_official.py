"""Independent user designation of the original, unscaled MS157T."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from .z8_jlr96_official import (ROOT, REG, R, DATA, SAFETY, check, digest, match, rows,
                                canonical, read_json, write_frozen, catalog_lock)
from .z8_ms157t_proof import ID, PROOF
from .z8_mtk_rule import Rule, boost
KEY='157T'
VERSION='0.1.0'
CLOCK='z3-after-crypto@1.0.0'
ENTRY='tools.soxs_template.z8_ms157t_official'
FIRST='2026-12-30'  # earliest completed NY close at designation, never backfill
REC=REG/'MS157T-v0.1.0.json'
ACTIVE=REG/'active_ms157t.json'
MODEL=Rule(attack='two',compact=True)
MODULES=['no03B/345','SV44-live/plainStep/157T','BZW39S/124E','MS129E/clean']
BASE=R/'z8-ms126-130_20261231'
SOURCE=R/'z8-ms154-157_20261231'
AUDIT=R/'z8-ms158-162_20261231'
STAGED=SOURCE/'04c-gear-only'
SPEC=dict(ceiling=.75,credit=1.,cycle='both',dynamic=False,enhancement='demand',floor=.025,
          lean=True,max_hold=.025,overlap=False,queue='clean',reduced=True,safety='amount',sweep=1.)
BINDINGS=[
    (BASE,'MS130','27595e28860b3943444a68444acafae98caf8413d01ac5bb7dbbfa99c2bab372'),
    (SOURCE,'MS157','28149fc4511334cd8959cf38a35d25a8fe116e88673bff5ceea3c6d48c7a9197'),
    (AUDIT,'MS162','9c688c9a0ec3e4f259cb9b01f09f9ce4bfc7504e14037f0a8b2170fc96de3ed2')]
PROOF_SHA='8d357fb29a5fc5d9ba5414127151fda4c16d084c0a07c674d8c1a9708c205609'

def gear(base,prior):
    check(type(base) in (float,int) and type(prior) in (float,int)
          and base in (.5,1.,1.4) and prior in (.5,1.,1.4),'缺本版原始增强档或档位无效')
    return boost(MODEL,base,prior,{})

def configuration():
    from .z8_ms109b_official import sealed
    check(__debug__ and SAFETY['read_only'] and not SAFETY['orders_enabled'],'禁止关闭核对')
    for root,tag,sha in BINDINGS:
        sealed(root,tag+'.binding.json',sha)
        binding=read_json(DATA/'backtest_catalog'/root.name/(tag+'.binding.json'))
        if root in (SOURCE,AUDIT):
            match(root/'report.md',binding['report'])
            match(root/'state.json',binding['state'])
    src=read_json(STAGED/'protocol.json')
    cfg=src['parameters']['detail']
    check(src['strategy_id']=='Z8.MS157T' and src['strategy_version']==VERSION and
          cfg['versions']==[ID,'Z8.MS157T-risk@0.1.0'] and cfg['model']==vars(MODEL),'源版本不符')
    check(read_json(BASE/'04-lean/protocol.json')['parameters']['models']['129E']==SPEC,'MS129E 规则改变')
    match(PROOF,PROOF_SHA)
    proof=read_json(PROOF)
    check(proof['strategy']==ID and proof['history_only'] and
          [t['cost'] for t in proof['parity']]==['main','stress'],'缺双成本路径')
    metrics={};stress={}
    for test in proof['parity']:
        c=test['cost']
        check(test['scale']==1.075 and test['n']==1409 and test['decisions']==1300,'原倍率证据不符')
        match(STAGED/f'{c}-157T-raw.npz',test['full'])
        match(STAGED/f'{c}-157T-raw-minutes.npz',test['minute'])
        path=rows(STAGED/f'{c}-157T-boost.csv')
        check(len(path)==1301 and sum(int(r['changed'])for r in path[:-1])==42,'半导体首档覆盖不符')
        prior=1.
        for r in path:
            base=float(r['base'])
            check(float(r['prior'])==prior and gear(base,prior)==float(r['used']),'增强许可不符')
            prior=base
        one,=rows(AUDIT/f'01-may/results-{c}.csv',key=KEY,ref='E',phase='full',series='raw',case='normal')
        metrics[c]={k:float(one[k]) for k in ('cagr','dd','calmar','n20','d20','sortino')}
        hit,=rows(AUDIT/'06-audit/pressure_union.csv',key=KEY,scope='standard',cost=c,series='raw')
        stress[c]=dict(peak=float(hit['peak']),extreme_days=int(hit['heavy']))
    verdict=read_json(AUDIT/'06-audit/results.json')['results']
    gates=rows(AUDIT/'06-audit/gates.csv')
    counts=dict(Counter(t['status']for t in gates))
    check(verdict['selected']==KEY and not verdict['qualified'] and not verdict['promoted']
          and counts=={'通过':34,'未通过':6,'证据不足':4},'稳健性证据异常')
    code=read_json(AUDIT/'07-bridge/protocol.json')['data_visibility']['code']
    for name,h in code.items():match(Path(__file__).with_name(name),h)
    for n in ('z8_ms157t_official','z8_ms157t_proof','z8_ms157t_review','z8_core_order_review',
              'z8_core_order_guard','z8_jlr96_review','z8_ms109b_review','z8_ms109b_official',
              'z8_jlr96_official','z8_j01_official','z8_core_rights','z3_decision_clock'):
        f=Path(__file__).with_name(n+'.py')
        code[f.name]=digest(f)
    for f,h in src['data_visibility']['semi'].items():match(ROOT/'research'/f,h)
    return dict(id='ms157t',strategy=ID,version=VERSION,name='MS157T 三仓半导体分步增强版',
        entry_point=ENTRY,selected_on='2026-12-31',earliest_close=FIRST,clock=CLOCK,cost='main',**SAFETY,
        scope=dict(independent_journal=True,default_review=False,replaces_research_baseline=False,production_instance=False),
        parameters=dict(series='raw',scale=1.075,modules=MODULES,parent='Z8.MS129E@0.1.0',budget=SPEC,
            windows=[63,252],semi_split=[.3,.3,.4],semi_rule=vars(MODEL),first=1.2,continuous=1.4,
            third_windows=[84,105,126],sweep_step=.05,age=[6,18],age_cap=.25,age_step=.125,
            semi_line=.95,joint_ceiling=.975,crypto_gate=.8,third_gate=.8,history_execution_usdt=75000),
        validation=dict(standard='z8-risk-review@1.1.0',qualified=False,passed=False,forward=0,
            through=proof['through'],counts=counts,open_gates=[t['item']for t in gates if t['status']!='通过'],
            metrics=metrics,pressure=stress,warning='用户直接指定。历史验收未通过。关键调整集中、后段过拟合风险高，极端压力仍有资金缺口。'),
        evidence=dict(bindings={tag:h for _,tag,h in BINDINGS},parity=PROOF_SHA,code=code))

def pointer(r):
    return dict(id='ms157t',strategy=ID,version=VERSION,entry_point=ENTRY,record=REC.name,
                sha256=sha256(canonical(r)).hexdigest(),qualified=False,**SAFETY)

def identity(designate=False):
    check(__debug__,'禁止关闭断言')
    r=configuration()
    files=[(REC,r),(ACTIVE,pointer(r))]
    if designate:
        with catalog_lock(REG):
            for p,v in files:check(not p.exists() or p.read_bytes()==canonical(v),'拒绝覆盖现有登记')
            for p,v in files:write_frozen(p,v)
    for p,v in files:check(p.is_file() and p.read_bytes()==canonical(v),'独立登记不符 '+p.name)
    return r

def main():
    parser=argparse.ArgumentParser(description='MS157T 正式只读登记与仓位检阅')
    parser.add_argument('action',choices=['verify','designate','targets','capture','check','append','replay'])
    parser.add_argument('path',nargs='?')
    args=parser.parse_args()
    check(__debug__,'须启用断言')
    if args.action=='replay':
        from .z8_ms157t_proof import replay
        replay()
    record=identity(args.action=='designate')
    from . import z8_ms157t_review as review
    if args.action=='capture':
        print(review.capture())
        return
    if args.action in ('check','append'):
        check(args.path,'缺本版私有输入路径')
        if args.action=='check':
            review.snapshot(args.path,review.account.now())
            print(json.dumps(dict(strategy=ID,checked=True,orders_enabled=False)))
            return
        review.append(args.path)
    result=dict(strategy=ID,**SAFETY,qualified=False,series='raw',scale=record['parameters']['scale'],
                registration=digest(REC),validation=record['validation']['counts'])
    result.update(review.status(args.action in ('targets','append')))
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
