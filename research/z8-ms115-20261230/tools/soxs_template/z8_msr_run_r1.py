"""Precommitted cash, inventory and budget interventions, identical signals throughout."""
from .z8_msr_base import *
failed=P
P=H/'02-both-r1'
# A three-day central horizon is bracketed by today's need and the existing five-session memory.
spec={'26':Rule(),'27':Rule('cash',horizon=3),'28':Rule('pause',horizon=3),
      '29':Rule('free',horizon=3),'30':Rule('cut',horizon=3),
      '31':Rule('none','restore',3),'32':Rule('none','capped',3),
      '33':Rule('free','capped',3),'34':Rule('cut','capped',3),
      '35':Rule('none','equal',3,1.)}
for n in ('29','30','32','33','34'):
    for flag,i in [('d1',1),('d5',5)]:
        spec[n+flag]=Rule(**(asdict(spec[n])|dict(horizon=i)))
for k in ['crypto','v7']:
    spec['33'+k]=Rule('free','capped',3,.5,k)
focus=['29','30','31','32','33','34']
candidate=['27','28',*focus]
names={k:'Z8.MS'+k+'@0.1.0'for k in spec}
roles={'26':'MS02原样','27':'仅退被动现金','28':'仅限制第三仓新增','29':'退现金并少加','30':'按缺口再卖旧仓',
       '31':'恢复缺口分预算','32':'恢复缺口分预算且限制申请压力','33':'现金及少加＋受限预算','34':'两步卖出＋受限预算','35':'原增强额度均分对照'}
def details():
    return dict(models={k:asdict(t) for k,t in spec.items()},purpose=roles,items=candidate,
       controls=['26','35','33crypto','33v7'],primary=['33','34'],events=blocks,scenarios=scenes,
       test='逐腿按未扣第三仓的当前目标，取同比上期同向正增与同向未覆盖量中较小者再扣在途。只保留当前尚有的新增需求，各腿按最近3共同期1、2/3、1/3衰减取大；完成或方向消失即清除。新增认定不使用未来成交。',
       cash='只动未承诺现金，保留最多2.5点缓冲。暂停仅抵扣缺口对应的第三仓新增；加强版先扣已减少和不再承诺额度，仍不足才卖存量，首次最多2.5点，随后5点。已释放额度归统一核心，卖出前保持旧义务。第三仓回补沿用原月选、2.5/5点及80%审批。',
       risk='原条件放行才改变增强分配，额外倍率之和仍≤15%。恢复份额为该核未满足需求压力/该核当前目标压力在两核中归一，和原63/252投票各半。受限版若新增压力高于原方案，按比例压回原压力。保留原步进、80%、95%和绝对上限，压力权重沿用原仓龄机制。延迟时先读取原延迟申请，再用当前可见计划分配，不能重复移动时钟。',
       gate='主压较低共同收盘Calmar。晋升要求全窗和两个篮子年化不降、回撤不深、双成本Calmar提高，压力不新增≥100%日期。先验主项33和34都检查，原常规强基线MS02，MS01、R、JLR96同时列出。主项以外若原始较低Calmar更高也要反证。重算高侧等名义，目标差0.001内，最多4次。无提前兑现，保留逐期相同核心和预留的现金归因。全部结果留存。',
       robustness='登记后按原13段加109期、季度与年度分组，撤最佳与前三段用原母版同期决策重演。查2022年1月布油换榜及2026年4至8月相连行情、2026-07-31跨周末。步长、预算、卖出限制严守原上限，不补选阈值。按126与252期首尾、历时扩展和滚动训练504期、6/8块PBO、DSR、独立原生94期，缺前瞻不晋升。')
def early(c,rule,scale=None,changes=None):
    # Independent causal proxy mirror: no live funds and no cash credit for open orders.
    monitor=Demand(shock)
    def observe(i,core,held):
        monitor.observe(core,held[:7],np.zeros(7),rule if changes is None else changes[i-j.start])
    def update(goal,old,cap,reserve):
        revised=monitor.release(goal,old,cap)
        committed=max(sum(old),sum(revised))
        free=max(0.,reserve-committed)
        reserve-=min(monitor.cash,max(0.,free-.025))
        assert reserve+1.e-9>=max(sum(old),sum(revised))
        return revised,reserve
    text=inspect.getsource(proxy.simulate)
    def edit(a,b):
        nonlocal text
        assert text.count(a)==1,a
        text=text.replace(a,b)
    edit('        core=np.r_[w,v];old3=held[7:]','        core=np.r_[w,v];old3=held[7:]\n        if i>=first:observe(i,core,held)')
    edit('        last=third.sum()', '        if i>=first:third,reserve=update(third,old3,cap,reserve)\n        last=third.sum()')
    edit('        bonus=np.minimum(aim,bonus+.05)','        if i>=first:aim=monitor.split(1+aim)-1 if monitor.rule.budget!="original" else aim\n        bonus=np.minimum(aim,bonus+.05)')
    edit("third_limit=min(.5,1.5*cap if base else cap)", "third_limit=min(.5,cap,reserve)")
    if scale is not None:
        assert text.count('1.075')==3
        text=text.replace('1.075','(alpha if i>=first else 1.075)')
    env=dict(vars(proxy),alpha=scale,monitor=monitor,observe=observe,update=update,first=j.start,
             bank=eng.early_bank(c,'live','price',False))
    exec(compile(text,'<early flow simulator>','exec'),env)
    return env['simulate']('R',c)
def evaluate(c,k,scale=None,route=None,ablate='both'):
    x,flow,shadow=late(c,spec[k],scale=scale,changes=None if route is None else route[CUT:],ablate=ablate)
    y=early(c,spec[k],scale,route)
    v=eng.join(x,y)
    return v,x,flow,shadow
def worker(c):
    for k in spec:
        v,x,flow,shadow=evaluate(c,k)
        if k=='26':
            for group,gold in [(v,base(c)),(x,nominal(c,'normal'))]:
                for field in group:np.testing.assert_array_equal(group[field],gold[field],err_msg=field)
        h.store(P/f'{c}-{k}.npz',**v)
        h.store(P/f'late-{c}-{k}.npz',**x)
        h.store(P/f'actions-{c}-{k}.npz',actual=flow,shadow=shadow)
        print(c,k,time.strftime('%H:%M:%S'),flush=True)
def run():
    validate(D)
    lock(P,'27-35',[D,prev.P,ms.P,ms.D,h.J,z.ten.OUT],details()|dict(repair='原109期代理在退预留后仍传入旧交易上限，触发本金断言。上限与归还后实际保留本金取较小值；不改历史文件和审批断言。',previous=digest(failed/'failed_run.json')),names)
    with ProcessPoolExecutor(2)as pool:list(pool.map(worker,COST))
    done(P,paths=2*len(spec))
if __name__=='__main__':
    try:run()
    except Exception as e:fail(P,e);raise
