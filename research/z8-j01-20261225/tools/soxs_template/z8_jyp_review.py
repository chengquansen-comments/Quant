"""JYP promotion dossier. Read-only shadow observation is separate from portfolio review."""
from .z8_jyp_audit import *
from . import z8_jyp_watch as watch
outp=here('review')
allview=parents+labels
def rd(name,f=ap,**kw):return rows34(name,folder=f,**kw)
def one(name,f=ap,**kw):return take(name,folder=f,**kw)
def met(k,c,ph='all',s='normal'):return one('metrics',key=k,cost=c,phase=ph,case=s)
def pressure(k,c,mode,ph='all',s='normal'):return one('risk',key=k,cost=c,phase=ph,case=s,clock=mode,test='extreme')
def checkall():
    gates=[]
    p=float(one('pbo',blocks=8,family='all')['pbo'])
    def cm(k,r,s='normal'):return all(float(met(k,c,s=s)['calmar'])>float(met(r,c,s=s)['calmar'])for c in cost)
    for k,r in product(labels,['J01','JY33L']):
        windows={};dsr={};events={};omissions={};match=True;wf=True;orig=True;survive=True
        for c in cost:
            z=met(k,c);ref=met(r,c);head=dict(key=k,cost=c,ref=r)
            gain=float(z['cagr'])-float(ref['cagr']);red=float(ref['dd'])-float(z['dd'])
            orig=orig and ((gain>=.20 and red>=0)or(gain>=0 and red>=.05))
            windows[c]={str(x['n'])+('-tail'if int(x['tail'])else '-head'):x for x in rd('windows',phase='all',**head)}
            a=one('robust',**head);dsr[c]={s:float(a[s])for s in ['iid','adjusted']}
            events[c]={x['start']:float(x['log'])for x in rd('events',**head)}
            omissions[c]={x['start']:float(x['relative'])>0 and float(x['calmarDelta'])>0 for x in rd('withdraw',checkp,**head)}
            e=one('equal',checkp,phase='all',**head)
            match=match and int(e['ok'])==1 and float(e['calmarDelta'])>0 and float(e['relative'])>0
            for name in [k,'choice']:
                row=one('forward',target=name,cost=c,ref=r)
                wf=wf and float(row['calmar'])>float(row['base'])
            for s in ['normal',*tests]:
                survive=survive and int(met(k,c,s=s)['auth'])==0 and int(pressure(k,c,'close',s=s)['hits'])==0
        adj=[cm(k+suffix,r)for suffix in ['early','late']]
        delay=cm(k,r,'single') and all(float(met(k,c,s='single')['multiple'])>float(met(r,c,s='single')['multiple'])for c in cost)
        verdict=robust34.decide(windows,dsr,p,adj,match,delay,cm(k,r),complete=True,independent_events=events,omissions=omissions,walk_forward=wf,forward=None,original_limits=orig)
        gates.append(dict(key=k,ref=r,status=verdict['status'],**verdict['gates'],two_neighbors=sum(adj)/2,no_close_or_approved_gap=survive,local_family=72,cross_family_complete=False,orders=False,eligible=False))
    return gates
