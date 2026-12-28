"""JLC56, 57, 58 and 60 treatment family. JLC59 is a parity control."""
from .z8_jlv_ledger import *
from . import z8_jlv_semi as sem,z8_jlv_coin as cm
from .z8_jlc_checks import minimal_panel
def spec(c='same',v='unified50',b='original'):return (c,v,b)
main8=['JLC56','JLC57','JLC58','JLC60']
arms8={
 'JLC56':spec(v='single'),'JLC57':spec('cap'),'JLC58':spec(b='long'),'JLC60':spec('cap','single','long')}
for name in sem.configs:
    if name!='single':arms8['JLC56-'+name]=spec(v=name)
for name in cm.modes:
    if name not in ('same','cap'):arms8['JLC57-'+name]=spec(name)
for name in ['short','mid','slow','ends','fast','direct','mean','soft','majority']:arms8['JLC58-'+name]=spec(b=name)
arms8.update({
 'JLC60-CV':spec('cap','single'),'JLC60-CB':spec('cap',b='long'),'JLC60-VB':spec(v='single',b='long'),
 'JLC60-keep':spec('same','pair','long'),'JLC60-clock':spec('pivot','single','long'),
 'JLC60-wait':spec('cap','pause','long'),'JLC60-plain':spec('cap','single','direct'),
 'JLC60-two':spec('cap','single','ends'),'JLC60-cold':spec('watch','single','long'),
 'JLC60-floor':spec('cap','later','long'),'JLC60-full':spec('same','single','direct')})
near8={'JLC56':['JLC56-pair','JLC56-zero','JLC56-lock','JLC56-later'],
       'JLC57':['JLC57-fresh','JLC57-watch','JLC57-pivot'],
       'JLC58':['JLC58-short','JLC58-mid','JLC58-slow','JLC58-ends'],
       'JLC60':['JLC60-clock','JLC60-plain','JLC60-two','JLC60-cold','JLC60-floor']}
def count8(a):
    c,v,b=a
    nc,sc={'same':(6,8),'cap':(5,7),'fresh':(5,7),'watch':(6,7),'pivot':(6,7),'noedge':(6,8),'rel':(6,7),'breakonly':(6,7)}[c]
    nv,sv={'unified50':(9,16),'spread':(9,16),'cool':(9,15),'cash':(9,15),'single':(8,14),'pair':(8,15),'zero':(8,14),'broad':(8,15),'pause':(9,16),'simple':(9,15),'later':(8,12),'lock':(8,15)}[v]
    # A shorter voting window list is not a new deletion of the directional action.
    groups=[nc,nv,1,3];signals=[sc,sv,1,5]
    return dict(groups=sum(groups),signals=sum(signals),layers='|'.join(map(str,groups)),items='|'.join(map(str,signals)),inside=int(sum(groups)<=20 and sum(signals)<=32),goal=int(sum(groups)<=18 and sum(signals)<=28))
votes8=dict(original='原63/126/252三票的份额',short='63期单票',mid='126期单票',long='252期单票',fast='63和126两票',ends='63和252两票',slow='126和252两票',majority='三票多数',direct='原252期连续倒波动份额',mean='三窗连续份额均值',soft='126期连续份额')
details8=dict(coin=cm.modes,semi=sem.configs,vote=votes8,primary=main8,neighbors=near8,counts={k:count8(a)for k,a in arms8.items()},
  logic='不改变基础敞口、12期仓龄、杠杆和未退旧仓审批。JLC56把三个风险触发收束为同一个防守动作，去独立顶部跨日锁定与50线。JLC57以趋势重启代替独立背离暂停，背离先降到0.25倍，余一天低档，重新突破才准重新进攻。JLC58只复用既有252期方向，保留原有分步调拨和压力限额。JLC60合并。假设重复状态可能使恢复滞后，若少数趋势或误加仓损害风险则拒绝。',
  counts_rule='按母版既有功能计数，记忆合并本身不减组数。56删独立顶部锁定与第二次均线判定。57仅在取消独立暂停动作时减一组。58缩短输入数，方向分配仍计一组一项。59不改功能。日历日未完不交易，所有加减仓沿原上游许可，不改变策略初始历史或任何正式状态。',
  evaluate='冻结三条正式历史参照及JLC38。主项均做完整等敞口重演、延迟一期、两仓半量、旧仓阻塞、去布油、94期原生。另取同时高于JLR96两档Calmar的下限最高新路径；若无，改取18组28项内改变经济路径且下限最高者做反证。所有新增策略均与四基准做同窗、现金匹配、13段、年度、首尾126/252、6/8块PBO、DSR及504后每126期隔离一期扩窗。主项撤回相对精简母版的最佳或前三正段并重演，保留原正式基线扣账反证。无独立前瞻。')
part8=[path8('main'+str(i))for i in range(4)]
def origin(k):return part8[list(arms8).index(k)%4]
def wave(i):
    out=part8[i];ks=list(arms8)[i::4]
    try:
        lock8(out,'main'+str(i),arms8,details8|dict(batch=ks),[support,sm,cy,C7,V7,D7,D5])
        boot();rows=[]
        for k in ks:
            for c in cost:
                x=allocate(c,arms8[k]);rows.append(saveone(out,k,c,'normal',x))
        rowsave(out,'index.csv',rows);finish(out,dict(orders=False,forward=0));print(verified(out))
    except Exception as e:record_failure(out,e);raise
if __name__=='__main__':wave(int(sys.argv[1]))

