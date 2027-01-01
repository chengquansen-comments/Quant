"""MS275E 唯一正式组合的独立只读登记及核验。"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from .z8_jlr96_official import (ROOT, REG, SAFETY, canonical, catalog_lock, check,
                               digest, match, read_json, rows, write_frozen)
from .z8_ms275e_proof import BIND, ID, KEY, PROOF, SOURCE, evidence, replay

ENTRY='tools.soxs_template.z8_ms275e_official'
REC=REG/'MS275E-v0.1.0.json'
ACTIVE=REG/'active_ms275e.json'
MANUAL=ROOT/'runbooks/ms275e-official-review.md'
PARITY='6223cbf7041583ba1bf4925261945eb49a4402976ac26ecfb422adaa8b889081'
COSTS=('main','stress')

def one(file,**filters):
    result=rows(SOURCE/file,**filters)
    check(len(result)==1,'证据不唯一 '+file)
    return result[0]

def configuration():
    check(__debug__ and SAFETY['read_only'] and not SAFETY['orders_enabled'],'须启用只读核验')
    seals=evidence()
    match(PROOF,PARITY)
    proof=read_json(PROOF)
    check(proof['strategy']==ID and proof['binding']==BIND and proof['history_only'] is True,
          '历史复现来源不符')
    check(len(proof['parity'])==4 and
          {(r['cost'],r['scenario']) for r in proof['parity']}==
          {(c,s) for c in COSTS for s in ('normal','single')},'历史复现路径不全')
    for r in proof['parity']:
        check(r['version']==ID and r['scale']==1.075 and r['periods']==1409 and r['decisions']==1300
              and r['exact_fields']==(79 if r['scenario']=='normal' else 9),'回放口径不符')
        match(SOURCE/r['source_path'],r['sha256'])
    gates=rows(SOURCE/'10-audit/gates.csv',key=KEY)
    counts={s:sum(g['status']==s for g in gates) for s in ('通过','未通过','证据不足')}
    verdict=one('10-audit/verdict.csv',key=KEY)
    lock=one('10-audit/retention.csv',key=KEY)
    check(counts=={'通过':32,'未通过':29,'证据不足':19} and len(gates)==80 and
          verdict['verdict']==lock['rankStatus']=='未通过' and lock['devLock']==lock['keep']=='True'
          and lock['strictOfficial']=='False' and lock['identical']=='32','研究验收状态改变')
    metrics={}
    pressure={}
    for c in COSTS:
        metrics[c]={}
        for phase in ('full','actual','pre','post'):
            row=one('07-metrics/metrics.csv',key=KEY,mode='raw',phase=phase,cost=c,ref='185EM')
            metrics[c][phase]={k:row[k] for k in ('first','end','cagr','dd','calmar','sortino','n20','d20')}
        pressure[c]={}
        for kind in ('pressure','heavy'):
            row=one('06b-pressure/union.csv',key=KEY,mode='raw',phase='actual',cost=c,type=kind)
            pressure[c][kind]={k:row[k] for k in ('peak','case','date','alerts','over')}
    pbo=float(one('09-family/pbo.csv',phase='actual',scope='union',n='8')['pbo'])
    src=read_json(SOURCE/'03-signals/protocol.json')
    check(src['variants'][KEY]==ID,'信号版本不匹配')
    modules=('z8_ms275e_official','z8_ms275e_review','z8_ms275e_proof','z8_core_order_review',
             'z8_jlr96_official','z8_jlr96_review','z8_ms109b_official','z3_decision_clock',
             'z8_muq_model','z8_muq_book_r1')
    return dict(strategy=ID,id='ms275e',version='0.1.0',entry_point=ENTRY,**SAFETY,
        designated='2027-01-02',authority='用户直接指定',qualified=False,
        runbook=MANUAL.name,runbook_sha256=digest(MANUAL),
        scope=dict(independent_journal=True,default_review=False,replaces_research_baseline=False,
                   production_instance=False,account_takeover=False,transfers_enabled=False),
        parameters=dict(series='raw',scale=1.075,cost='main',clock='z3-after-crypto@1.0.0',
            history_execution_usdt=75000,reference_closes=253,approval_memory=63,credit_memory=5,
            active_recall=True,first_step=.025,next_step=.05,version_key=KEY),
        validation=dict(standard='z8-risk-review@1.1.0',qualified=False,passed=False,
            through=proof['through'],history_only=True,counts=counts,actual_pbo8=pbo,
            open_gates={g['gate']:g['status'] for g in gates if g['status']!='通过'},
            metrics=metrics,pressure=pressure,comparison='Z8.MS185EM@0.1.0',
            warning='用户直接指定，量化验收未通过。等风险表现、收益集中度及跨期稳健性仍有缺口。'),
        evidence=dict(binding=BIND,source=SOURCE.name,seals=seals,parity=PARITY,
            code={s:digest(Path(__file__).with_name(s+'.py')) for s in modules}))

def pointer(record):
    return dict(strategy=ID,id='ms275e',version='0.1.0',entry_point=ENTRY,**SAFETY,
                qualified=False,record=REC.name,sha256=sha256(canonical(record)).hexdigest())

def identity(designate=False):
    record=configuration()
    files=((REC,record),(ACTIVE,pointer(record)))
    with catalog_lock(REG):
        if designate:
            for p,obj in files:
                check(not p.exists() or p.read_bytes()==canonical(obj),'拒绝覆盖登记 '+p.name)
            for p,obj in files:
                if not p.exists():
                    write_frozen(p,obj)
        for p,obj in files:
            check(p.is_file() and p.read_bytes()==canonical(obj),'登记不符 '+p.name)
    return record

def main():
    parser=argparse.ArgumentParser(description='MS275E 独立登记、只读核验及私有对账')
    parser.add_argument('action',choices=('designate','verify','replay','capture','check','targets','append'))
    parser.add_argument('path',nargs='?')
    args=parser.parse_args()
    check(__debug__,'须启用断言')
    if args.action=='replay':
        replay()
        return
    record=identity(args.action=='designate')
    from . import z8_ms275e_review as review
    if args.action=='capture':
        print(review.capture())
        return
    if args.action in ('targets','append'):
        review.require_receipts()
        return
    result=dict(strategy=ID,**SAFETY,qualified=False,series='raw',scale=record['parameters']['scale'],
                registration=digest(REC),validation=record['validation']['counts'])
    if args.action=='check':
        check(args.path,'须指定本版私有快照')
        raw,_,_=review.snapshot(args.path,review.account.now())
        result.update(snapshot_verified=True,decision_day=raw['decisionDay'],inventory_asof=raw['end'])
    result.update(review.status())
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))

if __name__=='__main__':
    main()
