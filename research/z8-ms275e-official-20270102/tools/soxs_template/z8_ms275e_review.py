"""MS275E 私有对账和接管前状态。这里只提供事实，绝不生成委托。"""
from pathlib import Path
from .z8_jlr96_official import DATA, REG, canonical, check, digest, read_json, write_frozen
from .z8_jlr96_review import account, clock, precheck
from .z8_ms275e_proof import ID
from . import z8_core_order_review as guard
from . import z8_official_review as selector

HOME=DATA/'private'/'ms275e'
BOOK=HOME/'official-v1'
SCOPE='MS275E'
REC=REG/'MS275E-v0.1.0.json'

def selected():
    role=selector.resolve()
    check(role['strategy']==ID and role['registration']==digest(REC)
          and role['runbook']=='ms275e-official-review.md','当前正式版本或手册不符')

def local(path):
    p=Path(path).resolve(strict=True)
    check(p.is_file() and p.is_relative_to(HOME.resolve()),'仅接受本版独立私有输入')
    return p

def capture():
    selected()
    # Same guard, separate namespace. Never fall back to an older account reader.
    day=clock.latest(account.now())
    api=guard.source
    client=api.snap.pm.ReadOnlyPM()
    cutoff=clock.times(day)[2]
    raw=guard.collect(client,api.synced_get,account.now,cutoff)
    raw.update(strategyScope=SCOPE,decisionDay=day,registration=digest(REC))
    act=guard.history(client,api.synced_get,raw,day)
    guard.verified(raw,cutoff,account.now())
    check(day==clock.latest(account.now()),'已跨共同收盘')
    selected()
    HOME.mkdir(parents=True,exist_ok=True)
    path=HOME/('live-'+str(raw['end'])+'.json')
    write_frozen(path,raw)
    act.update(snapshot=path.name,sha=digest(path))
    write_frozen(path.with_name('activity-'+str(raw['end'])+'.json'),act)
    snapshot(path,account.now())
    return path

def snapshot(path,now):
    selected()
    p=local(path)
    raw=read_json(p)
    day=clock.latest(now)
    check(raw.get('strategyScope')==SCOPE and raw.get('registration')==digest(REC) and raw.get('guard')==guard.VERSION
          and raw.get('decisionDay')==day,'快照来源、在途版本或共同日不符')
    guard.verified(raw,clock.times(day)[2],now)
    path2=local(p.with_name('activity-'+str(raw['end'])+'.json'))
    act=read_json(path2)
    check(act['day']==day and act['guard']==guard.VERSION and act['cost']=='main' and act['snapshot']==p.name
          and act['sha']==digest(p) and canonical(raw)==p.read_bytes(),'账户活动与快照未绑定')
    check(account.jf.legacy.following(act['prior'])==day and act['start']==clock.times(act['prior'])[2],
          '对账区间不连续')
    guard.validate_activity(raw,act)
    selected()
    return raw,p,path2


def status():
    day=clock.latest(account.now())
    upstream=None
    try:
        upstream=precheck()['outputs']['main']['day']
    except ValueError as exc:
        if str(exc)!='缺少最新已完成决策日输入':
            raise
    # Any new journal needs its own authorization, format and receipt verification.
    check(not BOOK.exists() or (BOOK.is_dir() and not any(BOOK.iterdir())),
          '检测到未核实的本版账本，须校验接管授权和相邻收据')
    check(day==clock.latest(account.now()),'核验期间已跨共同收盘')
    return dict(cost='main',clock=clock.CLOCK,asof=day,upstream=upstream,
                next_close=account.jf.legacy.following(day),default_review=False,
                takeover=False,recorded=None,independent_records=0,complete=False,
                state='independent_inputs_missing' if day==upstream else 'upstream_missing',
                missing=['本版独立接管授权与前态','本版连续资金和风险记忆','本版收盘收据与实仓在途核对'])

def require_receipts():
    selected()
    check(status()['complete'],'MS275E 尚未独立接管，禁止追加收据或输出目标')