def pair(fn):return '／'.join(str(fn(c))for c in cost)
def v(k,n,ph='all',s='normal'):return pair(lambda c:(str if n in ['time15','n15','n20','auth']else fmt34)(met(k,c,ph,s)[n]))
def col(k,n):return pair(lambda c:pressure(k,c,n)['hits'])
def tables():
    a=tbl34('方案|净年化|日历最大回撤|15% 次数|15% 水下天数|20% 次数|终值较 J01',[[k]+[v(k,n)for n in ['cagr','dd','n15','time15','n20','relative']] for k in allview])
    b=tbl34('方案|入篮前较 J01|入篮后较 J01|延迟一天较 JY33L|剔除布油较 JY33L|94 期原生较 J01',[[k,v(k,'relative','pre'),v(k,'relative','post'),v(k,'vs33',s='single'),v(k,'vs33',s='exOil'),pair(lambda c:fmt34(one('native',key=k,cost=c)['relative']))]for k in allview])
    cr=tbl34('方案|极端收盘|审批后|旧新重叠上界|延迟最大回撤|最差 5% 平均损失|年换手',[[k,col(k,'close'),v(k,'auth')if k not in ['J01','JY31D'] else '未归档',col(k,'overlap'),v(k,'dd',s='single'),v(k,'es'),pair(lambda c:format(float(met(k,c)['turn']),'.2f'))]for k in allview])
    def t(k,n):return pair(lambda c:fmt34(one('robust',key=k,cost=c,ref='J01')[n]))
    rb1=tbl34('方案|126 首|126 尾|252 首|252 尾|第一段|前三正段|扣前三段后',[[k]+[t(k,n)for n in ['126H','126T','252H','252T','top1','top3','ex3']]for k in allview[1:]])
    eq=tbl34('方案|对 JY33L|配平对 JY33L|配平回撤差|较 J01 固定现金 U|较 JY33L 固定现金 U',[[k,v(k,'vs33')]+[pair(lambda c:fmt34(one('equal',checkp,key=k,cost=c,ref='JY33L',phase='all')[n])) for n in ['relative','ddDelta']]+[pair(lambda c:format(float(met(k,c)[n]),',.0f'))for n in ['cashDelta','cash33']]for k in labels])
    ww=tbl34('方案|对 J01 撤最佳段|对 JY33L 撤最佳段|前移 2 期较 JY33L|后移 2 期较 JY33L',[[k]+[pair(lambda c:fmt34(one('withdraw',checkp,key=k,cost=c,ref=r,best=1)['relative']))for r in ['J01','JY33L']]+[v(k+f,'vs33')for f in ['early','late']]for k in labels])
    return {'RETURNS':a,'STAGES':b,'PRESSURE':cr,'ROBUST':rb1,'EQUAL':eq,'REVERT':ww}
