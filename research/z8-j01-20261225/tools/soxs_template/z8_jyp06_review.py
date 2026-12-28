"""JYP06 independent read-only journal. Never produce broker instructions."""
from pathlib import Path

import numpy as np

from . import z8_j01_official as account
from .z8_jyp06_official import (ID, CLOCK, FIRST, RECORD, Z3_ID, DATA, SPEC,
                                 check, digest, read_json, catalog_lock, write_frozen)
from tools.data_center.storage import canonical
from hashlib import sha256

clock = account.clock
HOME = DATA/'private'/'jyp06'
BOOK = HOME/'official-v1'
SLEEVES = ['Z8.345-314-priority75@0.1.0','Z8.WXC15-catch@1.0.0',
           'Z8.SV31-three-J01@0.1.0','Z8.JX109-entryFlow-50@0.1.0']
SIGN = np.array([1.,1.,1.,1.,-1.,1.,1.])


def precheck():
    check(clock.CLOCK==CLOCK, '决策时钟版本不符')
    z=clock.review()
    check(z['strategy']==Z3_ID and z['orders_enabled'] is False, 'Z3 上游身份不符')
    return z


def vector(v,n):
    check(isinstance(v,list) and len(v)==n and all(type(x) in (float,int) for x in v),'分腿字段不完整')
    a=np.array(v,float)
    check(np.isfinite(a).all(),'非有限数值')
    return a


def ratios(frame):
    # Input boundary is the confirmed joint allocation after capital reservation
    # and before age and common risk. It is not an existing J01 or Z3 target.
    check(__debug__, '不得关闭核验')
    check(frame.get('strategy')==ID and frame.get('cost')=='main' and frame.get('modules')==SLEEVES,
          '缺少 JYP06 本版的主成本组件')
    check(frame.get('stage')=='post_allocation_pre_age' and frame.get('reconciled') is True,
          '前置分配或实际库存未核对')
    check(set(frame).isdisjoint({'target','targets','orders','goal','core'}),'不得输入成品目标或委托')
    check(frame['assets']==list(account.ASSETS),'资产顺序不符')
    held=vector(frame['account']['held'],13)
    pending=vector(frame['account']['pending'],13)
    eq=float(frame['account']['equity'])
    check(np.isfinite(eq) and eq>0 and np.all(pending>=0),'权益或在途无效')
    held/=eq
    pending/=eq
    check(np.all(held[:7]*SIGN>=0) and np.all(held[7:]>=0),'实仓方向不符')
    check(not pending[7:].any(),'第三仓在途新增未确认，不能释放额度')
    check(np.all(vector(frame['prior_core'],7)*SIGN>=0),'原义务方向不符')
    raw=vector(frame['pre_age_core'],7)
    ages=vector(frame['inventory_age'],7)
    third=vector(frame['third'],6)
    reserve=float(frame['reserve'])
    check(0<=reserve<1 and np.all(raw*SIGN>=0) and np.all(ages>=0),'目标或仓龄无效')
    check(not np.any((held[:7]==0)&(ages>0)), '空仓残留仓龄')
    ceiling=float(frame['third_limit'])
    check(np.all(third>=0) and np.count_nonzero(third)<=3 and
          held[7:].sum()<=reserve+1.e-9 and 0<=ceiling<=1. and
          third.sum()<=min(ceiling,1.5*reserve)+1.e-9,'第三仓实占或核准名义不符')
    return eq,held,pending,raw,ages,third,reserve


