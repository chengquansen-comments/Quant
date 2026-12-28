"""JYP06, a user-designated read-only peer of Z3. No trading or deployment commands."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from .backtest_catalog import catalog_lock, read_json
from tools.market.jm8_v11 import write_frozen

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/local/soxs_template"
REG = DATA / "research_champions"
RESEARCH = DATA / "research"
RUN = RESEARCH / "z8-jyp-lock-review_20261228"
MAIN = RESEARCH / "z8-jyp-lock-main_20261228"
AUDIT = RESEARCH / "z8-jyp-lock-audit-r1_20261228"
CAT = DATA / "backtest_catalog" / RUN.name
PLAN = RESEARCH / "z8-jyp-preregister_20261228/plan.json"
RECORD = REG / "JYP06-v0.1.0.json"
PROOF = REG / "JYP06-replay-v0.1.0.json"
ACTIVE = REG / "active_jyp06.json"
PAIR = REG / "active_parallel_reviews.json"
Z3 = REG / "active_z3.json"
ID = "Z8.JYP06@0.1.0"
Z3_ID = "Z3.73-20@0.1.0"
STATUS = "USER_DESIGNATED_OFFICIAL_READ_ONLY"
ENTRY = "tools.soxs_template.z8_jyp06_official"
FIRST = "2026-12-28"
CLOCK = "z3-after-crypto@1.0.0"
SPEC = dict(parent="JYP04", semi=31, smooth=True, h=12, line=.90)
BINDING = "870af5c39410b1e2cabd73c0b997299a952d80d38a2648e953ae0383c6fe225a"
REPLAY = "facc9afafa525146f394479574970fdacc0e870c3c49399c36da2d8c7df782ba"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def match(path, expected):
    check(path.is_file() and digest(path) == expected, '冻结文件缺失或变动 ' + path.name)


def rows(path, **keys):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return [r for r in csv.DictReader(stream) if all(r[k] == v for k,v in keys.items())]


def identity():
    p = read_json(ACTIVE)
    check(p == pointer(), 'JYP06 只读指针不一致')
    c = read_json(RECORD)
    check(c == configuration(), 'JYP06 正式登记与冻结证据不匹配')
    return c


def configuration():
    binding = CAT / 'JYP05-08.binding.json'
    match(binding, BINDING)
    b = read_json(binding)
    for name, h in b['seals'].items():
        check(Path(name).name == name and name.startswith('z8-jyp-lock-'), '研究归档目录异常')
        run = RESEARCH / name
        match(run / 'results.json', h)
        rec = read_json(run / 'results.json')
        match(run / 'protocol.json', rec['protocol_sha256'])
        for file, sha in rec['artifacts_sha256'].items():
            check(Path(file).name == file, '证据路径异常')
            match(run / file, sha)
    for path, field in ((CAT/'JYP05-08.html','html'), (RUN/'report.md','report'),
                        (RUN/'state.json','state'), (RUN/'candidates.json','config')):
        match(path, b[field])
    match(PROOF, REPLAY)
    rpt = read_json(PROOF)
    check(rpt['strategy'] == ID and rpt['spec'] == SPEC and len(rpt['paths']) == 14, '复算身份不符')
    for row in rpt['paths']:
        match(RESEARCH / row['archive'], row['sha256'])
    p = read_json(MAIN / 'protocol.json')
    src = p['data_visibility']
    check(p['variants']['JYP06'] == ID and p['parameters']['model']['JYP06'] == SPEC, '冻结模型不符')
    check(read_json(RUN/'candidates.json')['variants']['JYP06'] == ID, '候选身份不符')
    match(PLAN,src['preregister'])
    match(RESEARCH/'z8-wx02-cycle_20261226/clock.npz',src['clock'])
    code = {}
    for group in ('inputs_code','overlay','scripts','study_code'):
        for name,h in src[group].items():
            match(Path(__file__).with_name(name), h)
            code[name] = h
    for name in ('z8_jyp06_official.py','z8_jyp06_review.py','z8_jyp06_replay.py','z8_jyp06_parity.py',
                 'z8_cw11_life.py','z8_jx109_entry.py','z8_jx140_budget.py','z8_jx124_engine.py',
                 'z8_jy_integrate_r1.py','z8_jy_integrated_water_r1.py','z8_j01_official.py',
                 'z8_cw08_stock_r2.py','z8_jx43_guard.py','z8_jx53_fixed.py','z8_jx96_cycle.py',
                 'z8_jx104_limit_r1.py','z8_j30_engine.py','z3_short_lots.py'):
        code[name] = digest(Path(__file__).with_name(name))
    gates = rows(RUN/'gates.csv', key='JYP06')
    check({r['ref'] for r in gates} == {'J01','JYP01','JY33L','JYP04'}
          and all(r['eligible']=='False' and r['status']=='未通过' for r in gates), '缺少历史反证')
    pbo = rows(AUDIT/'pbo.csv', family='all',blocks='8')
    check(len(pbo)==1 and pbo[0]['n']=='86', '试验族不一致')
    return dict(id='jyp06',strategy=ID,version='0.1.0',name='JYP06 三仓连续仓龄与新增预算',
                selected_on=FIRST,status=STATUS,entry_point=ENTRY,read_only=True,orders_enabled=False,
                auto_promote=False,clock=CLOCK,peer=Z3_ID,first_close=FIRST,
                parameters=dict(**SPEC,core_scale=1.075,age_range=[6,18],age_cap=.25,age_step=.125,
                                semi_model='Z8.SV31-three-J01@0.1.0',semi_shares=[.30,.30,.40],
                                third='Z8.JX109-entryFlow-50@0.1.0',crypto=['Z8.345-314-priority75@0.1.0','Z8.WXC15-catch@1.0.0'],
                                crypto_add_limit=.80,semi_new_only=True,recovery=[.0625,.125],
                                historical_execution_usdt=75000,account='实际统一账户独立只读'),
                validation=dict(standard='z2-robustness@1.0.0',passed=False,qualified=False,forward=0,
                                through=rpt['archive_end'],pbo=float(pbo[0]['pbo']),gates=gates,
                                note='用户指定。前三段集中度、PBO、回撤门槛未过，独立前瞻不足。极端存量仍可超线。'),
                evidence=dict(commit='7416e1528b95557867238795ab5423a12f17b563',binding=BINDING,
                              protocol=digest(MAIN/'protocol.json'),results=b['seals'],replay=PROOF.name,
                              replay_sha256=REPLAY,code=code))


def pointer(sha=None):
    return dict(id='jyp06',strategy=ID,version='0.1.0',record=RECORD.name,
                sha256=sha or digest(RECORD),entry_point=ENTRY,read_only=True,orders_enabled=False,auto_promote=False)


def parallel(new_digest=None):
    z = read_json(Z3)
    check(z['strategy']==Z3_ID and z['record']=='Z3.73-20-v0.1.0.json' and
          z['read_only'] is True and z['orders_enabled'] is False,'Z3 只读登记异常')
    match(REG / z['record'],z['sha256'])
    reg = read_json(REG / z['record'])
    check(reg['strategy']==Z3_ID and reg['status']==STATUS and reg['read_only'] is True and
          reg['orders_enabled'] is False,'Z3 正式身份不匹配')
    return dict(version='1.0.0',status=STATUS,read_only=True,orders_enabled=False,
                auto_promote=False,merge_orders=False,capital_split=None,clock=CLOCK,
                members=[dict(strategy=Z3_ID,pointer=Z3.name,sha256=digest(Z3),
                              entry_point='tools.soxs_template.z3_decision_clock'),
                         dict(strategy=ID,pointer=ACTIVE.name,sha256=new_digest or digest(ACTIVE),entry_point=ENTRY)])


def verify(pair=False):
    record=identity()
    peers=parallel()
    check(read_json(PAIR)==peers,'并列检阅索引不匹配')
    from . import z8_jyp06_review as review
    result=review.status(pair=pair)
    return dict(strategy=ID,status=record['status'],qualified=False,orders_enabled=False,read_only=True,
                peers=[m['strategy']for m in peers['members']],history_through=record['validation']['through'],
                replay_paths=14,**result)


def designate():
    check(__debug__,'不得关闭核验')
    expected=configuration()
    from . import z8_jyp06_review as review
    review.precheck()
    with catalog_lock(REG):
        # Do not replace existing registrations, including partial or conflicting ones.
        from tools.data_center.storage import canonical
        record_sha=hashlib.sha256(canonical(expected)).hexdigest()
        member=pointer(record_sha)
        peers=parallel(hashlib.sha256(canonical(member)).hexdigest())
        outputs=((RECORD,expected),(ACTIVE,member),(PAIR,peers))
        for path, data in outputs:
            check(not path.exists() or path.read_bytes()==canonical(data),'保护既有登记 '+path.name)
        for path, data in outputs:
            write_frozen(path,data)
    return verify()


def main():
    check(__debug__,'不得关闭核验')
    parser=argparse.ArgumentParser(description='JYP06 与 Z3 并列正式检阅，只读')
    parser.add_argument('action',choices=['designate','verify','pair','targets','append','replay'])
    parser.add_argument('path',nargs='?')
    args=parser.parse_args()
    if args.action=='designate':
        result=designate()
    elif args.action=='replay':
        identity()
        from .z8_jyp06_replay import replay
        result=replay()
        check(result==read_json(PROOF),'历史回放不一致')
        result=dict(strategy=ID,verified=True,paths=len(result['paths']),history_only=True)
    elif args.action in ('append','targets'):
        identity()
        check(parallel()==read_json(PAIR),'并列检阅索引不一致')
        from . import z8_jyp06_review as review
        if args.action=='append':
            check(args.path,'缺少独立输入包')
            review.append(Path(args.path))
        result=review.status(strict=True)
    else:
        result=verify(pair=args.action=='pair')
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))


if __name__=='__main__':
    main()

