"""Independent, user-designated MS185EM original authorization. Read only."""
import sys
sys.setrecursionlimit(max(4500,sys.getrecursionlimit()))
import argparse,json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from dataclasses import asdict
from .z8_jlr96_official import (ROOT, REG, R, DATA, SAFETY, check, digest, match, rows,
                                canonical, read_json, write_frozen, catalog_lock)
from .z8_ms185em_proof import ID,PROOF
from .z8_ms185em_kernel import MODEL
from .z8_ms157t_official import SPEC,gear
KEY='185EM'
VERSION='0.1.0'
CLOCK='z3-after-crypto@1.0.0'
ENTRY='tools.soxs_template.z8_ms185em_official'
FIRST='2026-12-30'
REC=REG/'MS185EM-v0.1.0.json'
ACTIVE=REG/'active_ms185em.json'
MODULES=['no03B/345','SV44-live/plainStep/157T','BZW39S/124E','MS129E/clean','MS177C/exit','MS185EM/EM']
SOURCE=R/'z8-ms184-187_20261231'
STAGED=SOURCE/'02-metal'
BIND='5573d0463482816ddba91bb3cecb5ba0ad79f74fa11249a4782f3bba454c523c'
PROOF_SHA='5bd055f652a02a4b6cd6856f95554ab882428b66668ceecb4a4be32ad1d7195b'

def configuration():
    from .z8_ms109b_official import sealed
    check(__debug__ and SAFETY['read_only'] and not SAFETY['orders_enabled'],'禁止跳过核验')
    seals=sealed(SOURCE,'MS187.binding.json',BIND)
    hdr=read_json(DATA/'backtest_catalog'/SOURCE.name/'MS187.binding.json')
    for name,filename in [('report','report.md'),('state','state.json')]:match(SOURCE/filename,hdr[name])
    match(DATA/'backtest_catalog'/SOURCE.name/'MS187.html',hdr['html'])
    state=read_json(SOURCE/'state.json')
    check(len(seals)==11 and state['seals']==seals and state['registry'][KEY]==ID and state['selected']==KEY,'原研究版本不符')
    src=read_json(STAGED/'protocol.json')
    check(src['variants'][KEY]==ID and src['strategy_version']==VERSION and
          src['parameters']['detail']['spec'][KEY]==asdict(MODEL)==dict(cap=.45,even=False,mode='exit',rule='EM',scale=1.075),'增强配置不符')
    match(PROOF,PROOF_SHA)
    proof=read_json(PROOF)
    check(proof['strategy']==ID and proof['history_only'] and
          [t['cost']for t in proof['parity']]==['main','stress'],'缺少双成本路径')
    metrics={};pressure={}
    for item in proof['parity']:
        c=item['cost']
        check(item['scale']==1.075 and item['decisions']==1300 and item['n']==1409 and item['minutes']==2723100,'原倍率证据异常')
        match(STAGED/f'{c}-185EM-raw.npz',item['full'])
        match(STAGED/f'{c}-185EM-raw-minutes.npz',item['minute'])
        one,=rows(SOURCE/'07-metrics/metrics.csv',cost=c,key=KEY,ref='157T',series='raw',phase='full')
        metrics[c]={v:float(one[v]) for v in ('cagr','dd','calmar','n20','d20','sortino')}
        q,=rows(SOURCE/'08-audit/union.csv',cost=c,key=KEY,series='raw',phase='full',scope='standard')
        pressure[c]=dict(peak=float(q['peak']),extreme_days=int(q['heavy']),max_boost=item['max_boost'])
    verdict=read_json(SOURCE/'08-audit/results.json')['results']
    gates=rows(SOURCE/'08-audit/gates.csv')
    counts=dict(Counter(q['status'] for q in gates))
    check(verdict['selected']==KEY and not verdict['qualified'] and not verdict['promoted']
          and counts=={'通过':36,'未通过':22,'证据不足':5},'验收信息异常')
    historical=src['data_visibility']['code']
    for f,h in src['data_visibility']['semi'].items():match(ROOT/'research'/f,h)
    code={}
    for tag in ('ms185em_official','ms185em_kernel','ms185em_review','ms185em_proof','ms157t_official',
                'core_order_review','core_order_guard','core_rights','ms109b_official','ms109b_review','jlr96_official',
                'jlr96_review','jyp06_review','j01_official','mta_policy','mtd_model','mte_model','mtn_model',
                'mtq_model','mtr_model','mts_model','mts_core','jlv_ledger','cw11_life','jlr_net','mtk_rule','jlc_ledger'):
        f=Path(__file__).with_name('z8_'+tag+'.py')
        if f.name in historical:match(f,historical[f.name])
        code[f.name]=digest(f)
    for name in ('z3_decision_clock.py','z3_short_lots.py'):
        code[name]=digest(Path(__file__).with_name(name))
    return dict(id='ms185em',strategy=ID,version=VERSION,name='MS185EM 三仓剩余额度与势能衰减版',
        entry_point=ENTRY,selected_on='2026-12-31',earliest_close=FIRST,clock=CLOCK,cost='main',**SAFETY,
        scope=dict(independent_journal=True,default_review=False,replaces_research_baseline=False,production_instance=False,account_takeover=False),
        parameters=dict(series='raw',scale=1.075,modules=MODULES,parent='Z8.MS177C@0.1.0',budget=SPEC,
            model=asdict(MODEL),windows=[63,252],energy_windows=[21,63],semi_split=[.3,.3,.4],first=1.2,continuous=1.4,
            third_windows=[84,105,126],sweep_step=.05,age=[6,18],age_cap=.25,age_step=.125,semi_line=.95,
            joint_ceiling=.975,crypto_gate=.8,third_gate=.8,stress_scale=1.3,room_threshold=.85,
            split=.15,agreement=.25,conditional_cap=.45,step_up=.05,step_down=.10,step_notional=.05,history_execution_usdt=75000),
        validation=dict(standard='z8-risk-review@1.1.0',qualified=False,passed=False,forward=0,
            through=proof['through'],counts=counts,open_gates=[t['item']for t in gates if t['status']!='通过'],
            metrics=metrics,pressure=pressure,warning='用户直接指定。量化验收未通过。后段收益不稳，贡献集中，1.3倍压力接近资金线，1.5倍标准冲击超限日期增加。'),
        evidence=dict(binding=BIND,parity=PROOF_SHA,source=SOURCE.name,stage=STAGED.name,code=code))

def pointer(r):
    return dict(id='ms185em',strategy=ID,version=VERSION,entry_point=ENTRY,record=REC.name,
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
    parser=argparse.ArgumentParser(description='MS185EM 正式只读登记与仓位检阅')
    parser.add_argument('action',choices=['verify','designate','targets','capture','check','append','replay'])
    parser.add_argument('path',nargs='?')
    args=parser.parse_args()
    check(__debug__,'须启用断言')
    if args.action=='replay':
        from .z8_ms185em_proof import replay
        replay()
    record=identity(args.action=='designate')
    from . import z8_ms185em_review as review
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