def report():
    bind={f.name:verified(f)for f in [rootp,ap,checkp]}
    plan=read_json(watch.plan)
    assert digest(rootp/'protocol.json')==plan['strategy_protocol']
    for n,h in read_json(checkp/'protocol.json')['parameters']['run']['verified_normals'].items():assert digest(rootp/n)==h
    assert registration.pointer()==read_json(registration.ACTIVE)
    openp(outp,'review',dict(inputs=bind.copy(),pre=digest(watch.plan),subject=plan['id'],orders_enabled=False,auto_promote=False))
    gates=checkall()
    rowsave(outp,'gates.csv',gates)
    assert not any(x['status']=='通过' for x in gates)
    me=[];curves={}
    for k,c in product(allview,cost):
        curves[c+k]=(loadp1(c,k)['nav']/size).round(10).tolist()
        for x in rd('metrics',key=k,cost=c):
            ph,s=x['phase'],x['case']
            me.append(dict(**x,closeN=pressure(k,c,'close',ph,s)['hits'],overN=pressure(k,c,'overlap',ph,s)['hits']))
    rowsave(outp,'comparison.csv',me)
    finish(outp,dict(orders=False,qualified=[],observation=plan['id'],forward=0));bind[outp.name]=verified(outp)
    msg=memo
    for k,w in tables().items():msg=msg.replace(k,w)
    for n in [6,8]:msg=msg.replace('PBO'+str(n),fmt34(one('pbo',blocks=n,family='all')['pbo']))
    msg=msg.replace('FWD1',pair(lambda c:format(float(one('forward',target='choice',cost=c,ref='J01')['calmar']),'.2f')))
    md=msg+'\n\n## 版本与重放\n\n'+'　'.join(k+' = '+n for k,n in ids.items())+'\n\n'+ '　'.join(read_json(x/'protocol.json')['strategy_id']+'@0.1.0'for x in [rootp,ap,checkp,outp])+'\n\n先核对最新资金规则和 CW11 年龄摘要，嵌套年龄目录以原冻结协议、结果和产物哈希校验。上轮原始路径、整合协议、邻域、成交模拟及各项验收均已保留。全部重放需 Quant 历史输入及模块。独立观察使用单列的 plan.json，无实仓输入。'
    atomic_write(outp/'report.md',md.encode())
    atomic_write(outp/'candidates.json',canonical(dict(variants=ids,params=read_json(rootp/'protocol.json')['parameters'],parent=read_json(E34/'candidates.json'),observation=plan,history_only=labels[1:],orders=False,eligible=[])))
    atomic_write(outp/'state.json',canonical(dict(goal='最优候选整合与晋升审查',official=j1,completed=bind,qualified=[],observation=plan['id'],prereg=digest(watch.plan),auto_promote=False,orders=False,forward=0,positive='组合受压时加密单独承担额外预算折扣。平滑仓龄与精简V7有长窗收益增量。',negative='相邻仓龄敏感，集中度与局部PBO过高，最大回撤更深。',open='近端原生与连续压力情景，补足SV12及X109同步决策输入和独立库存。')))
    panel=dict(me=me,el=data(ap,'roles'),rb=data(ap,'robust'),nav=curves,span={ph:[l,h]for ph,l,h in spans},dates=d34,cases=dict(normal='正常',single='延迟一期',stuck='换仓阻塞',half='加密减半',half3='第三仓半量',exOil='去布油'))
    h=page34.replace('JY34–37','JYP01–04').replace('风险共用后，三仓付出了多少收益','三仓候选整合与晋升核验').replace('<option>JY34</option>','<option>JY34-C</option><option>JY36-R</option>').replace('OPTS',''.join('<option>'+k+'</option>'for k in labels)).replace('REPORT',render(msg)).replace('PACK',json.dumps(panel,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    sect=cat(outp);atomic_write(sect/'JYP01-04.html',h.encode())
    atomic_write(sect/'JYP01-04.binding.json',canonical(dict(html=digest(sect/'JYP01-04.html'),report=digest(outp/'report.md'),config=digest(outp/'candidates.json'),state=digest(outp/'state.json'),plan=digest(watch.plan),seals=bind)))
    print(sect)
memo="""# JYP01～04 三仓候选整合与晋升审查

正式检阅仍用 J01。按事前协议把 JYP01 列入独立研究观察并锁定版本。JYP04 常态收益最高，JYP02 的回撤更接近 JY33L，两者都保留作历史对照。四项均不具备通过验收的资格。未启用自动委托或自动检阅，也没有把其他组合的收益当作本轮前瞻。

## 一　候选如何整合

保留 JY33L 的 X109 资金归还与第三仓报价、WXC15 重启报价、345 挂法、1.075 倍双核基础请求、80% 加密新增压力上限。加密、V7 为核心，第三仓由剩余额度供给。原有仓位和在途义务持续占用本金。SV33 与 SV31 是同一经济路径，使用已核验的 SV31 三分账复算一次。JX138 的双核增强接替没有再叠加到 1.075 倍之上。去模型出现过非正权益，保留半导体保护。JMS、SV34 和第三仓后续择标未取得足够独立支持，未加入本轮模型。

| 版本 | 双核仓龄约束 | 半导体 | 本轮新增机制 |
|---|---|---|---|
| JYP01 | CW08R，10 期 | SV12 | JY34-C 加 JY36 的修复让位 |
| JYP02 | CW11，12 期连续均龄 | SV12 | 同上 |
| JYP03 | CW08R，10 期 | SV31 | 同上 |
| JYP04 | CW11，12 期连续均龄 | SV31 | 同上 |

硬均龄版按压力加权仓龄，满 10 个共同期后只对留存部分分步减少 12.5%，最多 25%。连续版在 6 到 18 期平滑过渡，单次最多 12.5 点。SV31 保留两条各 30% 的短模块，40% 的方向模块用 SMH。各版仅改变表列开关，WXC15 和 X109 等已作为共同底座。逐项组合均重新确定预留、订单、成交、残余与调拨费用。

## 二　本金承载与执行

PRESSURE

数字均为主成本／压力成本。前三栏为模拟压力达到权益 100% 的天数。核心采用原逐腿冲击的 1.3 倍和分档维持保证金，第三仓跌 45% 并对剩余名义计 15% 保证金及成本。审批后按可见库存和批准新增，收盘按模拟持仓，旧新重叠上界包含未批准目标并可能重复计第三仓同向名义。后者只用于识别脆弱处。缺口不能换算成真实强平次数或概率。80% 用于控制新增，已持和未退出仓位仍可能单独超线。

2026-04-28 的压力成本下，换仓阻塞使 JYP02 和 JYP04 模拟审批压力分别达 100.33% 与 100.59%。加密减仓只成交一半时，JYP03 达 100.15%。三种暴露落在同一日期，只能算一次历史证据。JYP01 六个场景双成本没有审批后或收盘缺口，重叠上界风险仍在。

## 三　收益与回撤

RETURNS

固定 75,000 U 规模，2021-10-06 至 2026-12-10 共 1,300 个共同收益期。年化按逐期复合的净收益指数及实际日历时长，现金另按固定规模加总。主压成本为单边 10／30 基点，含交易、资金费及调拨。日历回撤和恢复前高事件与共同收盘 Calmar 分列。保留 UTC20 已完成的加密日线和纽约共同收盘时钟，北京 08 时首挂。分钟行情只模拟成交。V7 长窗用固定的上游保护时钟与日收益，第三仓按次开代理。延迟按信号和报价状态单次后移，无法代表每笔 V7 真实延迟。

## 四　市场阶段和独立替换

STAGES

按 2025-09-05 共同收盘切分为 982／318 期。时间切分同时包含环境变化，无法单独推断 HYPE 的因果影响。去布油从开账剔除 BNO 重排。原生为 2026-07-29 至 12-10 独立开账的 94 期七合约及第三仓成交模拟，与长窗重叠。后段的 126／252 期非重叠窗口仅 2 个和 1 个，未达到单段验收所需数量。

EQUAL

配平在同一成本下同比降低较高一侧双核心初始申请，重做成交与库存，平均名义容差 0.10 个百分点。回撤差为候选减对照，以百分点阅读。只用于归因，不把事后系数带入正式目标。同预留现金对照保留双核心原始成交与调拨费用，逐期剥离第三仓交易净额，用净对数恒等式核对。

## 五　五行与周期

土衡量本金承载和深回撤天数，金将额外折扣给加密并保护 V7 方向。共同风险达到上限后，额外减仓和恢复首次最多 6.25 点，持续时最多 12.5 点，和原仓龄限制取严。水按实际库存计算可回收额，不提前信用未平仓。木用 5／21、21／63、42／126 期均线中价格已站上快线但快线未上穿慢线的占比，乘本次新需求与同向缺口交集，分步限制第三仓新增并保留 2.5 点缓冲。火保留获批趋势扩张，检验让位是否挤掉了盈利仓。

JYP01 只比 JY34-C 多了修复让位。该单项相对终值提高 0.84%／0.96%，入篮后只剩 −0.02%／+0.07%。JYP01 主成本对 J01 多赚 22,261 U，加密、V7 和第三仓分别贡献约 1,300、14,807、6,154 U，调拨费用归 V7。分段现金、恢复期和扩张期对数差、配平减仓及时率、调拨费、占用及尾损均在 roles.csv 中列示。JYP04 与 JYP02 的区别只在半导体模块。前者通过早段积累优势，后段两档均落后 JYP02。JYP04 相对 JY33L 的常态终值优势在等名义后反转，不能把收益差全归给新规则。新增收益的归因与信号触发日并不等价。

## 六　能否晋升

ROBUST

首尾窗口胜率按同一时期 Calmar 严格优于 J01 统计，前一段结束前不重选。第一段列指最大正贡献段的份额，前三正段上限 60%。扣前三段使用相对对数收益差，并非真实停用回放。局部 72 条路径八块 PBO 为 PBO8，六块为 PBO6。验收线为 20%。跨研究分支的全部历史搜索尚未覆盖。DSR 对整条策略测算，自身显著性不能替代相对增量。

REVERT

撤回期间仅停用本次新增的预算与修复干预，原仓龄和方向模块保持本版配置，旧仓沿路径真实延续。各版取两成本各自及联合最佳段的并集，JYP01 另做全部 13 段。只调整仓龄中心前后 2 期的邻域不参与重新选优。第 504 期后每 126 期按此前双成本较低的 Calmar 选择，留一期隔离。滚动选择后段 Calmar 为 FWD1，同期 J01 为 28.25／25.17。七折中三次选 JYP02、四次选 JYP04。固定 JYP01 的同段 Calmar 仅 28.15／24.87。独立账本收益拼接只作诊断，未虚构跨策略换仓成交。

## 七　状态边界

已封存 JYP01 研究观察协议，首次可观察决策为纽约 2026-12-28，当天常规收盘与 UTC20 日线均已完成后方可接收，次日北京 08 时前截止。研究工具只核验既有 JF01 公共输入摘要链和时点，缺日停止。没有启动定时任务，不接收私人账户数据。还需逐日接通 SV12、X109 的同步决策和独立库存与成交账本。当前候选决策和有效前瞻收益均为零。原 J01、JF01 及仓位检阅保持原状。"""

if __name__=='__main__':report()

