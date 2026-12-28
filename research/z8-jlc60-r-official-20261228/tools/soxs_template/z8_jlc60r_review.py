"""Independent R journal. The final risk calculation is shared, its inputs are not."""
from pathlib import Path
from hashlib import sha256
from tools.data_center.storage import canonical
from .z8_jlc60r_official import (ID, FIRST, RECORD, DATA, SIGNALS, check,
                                digest, read_json, catalog_lock, write_frozen)
from .z8_jlr96_review import (account, clock, precheck, require_clock, ASSETS,
                             close as approve)

HOME=DATA/'private'/'jlc60-r'
BOOK=HOME/'official-v1'


def close(frame,previous,equity):
    check(0 <= frame['third_limit'] <= frame['reserve']+1.e-9 and
          sum(frame['third']) <= frame['reserve']+1.e-9, '第三仓不得超出已批本金')
    return approve(frame,previous,equity)


def private_file(name):
    root=HOME.resolve()
    path=Path(name).resolve(strict=True)
    check(path.is_relative_to(root) and path.is_file(),'只接受本机 JLC60-R 私有输入')
    return path


def derive(packet,prior,day,now):
    require_clock(day,packet)
    check(packet['registration']==digest(RECORD),'输入不属于本版冻结登记')
    check(packet['source_end_ms']==packet['decision_ms'],'缺少最新共同收盘输入')
    check(packet.get('strategy')==ID and packet.get('modules')==SIGNALS and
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
              'JLC60-R 独立凭证断链')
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
    check(not strict or complete,'JLC60-R 暂无当期完整独立收据，禁止代用其他仓位')
    view=dict(asof=latest,upstream=upstream,recorded=end,next_close=next_day,complete=complete,
              state=state,decision_ms=clock.times(next_day)[2],independent_records=len(rows),
              source_required=['same / 345','cool','face / 63+252','实际库存、仓龄与在途','独立衔接或上一期状态'],
              parent=link,orders_enabled=False)
    if strict:
        view.update(current=rows[-1],previous=rows[-2] if len(rows)>1 else None)
    return view


