"""Independent MS109b permissions. No cross-strategy portfolio import."""
from pathlib import Path
from hashlib import sha256
import numpy as np
from tools.data_center.storage import canonical
from .z8_ms109b_official import (ID, FIRST, RECORD, DATA, MODULES, PARAMS, check,
                                digest, read_json, catalog_lock, write_frozen)
from .z8_jlr96_review import account, clock, precheck, require_clock, ASSETS, SIGN
from .z8_jyp06_review import vector
HOME=DATA/'private'/'ms109b'
BOOK=HOME/'official-v1'

def risk_fn(equity):
    from . import z8_jlr_net as model
    check(np.isfinite(equity)and equity>0,'权益无效')
    pressure=model.d.locally(model.guard.pressures,size=equity)
    def compute(weights,third):
        return float(pressure((-np.sign(model.guard.g.SEVERE)*np.abs(weights))[None,:],third,1.3,.45,.15)[0])
    return compute

def close(frame,previous,equity):
    from .z8_cw11_life import weight
    from . import z8_jlr_net as model,z8_jlv_ledger as ledger
    from .z8_mta_policy import RuleA,permit
    check(__debug__,'不能关闭断言')
    held=vector(frame['held'],11);pending=vector(frame['pending'],11)
    raw=vector(frame['pre_age_core'],7);carry=vector(frame['prior_core'],7)
    ages=vector(frame['inventory_age'],7);boost=vector(frame['boost'],2)
    third=vector(frame['third'],4)
    reserve=float(frame['reserve']);cap=float(frame['third_limit']);brake=float(frame['brake'])
    check(0<=brake<=.06250001 and np.all((boost>=1)&(boost<=1.15000001)),'增强倍率或减速不符')
    check(0<=reserve<1 and 0<=cap<=min(.5,reserve)+1.e-9 and
          np.all(third>=0)and np.count_nonzero(third)<=1 and sum(third)<=cap+1.e-9
          and np.all(held[7:]>=0)and not any(pending[7:])and sum(np.maximum(held[7:],third))<=reserve+1.e-9,
          '第三仓旧义务、待核订单或本金上限不符')
    check(np.all(held[:7]*SIGN>=0)and np.all(carry*SIGN>=0)and np.all(raw*SIGN>=0)and
          np.all(pending>=0)and np.all(ages>=0)and not np.any((held[:7]==0)&(ages>0)),'持仓与仓龄不符')
    check(np.allclose(carry[4:],vector(previous['next_v7'],3),atol=1.e-9,rtol=1.e-9),'非相邻净义务')
    prior=vector(previous['age_cut'],2)
    check(np.all((prior>=0)&(prior<=.25))and 0<=previous['deferred']<=1 and
          type(previous['recovering'])is bool,'缺少前次许可')
    stress=risk_fn(equity)
    gate=ledger.Gate('MS109b',False,False,())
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
    allowed,_,log=permit(RuleA(**PARAMS),gate.pos,gate.pending,gate.carry5,goal,gate.owed,boost,None,stress,gate.net)
    net=gate.net-(goal[4:]-allowed[4:])
    check(np.isfinite(allowed).all()and np.all(allowed*SIGN>=0)and np.all(abs(allowed)<=abs(raw)+1.e-9)
          and np.all(abs(net)+1.e-8>=abs(allowed[4:])),'核准超出申请或预留不足')
    return dict(day=frame['day'],core=allowed.tolist(),third=third.tolist(),reserve=reserve,
        inventory_age=avg.tolist(),pressure_before=float(log[0]),pressure_after=float(log[2]),
        rejection=log[6:8].tolist(),stage='close_only',review_pending=True,submission_approved=False,
        state=dict(age_cut=cut.tolist(),deferred=float(gate.deferred),recovering=bool(gate.was_recovering),next_v7=net.tolist()))

def private_file(name):
    root=HOME.resolve()
    path=Path(name).resolve(strict=True)
    check(path.is_relative_to(root) and path.is_file(),'只接受本机 MS109b 私有输入')
    return path


