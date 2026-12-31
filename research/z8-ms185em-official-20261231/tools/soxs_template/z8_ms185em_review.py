"""Independent, guarded MS185EM review receipts. Never submits an order."""
from hashlib import sha256
from pathlib import Path
import numpy as np

from .z8_ms185em_official import (ID, REC, DATA, FIRST, MODULES, SPEC, gear, digest, check,
                                 read_json, canonical, write_frozen, catalog_lock)
from .z8_jlr96_review import ASSETS, SIGN, account, clock, require_clock, precheck
from .z8_jyp06_review import vector
from .z8_ms109b_review import risk_fn
from . import z8_core_order_review as guard
from . import z8_ms185em_kernel as kernel

HOME=DATA/'private'/'ms185em'
BOOK=HOME/'official-v1'
SCOPE='MS185EM'

def close(frame,previous,equity):
    from .z8_cw11_life import weight
    from . import z8_jlr_net as model,z8_jlv_ledger as ledger
    from .z8_mta_policy import RuleA
    from .z8_mte_model import Proposal, approve
    from .z8_core_rights import Leg
    check(__debug__,'不能关闭断言')
    held=vector(frame['held'],11);pending=vector(frame['pending'],11)
    request=vector(frame['unboosted_core'],7);carry=vector(frame['prior_core'],7)
    ages=vector(frame['inventory_age'],7)
    prev=vector(previous['intention'],7)
    check(np.all(prev*SIGN>=0),'原申请方向不符')
    base=frame['semi_base']
    stage=gear(base,previous['semi_base'])
    check(frame['semi_used']==stage and frame['scale']==1.075,'半导体档位或基础倍率不符')
    third=vector(frame['third'],4)
    reserve=float(frame['reserve']);cap=float(frame['third_limit']);brake=float(frame['brake'])
    check(0<=brake<=.06250001,'半导体减速不符')
    check(0<=reserve<1 and 0<=cap<=.75+1.e-9 and
          np.all(third>=0)and np.count_nonzero(third)<=1 and sum(third)<=cap+1.e-9
          and np.all(held[7:]>=0)and not any(pending[7:])and sum(np.maximum(held[7:],third))<=reserve+1.e-9,
          '第三仓旧义务、待核订单或本金上限不符')
    check(np.all(held[:7]*SIGN>=0)and np.all(carry*SIGN>=0)and np.all(request*SIGN>=0)and
          np.all(pending>=0)and np.all(ages>=0)and not np.any((held[:7]==0)&(ages>0)),'持仓与仓龄不符')
    check(np.allclose(carry[4:],vector(previous['next_v7'],3),atol=1.e-9,rtol=1.e-9),'非相邻净义务')
    prior=vector(previous['age_cut'],2)
    check(np.all((prior>=0)&(prior<=.25))and 0<=previous['deferred']<=1 and
          type(previous['recovering'])is bool,'缺少前次许可')
    stress=risk_fn(equity)
    check(np.allclose(carry[:4],held[:4],rtol=1.e-9,atol=1.e-9),'加密存量未对齐')
    prior_grant=vector(previous['granted'],2)
    prior_nominal=vector(previous['prevnom'],2)
    check(min(prior_grant)>=0 and max(prior_grant)<=.45000001 and min(prior_nominal)>=0 and
          not any((prior_grant==0)&(prior_nominal>1.e-9)),'前期增强许可与名义不符')
    votes,energy=kernel.signals(frame['sleeve_marks'])
    used=kernel.grant(votes,energy,request,carry,held[:7],pending[:7],carry[4:],float(sum(np.maximum(held[7:],third))),
                      float(sum(held[7:])),float(sum(third)),reserve,prior_grant,prior_nominal,equity,stress,reserve<=1.e-10)
    boost=vector(used['boost'],2)
    raw=request*(1.-reserve)*np.repeat(boost,[4,3])
    check(np.all((boost>=1)&(boost<=1.45000001)) and np.isfinite(raw).all(),'增强申请无效')
    gate=ledger.Gate('MS185EM',False,False,())
    gate.risk=stress
    gate.pos=held[:7].copy();gate.pending=pending[:7].copy()
    gate.carry5=carry.copy()
    gate.carry5[4:]=np.maximum(abs(carry[4:]),abs(held[4:7])+pending[4:7])*SIGN[4:]
    gate.owed=float(sum(np.maximum(held[7:],third)))
    gate.deferred=previous['deferred'];gate.was_recovering=previous['recovering']
    shock=model.stock.shock
    press=abs(gate.pos)*shock
    avg=model.blocks34(press*ages)/np.maximum(1.e-10,model.blocks34(press))
    keep=np.minimum(abs(gate.pos),abs(raw))
    cut=np.where(model.blocks34(keep)>1.e-9,np.clip(weight(avg,12),prior-.125,prior+.125),0.)
    share=1.-reserve;common=raw.copy()/share
    common[:4]-=keep[:4]*cut[0]/share
    fv=min(1.-cut[1]*(keep[4:]@shock[4:])/max(1.e-12,model.stock.risk(raw)[1]),1.-brake)
    common[4:]*=fv
    gate.apply(0,raw,share,dict(prior=float(sum(held[7:])),goal=float(sum(third)),reserve=reserve),common,fv)
    goal=common*share
    allowed,_,log=approve(Proposal(**SPEC),None,RuleA(buffer=True,ceiling=.975,tier='both'),gate.pos,
                          gate.pending,gate.carry5,goal,gate.owed,boost,prev,raw,stress,gate.net)
    net=gate.net-(goal[4:]-allowed[4:])
    check(np.isfinite(allowed).all()and np.all(allowed*SIGN>=0)and np.all(abs(allowed)<=abs(raw)+1.e-9)
          and np.all(abs(net)+1.e-8>=abs(allowed[4:])),'核准超出申请或预留不足')
    buy=[Leg(str(i),prev[i]).buy_class(raw[i]) if raw[i]>0 else None for i in range(4)]
    return dict(strategy=ID,enhancement=used,semi_used=stage,crypto_buy_class=buy,ceiling=float(log[3]),day=frame['day'],core=allowed.tolist(),third=third.tolist(),reserve=reserve,
        inventory_age=avg.tolist(),pressure_before=float(log[0]),pressure_after=float(log[2]),
        rejection=log[6:8].tolist(),stage='close_only',review_pending=True,submission_approved=False,
        state=dict(semi_base=base,granted=used['granted'],prevnom=used['nominal'],
                   marks_tail=sha256(canonical(frame['sleeve_marks'][1:])).hexdigest(),intention=raw.tolist(),age_cut=cut.tolist(),deferred=float(gate.deferred),recovering=bool(gate.was_recovering),next_v7=net.tolist()))