def calculate(frame, previous):
    from . import z8_jyp_lock as model
    from .z8_cw11_life import weight
    eq,held,pending,raw,ages,third,reserve=ratios(frame)
    gate=model.Valve('JYP06',False,False,())
    check(gate.spec==SPEC,'JYP06 参数漂移')
    share=1.-reserve
    pos=held[:7]
    gate.pos=pos.copy()
    gate.pending=pending[:7].copy()
    gate.carry5=vector(frame['prior_core'],7)
    # The original code charges pending crypto separately. Count same-side V7
    # obligations only in its carry vector. Never credit outstanding reductions.
    gate.carry5[4:]=np.maximum(abs(gate.carry5[4:]),abs(pos[4:])+pending[4:7])*SIGN[4:]
    gate.owed=float(np.maximum(held[7:],third).sum())
    gate.on=True
    gate.credit=gate.wood=gate.thirdcut=0.
    gate.log=[0.]*6  # Pre-allocation telemetry is upstream of this handoff.
    gate.hair=previous['hair']
    gate.sign=previous['sign']
    gate.deferred=previous['deferred']
    gate.up=previous['up']
    check(0<=gate.hair<=1 and gate.sign in (-1,0,1) and 0<=gate.deferred<=1 and
          type(gate.up) is int and gate.up>=0,'上一期审批状态无效')
    prior=vector(previous['age_cut'],2)
    check(np.all((prior>=0)&(prior<=.25)),'上一期仓龄折扣无效')
    # Reuse the inventory risk weights and the original CW11 mean-age curve.
    shock=model.stock.shock
    exposure=np.abs(pos)*shock
    avg=model.blocks34(exposure*ages)/np.maximum(1.e-10,model.blocks34(exposure))
    keep=np.minimum(abs(pos),abs(raw))
    cut=np.where(model.blocks34(keep)>1.e-9,np.clip(weight(avg,gate.spec['h']),prior-.125,prior+.125),0.)
    common=raw.copy()/share
    common[:4]-=keep[:4]*cut[0]/share
    fv=1-cut[1]*(keep[4:]@shock[4:])/max(1.e-12,model.stock.risk(raw)[1])
    common[4:]*=fv
    row=dict(prior=float(sum(held[7:])),goal=float(sum(third)),reserve=reserve)
    gate.apply(0,raw,share,row,common,fv)
    gate.remember(0,gate.carry5*eq,row,common,eq)
    goal=common*share
    check(np.isfinite(goal).all() and np.all(goal*SIGN>=0) and np.all(abs(goal)<=abs(raw)+1.e-9),
          '组合审批扩大原许可或反向')
    # Reference stress uses frozen tiers. Report the actual notional stress
    # separately. Neither figure is a guarantee of safe execution.
    v,owed=gate.old[0]
    mass=np.r_[abs(pos[:4])+pending[:4],v]
    actual=model.d.locally(model.guard.pressures,size=eq)
    risk=float(actual((mass*np.sign(-model.guard.g.SEVERE))[None,:],owed,1.3,.45,.15)[0])
    before,after=map(float,gate.rec[-1][1:3])
    blocked=(gate.owed>max(float(frame['third_limit']),reserve)+1.e-9 or
             max(after,risk)>.90+1.e-9)
    return dict(day=frame['day'],core=goal.tolist(),third=third.tolist(),reserve=reserve,
                inventory_age=avg.tolist(),pressure_before=before,pressure_after=after,
                account_pressure=risk,review_pending=bool(blocked),
                stage='close_only',submission_approved=False,
                state=dict(hair=float(gate.hair),sign=int(gate.sign),age_cut=cut.tolist(),
                           deferred=float(gate.deferred),up=int(gate.up)))


def require_clock(day,packet):
    check(packet['clock']==CLOCK and packet['day']==day,
          '决策不连续或串用其他时钟')
    cutoff=clock.times(day)[2]
    check(packet['decision_ms']==cutoff and packet['source_end_ms']<=cutoff,
          '信号时点不符或前视')
    check(packet['upstream']==digest(clock.HOME/(day+'.json')),'上游收据不一致')


def private_file(name):
    root=HOME.resolve()
    path=Path(name).resolve(strict=True)
    check(path.is_relative_to(root) and path.is_file(),'只接受本机 JYP06 私有输入')
    return path


def derive(packet,prior,day,now):
    require_clock(day,packet)
    check(packet['source_end_ms']==packet['decision_ms'],'缺少最新共同收盘输入')
    check(packet.get('strategy')==ID and packet.get('modules')==SLEEVES and
          packet.get('stage')=='post_allocation_pre_age', '上游组件不属于本版')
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
    return calculate(dict(packet,account=account.inventory(raw)),prior)


def journal():
    rows=[]
    link=digest(RECORD)
    day=FIRST
    for f in sorted(BOOK.glob('*.json')):
        item=read_json(f)
        h=item.pop('checksum')
        check(h==sha256(canonical(item)).hexdigest() and item['parent']==link and f.stem==day,
              'JYP06 独立凭证断链')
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
        write_frozen(BOOK/(day+'.json'),dict(**body,checksum=sha256(canonical(body)).hexdigest()))
        journal()


def status(pair=False,strict=False):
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
    check(not strict or complete,'JYP06 暂无当期完整独立收据，禁止代用其他仓位')
    view=dict(asof=latest,upstream=upstream,recorded=end,next_close=next_day,complete=complete,
              state=state,decision_ms=clock.times(next_day)[2],independent_records=len(rows),
              source_required=['SV31','X109','345/WXC15','实际库存、仓龄与在途','独立衔接或上一期状态'],
              parent=link,orders_enabled=False)
    if strict:
        view.update(current=rows[-1],previous=rows[-2] if len(rows)>1 else None)
    if pair:
        other=None
        if upstream==latest:
            account.v18.verify()
            other=clock.targets()
        same=bool(complete and other and other['day']==end)
        return dict(comparable=same,merge_orders=False,combine_capital=False,
                    Z3=dict(strategy=Z3_ID,day=upstream,complete=other is not None,
                            targets=other if same else None),
                    JYP06=dict(view,strategy=ID,current=rows[-1] if same else None,
                               previous=rows[-2] if same and len(rows)>1 else None))
    if strict:
        return dict(strategy=ID,**view)
    view.pop('orders_enabled')
    return view

