"""Fixed comparison arms. Distinguish requests, confirmed inventory and realized returns."""
from .z8_jlk_gate import *
main5=['JLS57','JLS58','JLS59','JLS60']
def v5(rule='none',cr='two',se='bridge',age=True,mask='CV',vote=False):
    return policy5(cr,se,age,vote,rule,.50,mask)
def complexity5(a):
    cc,cs=states2[a['cr']];g,n=(10,17)if a['se']=='guarded'else (9,14 if a['se']=='floor'else 15)
    m=a['rule'];action=int(m!='none')
    # Separately charge backlog exclusion, stock PnL and funding origin if used.
    sg=action+int(m in ('loss','winner','both','lean','onlybad'))+int(m in ('both','passive','lean','transfer','onlybad'))
    gross=[cc,g,1,1+int(a['age'])+int(a['vote'])+action]
    sig=[cs,n,2,3+int(a['age'])+int(a['vote'])+sg]
    return dict(groups=sum(gross),signals=sum(sig),inside=int(sum(gross)<=18 and sum(sig)<=30),layers='|'.join(map(str,gross)),items='|'.join(map(str,sig)))
arms={
 'JLS57':v5('loss','nobtc','fast'),
 'JLS58':v5('both','weak','fast',False),
 'JLS59':v5(),
 'JLS60':v5('both','weak','fast',False,'CVT'),
 'JLS57-C0':v5(cr='nobtc',se='fast'),'JLS57-W':v5('winner','nobtc','fast'),
 'JLS57-P':v5('passive','nobtc','fast'),'JLS57-F':v5('transfer','nobtc','fast'),
 'JLS57-C':v5('loss','nobtc','fast',mask='C'),'JLS57-V':v5('loss','nobtc','fast',mask='V'),
 'JLS57-Q':v5('loss','short','fast'),'JLS57-K':v5('loss','nobtc','bridge'),
 'JLS58-C0':v5('none','weak','fast',False),'JLS58-Age':v5('none','weak','fast'),
 'JLS58-L':v5('loss','weak','fast',False),'JLS58-P':v5('passive','weak','fast',False),
 'JLS58-A':v5('onlybad','weak','fast',False),'JLS58-X':v5('lean','weak','fast',False),
 'JLS59-F':v5(se='fast'),'JLS59-D':v5(se='floor'),'JLS59-S':v5(se='slow'),
 'JLS59-2':v5(se='twoStep'),'JLS59-4':v5(se='fourStep'),
 'JLS59-R':v5(cr='nobtc',vote=True),'JLS59-M':v5(cr='short',vote=True),
 'JLS59-U':v5(cr='union',vote=True),'JLS59-V':v5(cr='nobtc',se='guarded'),
 'JLS59-Q':v5(cr='short',se='guarded'),'JLS59-A':v5(age=False,vote=True),
 'JLS60-T':v5('both','weak','fast',False,'T'),
 'JLS60-L':v5('loss','two','fast',False,'CVT'),
 'JLS60-A':v5('onlybad','weak','fast',False,'CVT'),
 'JLS60-X':v5('lean','weak','fast',False,'CVT'),
 'JLS60-D':v5('both','two','floor',False,'CVT'),
 'JLS60-B':v5('both','weak','bridge',False,'CVT')}
near5={'JLS59':['JLS59-2','JLS59-4','JLS59-S','JLS59-F']}
for k in ['JLS57','JLS58','JLS60']:
    near5[k]=[]
    for n in [25,75]:
        arms[k+'-'+str(n)]=arms[k]|dict(rate=n/100)
        near5[k].append(k+'-'+str(n))
criteria=dict(primary=main5,neighbors=near5,method=labels5,
 economic='顶部或反弹失败时，原组合存在重复补亏和因资金释放买回的风险。只限制已有持仓新增，保持首次、原有减仓、清仓与原压力优先权。反证包括拖慢真正反转、失去深跌利润、未平库存恶化、等敞口不优与去掉单一危机失效。',
 clock='复用JLR96第三仓月度195、原1.5倍交易上限与同一预留、1.075倍、双成本与硬压力。真实仓龄与浮盈均来自当期决策前可见的模拟成交，浮亏用含方向的持仓毛盈亏符号，手续费资金费进净账。第三仓按当日旧库存成本。V7组合只能同比缩，任何一腿到原定留存下限即止，未批准卖单不提前释放。',
 rule='57保留仓龄，浮亏或持平时只放行后续新缺口的一半。58撤仓龄，放行盈利主动增量，浮亏或被动新增只许一半。59去独立弱势恢复，原DEEP与普通反弹共用三步，原均龄保留。60把58扩至第三仓，四态为退出、减持、持有、允许增加。旧缺口不当作新增信号，已拒部分若仍被申请须重审。新建沿用原节奏。比例作用于当期剩余差额，续日仍符合才继续，非一次砍掉存量。当前许可消失不补旧目标。该规则与既有审批取严。新腿浮盈可恢复至当下许可，不额外放大。',
 controls='57-C0/58-C0/58-Age是同结构反事实，W对盈利加仓同幅限制，P仅被动、F仅资金和倍率，onlybad只挡主动补亏，lean只挡浮亏中的被动。C/V/T单仓，CV/CVT联合。V7方向原先仅在SOXL真正建立后才进主进攻态，bridge另测2/4步，fast保留深跌原直接许可，floor只许深跌，slow改用50线。第三仓声明为按已有库存可进一步扩张，原195筛选和风险上限不重记。',
 counting='原加密two 6/8，weak去放量6/7，short去背离暂停5/7，nobtc去BTC轮换5/7，union合并弱势5/8。V7原10/17，删斜率、熊市首次等待和独立WAIT状态后9/15，floor再少一项。第三仓1/2。资金审批1/3，年龄、增强投票各1/1，无投票时原增强平分。新增许可1组，旧缺口排除、盈亏、来源分别收费，按实际使用计。共同上游不变，诊断开关不计。按每条经济路径计算。',evidence='三基线与四主项均做同账本，单移、旧仓阻塞、加密减仓半量、第三仓半量、剔除布油、原生94。实际缩高侧双核心至平均总名义差0.1点内最多四次，另做全族现金配平。以同结构消融为对照，57/58/60撤加仓许可，59撤共享阶梯改回原方向并从暖机再算，13段主压最大及前三。按条件只用已有事件，不把单项撤销声称完整策略撤回。累计历史400条和新族，504期起隔离一期滚动。')
def part5(i):return folder5('main'+str(i))
batches5=[part5(i)for i in range(4)]
def site5(k):return part5(list(arms).index(k)%4)
def play(i):
    f=part5(i);subset=list(arms)[i::4]
    try:
        counts={k:complexity5(v)for k,v in arms.items()}
        assert all(r['inside']for r in counts.values()),[k for k,v in counts.items()if not v['inside']]
        lock(f,'series'+str(i),arms,criteria|dict(batch=subset,counts=counts),[lab4.auditdir,B5,D,T2,stage0,D5])
        boot();rows=[]
        for k in subset:
            for c in cost:
                x=run5(c,arms[k]);rows.append(saveone(f,k,c,'normal',x))
        rowsave(f,'index.csv',rows);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as e:record_failure(f,e);raise
if __name__=='__main__':play(int(sys.argv[1]))