def local(path):
    p=Path(path).resolve(strict=True)
    check(p.is_file() and p.is_relative_to(HOME.resolve()),'仅接受本版独立私有输入')
    return p

def capture():
    # Same guard, separate namespace. Never fall back to an older account reader.
    day=clock.latest(account.now())
    api=guard.source
    client=api.snap.pm.ReadOnlyPM()
    cutoff=clock.times(day)[2]
    raw=guard.collect(client,api.synced_get,account.now,cutoff)
    raw.update(strategyScope=SCOPE,decisionDay=day)
    act=guard.history(client,api.synced_get,raw,day)
    guard.verified(raw,cutoff,account.now())
    check(day==clock.latest(account.now()),'已跨共同收盘')
    HOME.mkdir(parents=True,exist_ok=True)
    path=HOME/('live-'+str(raw['end'])+'.json')
    write_frozen(path,raw)
    act.update(snapshot=path.name,sha=digest(path))
    write_frozen(path.with_name('activity-'+str(raw['end'])+'.json'),act)
    snapshot(path,account.now())
    return path

def snapshot(path,now):
    p=local(path)
    raw=read_json(p)
    day=clock.latest(now)
    check(raw.get('strategyScope')==SCOPE and raw.get('guard')==guard.VERSION
          and raw.get('decisionDay')==day,'快照来源、在途版本或共同日不符')
    guard.verified(raw,clock.times(day)[2],now)
    path2=local(p.with_name('activity-'+str(raw['end'])+'.json'))
    act=read_json(path2)
    check(act['day']==day and act['guard']==guard.VERSION and act['cost']=='main' and act['snapshot']==p.name
          and act['sha']==digest(p) and canonical(raw)==p.read_bytes(),'账户活动与快照未绑定')
    check(account.jf.legacy.following(act['prior'])==day and act['start']==clock.times(act['prior'])[2],
          '对账区间不连续')
    guard.validate_activity(raw,act)
    return raw,p,path2