def derive(packet,prior,day,now):
    require_clock(day,packet)
    check(packet['registration']==digest(RECORD),'输入不属于本版冻结登记')
    check(packet['source_end_ms']==packet['decision_ms'],'缺少最新共同收盘输入')
    check(packet.get('strategy')==ID and packet.get('modules')==MODULES and
          packet.get('allocation_windows')==[63,252] and packet.get('stage')=='post_allocation_pre_age', '上游组件不属于本版')
    source=private_file(HOME/packet['snapshot'])
    check(packet['snapshot_sha256']==digest(source),'账户快照摘要不符')
    raw=read_json(source)
    check(packet['decision_ms']<=raw['asof']<=raw['end']<=now and
          raw['end']-raw['asof']<=60000 and now-raw['end']<900000,'核对时点不符')
    check(packet['reconciled'] is True and packet['inventory_asof']==raw['end'],
          '仓龄、在途和组件未按相同账户核对')
    check(packet['day']==clock.latest(now),'旧收盘不可补录')
    stamp=packet.get('initial_state')
    if prior is None:
        check(day==FIRST and stamp and stamp['verified'] is True and stamp['strategy']==ID and
              account.jf.legacy.following(stamp['day'])==FIRST,'缺独立衔接状态')
        prior=stamp['state']
    else:
        check(stamp is None,'不可覆盖连续状态')
    check(packet.get('cost')=='main' and packet['assets']==ASSETS and
          not set(packet).intersection({'targets','orders','core','target','account','held','pending','goal'}),
          '本版不接受成品目标、外部账本或其他资产顺序')
    receipt=private_file(HOME/packet['activity'])
    check(packet['activity_hash']==digest(receipt),'成交记录摘要不符')
    act=read_json(receipt)
    check(act['sha']==digest(source)and act['day']==day and not act['missing'] and act['end']==raw['end']and
          act['scope']==list(account.ASSETS),'本次对账不完整')
    check(packet['allocation_verified'] is True and packet['funding_state_verified'] is True,'未核实双核与第三仓衔接')
    inv=account.inventory(raw)
    check(not any(inv['held'][11:]+inv['pending'][11:]),'四标的以外的实仓或义务须先核清')
    eq=inv['equity']
    frame=dict(packet,held=[w/eq for w in inv['held'][:11]],pending=[w/eq for w in inv['pending'][:11]])
    return close(frame,prior,eq)


def journal():
    rows=[]
    link=digest(RECORD)
    day=FIRST
    for f in sorted(BOOK.glob('*.json')):
        item=read_json(f)
        h=item.pop('checksum')
        check(h==sha256(canonical(item)).hexdigest() and item['parent']==link and f.stem==day,
              'MS109b 独立凭证断链')
        check(item['packet']['parent']==link,'输入包断链')
        expected=derive(item['packet'],rows[-1]['state'] if rows else None,day,item['recorded_ms'])
        check(expected==item['result'],'历史审批复核不一致')
        rows.append(expected)
        link=digest(f)
        day=account.jf.legacy.following(day)
    return rows,link,day


def append(path):
    p=read_json(private_file(path))
    z=precheck()
    BOOK.mkdir(parents=True,exist_ok=True)
    with catalog_lock(BOOK):
        rows,parent,day=journal()
        check(day==z['outputs']['main']['day'] and day==p['day'],'需要相邻且已完成的共同收盘')
        check(p['parent']==parent,'输入未绑定本版上一期')
        output=derive(p,rows[-1]['state'] if rows else None,day,account.now())
        now=account.now()
        check(day==clock.latest(now) and 0<=now-p['inventory_asof']<900000,'核对时点已过期')
        body=dict(parent=parent,recorded_ms=now,packet=p,result=output)
        check(not (BOOK/(day+'.json')).exists(),'禁止重复写入同一收盘')
        write_frozen(BOOK/(day+'.json'),dict(**body,checksum=sha256(canonical(body)).hexdigest()))
        journal()


def status(strict=False):
    latest=clock.latest(account.now())
    try:
        upstream=precheck()['outputs']['main']['day']
    except ValueError as exc:
        if str(exc)!='缺少最新已完成决策日输入':
            raise
        upstream=None
    rows,link,next_day=journal()
    end=rows[-1]['day'] if rows else None
    complete=end==latest==upstream
    state='current' if complete else 'waiting_first_close' if latest<FIRST else (
        'upstream_missing' if latest!=upstream else 'independent_inputs_missing')
    check(not strict or complete,'MS109b 暂无当期完整独立收据，禁止代用其他仓位')
    view=dict(asof=latest,upstream=upstream,recorded=end,next_close=next_day,complete=complete,
              state=state,decision_ms=clock.times(next_day)[2],independent_records=len(rows),
              source_required=['no03B / 345','SV44-live / plainStep','105 / 63+252','实际库存、仓龄与在途','独立衔接或上一期状态'],
              parent=link,orders_enabled=False)
    if strict:
        view.update(current=rows[-1],previous=rows[-2] if len(rows)>1 else None)
    return view
