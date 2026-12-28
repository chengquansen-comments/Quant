"""JLR96 only. Validate an independent account, never reuse another strategy's targets."""
from pathlib import Path
from hashlib import sha256
from functools import lru_cache
import numpy as np

from . import z8_j01_official as account
from .z8_jyp06_review import vector
from .z8_jlr96_official import (ID, CLOCK, FIRST, RECORD, DATA, PARAMS, SIGNALS,
                                check, digest, read_json, catalog_lock, write_frozen)
from tools.data_center.storage import canonical

clock=account.clock
HOME=DATA/'private'/'jlr96'
BOOK=HOME/'official-v1'
SIGN=np.array([1.,1.,1.,1.,-1.,1.,1.])
ASSETS=list(account.ASSETS[:11])

def precheck():
    check(clock.CLOCK==CLOCK,'决策时钟版本不符')
    z=clock.review()
    check(z['strategy']=='Z3.73-20@0.1.0' and z['orders_enabled'] is False,'上游身份不符')
    return z

@lru_cache(None)
def gate_type():
    from . import z8_jlr_net as engine
    check(list(engine.netset['JLR96'])==PARAMS,'原实现参数不符')
    return engine.emergency()

def close(frame,previous,equity):
    """Amounts in this pure handoff are equity ratios, ages in common decisions."""
    from . import z8_jlr_net as model
    from .z8_cw11_life import weight
    check(__debug__ and np.isfinite(equity) and equity>0,'账户权益无效或断言已关闭')
    held=vector(frame['held'],11)
    pending=vector(frame['pending'],11)
    raw=vector(frame['pre_age_core'],7)
    ages=vector(frame['inventory_age'],7)
    carry=vector(frame['prior_core'],7)
    third=vector(frame['third'],4)
    reserve=float(frame['reserve'])
    ceiling=float(frame['third_limit'])
    check(np.all(held[:7]*SIGN>=0) and np.all(held[7:]>=0) and np.all(pending>=0),'持仓或在途方向不符')
    check(not pending[7:].any() and np.all(ages>=0) and not np.any((held[:7]==0)&(ages>0)),'未核实第三仓挂单或仓龄')
    check(np.all(raw*SIGN>=0) and np.all(carry*SIGN>=0),'目标或上期方向不符')
    check(0<=reserve<1 and 0<=ceiling<=.5+1e-9 and np.all(third>=0)
          and np.count_nonzero(third)<=1 and third.sum()<=min(1.5*reserve,ceiling)+1e-9
          and held[7:].sum()<=reserve+1e-9,'第三仓实占、标的或核准上限不符')
    check(np.allclose(carry[4:],vector(previous['next_v7'],3),atol=1.e-9,rtol=1.e-9),
          'V7 上期净义务与本版衔接不一致')
    gate=gate_type()('JYP06',False,False,())
    gate.spec=gate.spec|dict(line=PARAMS[6],h=PARAMS[5])
    # JLR96 uses the frozen emergency valve with admit-only core budget.
    gate.on=False
    gate.pos=held[:7].copy()
    gate.pending=pending[:7].copy()
    gate.carry5=carry.copy()
    gate.carry5[4:]=np.maximum(abs(carry[4:]),abs(held[4:7])+pending[4:7])*SIGN[4:]
    gate.owed=float(np.maximum(held[7:],third).sum())
    gate.log=[0.]*6
    gate.wood=gate.credit=gate.thirdcut=0.
    gate.deferred=previous['deferred']
    gate.up=previous['up']
    prior=vector(previous['age_cut'],2)
    check(np.all((prior>=0)&(prior<=.25)) and 0<=gate.deferred<=1
          and type(gate.up)is int and gate.up>=0,'上期审批状态不符')
    share=1.-reserve
    shock=model.stock.shock
    press=np.abs(gate.pos)*shock
    avg=model.blocks34(press*ages)/np.maximum(1.e-10,model.blocks34(press))
    keep=np.minimum(abs(gate.pos),abs(raw))
    cut=np.where(model.blocks34(keep)>1.e-9,np.clip(weight(avg,12),prior-.125,prior+.125),0.)
    common=raw.copy()/share
    common[:4]-=keep[:4]*cut[0]/share
    fv=1.-cut[1]*(keep[4:]@shock[4:])/max(1.e-12,model.stock.risk(raw)[1])
    common[4:]*=fv
    row=dict(prior=float(sum(held[7:])),goal=float(sum(third)),reserve=reserve)
    gate.apply(0,raw,share,row,common,fv)
    gate.on=True
    gate.remember(0,gate.carry5*equity,row,common,equity)
    goal=common*share
    decision=gate.rec[-1]
    net=raw[4:]-(decision[10:13]-decision[13:16])
    check(np.isfinite(goal).all() and np.all(goal*SIGN>=0) and np.all(abs(goal)<=abs(raw)+1.e-9)
          and np.all(abs(net)+1.e-9>=abs(goal[4:])), '审批扩大目标或误扣未退义务')
    v,owed=gate.old[0]
    burden=np.r_[np.maximum(abs(gate.pos[:4]),abs(carry[:4]))+pending[:4],v]
    pressure=model.d.locally(model.guard.pressures,size=equity)
    actual=float(pressure((burden*np.sign(-model.guard.g.SEVERE))[None,:],owed,1.3,.45,.15)[0])
    before,after=map(float,decision[1:3])
    return dict(day=frame['day'],core=goal.tolist(),third=third.tolist(),reserve=reserve,
                inventory_age=avg.tolist(),pressure_before=before,pressure_after=after,
                account_pressure=actual,review_pending=bool(max(actual,after)>.95+1.e-9 or
                                     gate.owed>max(ceiling,reserve)+1.e-9),
                stage='close_only',submission_approved=False,
                state=dict(age_cut=cut.tolist(),deferred=float(gate.deferred),up=int(gate.up),next_v7=net.tolist()))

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
    check(path.is_relative_to(root) and path.is_file(),'只接受本机 JLR96 私有输入')
    return path


def derive(packet,prior,day,now):
    require_clock(day,packet)
    check(packet['registration']==digest(RECORD),'输入不属于本版冻结登记')
    check(packet['source_end_ms']==packet['decision_ms'],'缺少最新共同收盘输入')
    check(packet.get('strategy')==ID and packet.get('modules')==SIGNALS and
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
    check(packet.get('cost')=='main' and packet['assets']==ASSETS and
          not set(packet).intersection({'targets','orders','core','target','account','held','pending','goal'}),
          '本版不接受成品目标、外部账本或其他资产顺序')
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
              'JLR96 独立凭证断链')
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
    check(not strict or complete,'JLR96 暂无当期完整独立收据，禁止代用其他仓位')
    view=dict(asof=latest,upstream=upstream,recorded=end,next_close=next_day,complete=complete,
              state=state,decision_ms=clock.times(next_day)[2],independent_records=len(rows),
              source_required=['two / 345','guarded','boost / 351','实际库存、仓龄与在途','独立衔接或上一期状态'],
              parent=link,orders_enabled=False)
    if strict:
        view.update(current=rows[-1],previous=rows[-2] if len(rows)>1 else None)
    if strict:
        view.update(current=rows[-1],previous=rows[-2] if len(rows)>1 else None)
    return view