def derive(packet,previous,day,now):
    check(day>=FIRST and clock.latest(now)==day,'禁止补录过期收盘')
    require_clock(day,packet)
    check(packet['strategy']==ID and packet['registration']==digest(REC) and packet['modules']==MODULES
          and packet['source_end_ms']==packet['decision_ms'] and packet['stage']=='post_base_pre_enhancement'
          and packet['cost']=='main' and packet['assets']==ASSETS and packet['allocation_windows']==[63,252]
          and packet['third_windows']==[84,105,126],'策略、输入时点或资金周期错误')
    check(not set(packet).intersection({'held','pending','account','orders','target','targets','core','goal','boost','pre_age_core','desired','votes','pressure','enhancement','permission'}),
          '禁止注入仓位或成品目标')
    check(all(packet[k] is True for k in ['reconciled','allocation_verified','funding_state_verified',
                                          'semi_verified','age_verified','third_verified','marks_verified']),'资金与仓位来源未核清')
    raw,p,act=snapshot(HOME/packet['snapshot'],now)
    check(digest(p)==packet['snapshot_sha256'] and digest(act)==packet['activity_hash']
          and raw['end']==packet['inventory_asof'] and 0<=now-raw['end']<900000,'对账时点或摘要不符')
    stamp=packet.get('initial_state')
    if previous is None:
        check(stamp and stamp['verified'] is True and stamp['strategy']==ID and
              account.jf.legacy.following(stamp['day'])==day,'首次衔接须有本版独立上期状态')
        previous=stamp['state']
    else:
        check(stamp is None,'不得重置连续账本')
    marks=packet['sleeve_marks'];ds=packet['mark_days']
    check(isinstance(marks,list) and len(marks)==253 and isinstance(ds,list) and len(ds)==253 and ds[-1]==day
          and list(clock.model.x.PH.F.schedule(ds[0],day))==ds,'缺少本版连续共同收盘数据')
    for pair in marks:check(min(vector(pair,2))>0,'净值无效')
    check(sha256(canonical(marks[:-1])).hexdigest()==previous['marks_tail'],'上期参考净值前缀改变')
    inv=account.inventory(raw)
    check(not any(inv['held'][11:]+inv['pending'][11:]),'未核清其他标的义务')
    eq=inv['equity']
    check(np.isfinite(eq) and eq>0,'权益无效')
    frame=dict(packet,held=[w/eq for w in inv['held'][:11]],pending=[w/eq for w in inv['pending'][:11]])
    return close(frame,previous,eq)

def journal():
    link=digest(REC)
    chain=[]
    for path in sorted(BOOK.glob('*.json')):
        item=read_json(local(path))
        sig=item.pop('checksum')
        day=path.stem
        check(item['parent']==link==item['packet']['parent'] and sig==sha256(canonical(item)).hexdigest(),
              '本版凭证断链')
        if chain:check(account.jf.legacy.following(chain[-1]['day'])==day,'缺相邻收盘')
        result=derive(item['packet'],chain[-1]['state'] if chain else None,day,item['recorded_ms'])
        check(result==item['result'],'历史复核不符')
        chain.append(result)
        link=digest(path)
    return chain,link

def append(path):
    p=read_json(local(path))
    BOOK.mkdir(parents=True,exist_ok=True)
    with catalog_lock(BOOK):
        chain,parent=journal()
        day=precheck()['outputs']['main']['day']
        if chain:check(account.jf.legacy.following(chain[-1]['day'])==day,'本版未逐日衔接')
        check(day==p['day'] and p['parent']==parent,'上游或前期不符')
        now=account.now()
        out=derive(p,chain[-1]['state'] if chain else None,day,now)
        body=dict(parent=parent,recorded_ms=now,packet=p,result=out)
        f=BOOK/(day+'.json')
        stamp=account.now()
        check(not f.exists() and day==clock.latest(stamp) and 0<=stamp-p['inventory_asof']<900000,
              '过期或重复写入')
        write_frozen(f,dict(**body,checksum=sha256(canonical(body)).hexdigest()))

def status(strict=False):
    day=clock.latest(account.now())
    upstream=None
    try:upstream=precheck()['outputs']['main']['day']
    except ValueError as error:
        if str(error)!='缺少最新已完成决策日输入':raise
    chain,parent=journal()
    recorded=chain[-1]['day'] if chain else None
    ok=recorded==upstream==day
    check(not strict or ok,'MS185EM 独立收据未齐，不输出组合目标')
    v=dict(asof=day,cost='main',clock=clock.CLOCK,default_review=False,takeover=False,upstream=upstream,recorded=recorded,independent_records=len(chain),complete=ok,
           next_close=account.jf.legacy.following(recorded) if recorded else max(FIRST,day),
           parent=parent,state='current' if ok else 'upstream_missing' if day!=upstream else 'independent_inputs_missing')
    if strict:v.update(current=chain[-1],previous=chain[-2] if len(chain)>1 else None)
    return v