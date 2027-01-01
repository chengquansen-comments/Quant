"""Exact reduction, strict retention and upgrade are reported separately."""
from .z8_muq_audit_r1 import *
from .z8_muq_view import dashboard
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[coverageC,planC,parityC,*stages,fitC,metricsC,initialPress,pressC,integrated,testsC,familyC,auditC,attrC]
    assert all(sealed(q)for q in roots)
    doc=['# MS271E 三轮精简 · MS273 至 MS275'];web=[]
    def note(s):doc.append(s);web.append('<p>'+escape(s)+'</p>')
    def head(s):doc.append('## '+s);web.append('<h2>'+escape(s)+'</h2>')
    def tbl(labels,rows):
        vals=[[str(q) for q in x]for x in rows]
        assert vals and all(len(x)==len(labels)for x in vals),labels
        doc.append('\n'.join('| '+' | '.join(x)+' |'for x in [labels,['---']*len(labels),*vals]))
        def line(row,tag):
            return '<tr>'+''.join('<'+tag+'>'+escape(q)+'</'+tag+'>'for q in row)+'</tr>'
        web.append('<section><table>'+line(labels,'th')+''.join(line(v,'td')for v in vals)+'</table></section>')
    def two(rows,f,fmt='.2%',**kw):
        def fmt0(c):
            v=one(rows,cost=c,**kw)[f]
            return format(float(v),fmt)if v else '不足'
        return '／'.join(fmt0(c)for c in costs)
    def pair(rr,cols,**kw):return [two(rr,n,f,**kw)for n,f in cols]
    def low(rr,f='calmar',**kw):
        sel=pick(rr,**kw);assert len(sel)==2,(kw,len(sel))
        return format(min(float(q[f])for q in sel),'.4f')


    ev=lambda key:table(metricsC,key)
    main=ev('metrics');hit=ev('hype');win=ev('windows');conc=ev('concentration')
    test=table(testsC,'checks');stats=table(fitC,'fit');audit0=read(auditC/'results.json')['results']
    name=lambda k:{D:'MS188D',J:'MS189R'}.get(k,'MS'+k)
    periods={'actual':'主窗 1,300','dual':'无 HYPE 982','post':'有 HYPE 318','late':'后 487','native94':'原生重叠 94','full':'含代理 1,409'}
    leaders=leadersC()
    finding='推荐把 MS275E 用作下一轮精简研究母版。三轮合并了第三仓资金需求计算、压缩了跨日状态、专用化了趋势与保护信号。原倍率与等风险均严格保住 MS271E 和 MS254C 的双成本年化与回撤，有 HYPE 段也不落后。'
    nextStep='不要继续把不同口径的短中期强度替换成一个数值。MS275F 和 MS275U 的原倍率年化均下降。MS275E 与正式版相比，等风险年化仍低 10.70／9.24 个百分点，撤前三大贡献段后落后，保留原策略资格结论。'
    note(finding)
    note(nextStep)
    note('以 MS271E 为精简母版。其四条常规独立回放与 MS254C 一致，其他情景沿用逐次许可核对证据。重叠的参照按同一经济路径计算，图中用 MS254C 标识。正式版 MS185EM 独立比较。开发期锁定 '+name(leaders[0])+'，后段和入篮期只作检验。')
    note('严格保留要求同成本、同风险口径的年化不低、日历最大回撤不高，不给上轮的 0.5 点和 0.1 点容差。对正式版的晋升另要求历史稳健性、风险匹配和双成本共同收盘 Calmar。未作独立前瞻，不自动晋升或交易。')
    note('2021 年 5 月 3 日至 2026 年 12 月 10 日共 1,409 期，前 109 期按正式代理路径过渡。主窗从 2021 年 10 月 6 日共同收盘归一，1,300 期。其中前 813 期开发，后 487 期只作检验。2025 年 9 月 5 日 HYPE 入篮，前后分别为 982 和 318 期。各段仅重置评价高水位。原生合约重叠 94 期另列。所有结果均为已见历史。')
    note('固定 75,000 U 模拟执行，净收益按日复合。年化表示净值指数增长，实收损益单列。主／压成本依次计入手续费、资金费、调拨和借贷成本。原倍率 1.075，日历回撤含周末，Calmar 使用共同收盘回撤。相对终值按同期净值倍数之比减一计算。')
    note('纽约共同收盘及 UTC 20 点加密时钟保持原样。分钟只负责计价、模拟成交和风险核验。加密逐分钟盯市，每条常规路径复核 2,723,100 分钟。半导体和第三仓按日结算损益、按承诺计入压力，不覆盖三仓同步盘中跳空的全部风险。')
    head('一　三轮实际修改')
    tbl(['轮次','版本','删减内容','仍须保留'],[
        ['三仓结构','MS273E','双重软回收需求改为一个生效窗口，去掉备用压力试算和只读提交中转','当前真实缺口、未平及在途、主动回收、实际压力审批'],
        ['状态机','MS274E','删除备用调整向量，双向调配改成单向退让，复用前态','逐币许可、盈利锁定和数量锚'],
        ['交易信号','MS275E','只计算原趋势增强需要的四列输入，共用效率符号，删除未用信号','保留趋势强度、保护力度与原有卖出步速'],
        ['交易信号对照','MS275F','以已有 5 日方向效率替代原快确认强度','仅改变盈利增强端'],
        ['交易信号对照','MS275U','在 MS275F 上以 20 日方向效率替代中期强度','保留原有风控与主动回收']])
    note('三仓结构。原第三仓同时维护两套滚动需求。MS271E 实际使用木火信号给出的申请额度，重新计量后的真实目标仍用于现有资金缺口和风险核验。现在只更新原有生效的资金需求窗口，窗口周期和衰减规则保持不变。原本双核同时需要资金时，第三仓先停加，持续缺口再主动收回，旧仓未成交仍占用本金。')
    note('状态机。原双向调配在该链条上只允许向下调，故用非正单向状态替代。三币的另一组调整量恒为零。续持资格只取前一时点的上游授权，库存与盈亏只用已完成账本。被动归还和主动回收各用一个是否生效标记。滚动风险只保留最近 22 期损益、5 期信用及同步压力。其他完整历史仅供审计或上游信号使用。')
    note('交易信号。保留原来的趋势储备与浮盈支持，仅计算原 14 列特征面板中本层会用到的 4 列。5、20、60 日效率的正负号共用于投票、修复和卖出判断。这里只统计该层读取的输入，不代表整个组合只剩 4 个信号。快、中确认与原方向效率同号不等于强度相同，MS275F 和 MS275U 专门检验替代代价。')
    note('硬约束。已确认减仓以实际净减和原有减仓意图的交集计入，滚动五期按先进先出扣除新增。加密主动减仓保留仍有效的既有许可，增量出现新腿时合计最多 2.5 个账户百分点，续步最多 5 点。第三仓保留已有回收优先抵扣、首步停加、连续时主动回收的规则。硬性清仓不受这条额外卖出步长替代。')
    eq0=table(integrated,'alignment');ledger=table(integrated,'ledger')
    support=table(coverageC,'support');pr=table(integrated,'preserved')
    tbl(['母版原倍率','全期','无 HYPE','有 HYPE'],[[label,*pair(support,[(v,'.0f')for v in ('n','pre','post')],key=k0,side=1,mode='raw')] for k0,label in [('claim','两套资金需求不同'),('repeat','备用状态非零'),('guard','单向退让有效'),('sale','额外卖出'),('third','主动收回第三仓'),('fastSign','快确认与5日效率异号'),('midSign','中确认与20日效率异号'),('fastAmount','活跃时快强度不同'),('midAmount','活跃时中强度不同')]])
    tbl(['版本','常规主动卖出期','常规主动回收期','峰值额外卖出','峰值第三仓干预','加密分钟数'],[[name(k),*pair(pr,[('sales','.0f'),('activeRecall','.0f'),('sellMax','.3%'),('parkMax','.3%'),('fullMinutes',',.0f')],key=k,mode='raw')]for k in variants])
    tbl(['版本','八环境一致组数','账本差异值数','最大目标差','最大日历净值绝对差','最大压力差'],[[name(k),str(sum(v['exact']=='True'for v in q))+'/32',sum(int(v['changed'])for v in pick(ledger,key=k)),*[format(max(float(r[t])for r in q),'.5g')for t in ('goal','cal','pressure')]]for k in variants for q in [pick(eq0,key=k)]])
    note('八组执行环境 × 两种倍率 × 两档成本。逐值比对共同净值、日历净值、分仓净收益、持仓、目标、订单统计与压力分项。常规回放另核对母版独立账本和分钟压力明细。报告中的一致指历史数组相同，不把同一路径多次计为独立支持。')
    head('二　原倍率净收益与回撤')
    def row(k,mode,ph):
        q=pick(main,key=k,phase=ph,mode=mode,ref=B)
        return [name(k),*pair(q,[('cagr','.3%'),('dd','.3%'),('n20','.0f'),('d20','.0f'),('calmar','.3f')]),low(q),two(q,'relative','+.3%')]
    for ph in periods:
        tbl([periods[ph]+' · 原倍率','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'raw',ph)for k in subjects])
    tbl(['主窗原倍率','净值倍数','夏普','索提诺','10% 次数','15% 次数','最长回撤天数','最差日','尾部 5% 均损','上涨捕获','平均名义','年换手'],[[name(k),*pair(main,[('multiple',',.1f'),('sharpe','.3f'),('sortino','.3f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('gross','.2%'),('turn','.2f')],key=k,ref=B,phase='actual',mode='raw')]for k in subjects])
    tbl(['主窗原倍率','成交率','减仓成交率','费用 U','资金费 U','调拨费 U','第三仓预留','第三仓占用','旧仓未退日'],[[name(k),*pair(ev('execution'),[('fill','.2%'),('sell','.2%'),('costs',',.0f'),('fund','+,.0f'),('transfer',',.0f'),('meanReserve','.2%'),('hold','.2%'),('oldDays','.0f')],key=k,ref=B,mode='raw',phase='actual')]for k in subjects])
    pairs=table(integrated,'pairs');retention=table(auditC,'retention')
    yn=lambda v:'是'if v=='True'else'否'
    tbl(['版本','原倍率对母版','等风险对母版','入篮对母版','入篮对正式','对正式两种倍率均保留','正式晋升'],[[name(r['key']),*[yn(r[k])for k in ('raw','risk','motherHype','hype','strictOfficial')],r['rankStatus']]for r in retention])
    for md in modes:
        tbl(['主窗对母版 · '+('原倍率'if md=='raw'else'等风险'),'年化差','回撤差','Calmar 差','保留率','相对终值','年换手差'],[[name(k),*pair(pairs,[('dYear','+.4%'),('dDD','+.4%'),('dCM','+.4f'),('cmRatio','.3%'),('relative','+.4%'),('turn','+.3f')],ref=G,mode=md,key=k,phase='actual')]for k in variants])
    head('三　传导与实际变化')
    flow=table(integrated,'flow');cash=table(attrC,'cash')
    tbl(['原倍率','主动卖出期','卖出改变期','加密目标改变期','半导体目标改变期','第三仓目标改变期','订单变化期','第三仓停加期','额外收回期'],[[name(k),*pair(flow,[(f,'.0f')for f in ('active','sellDelta','crDelta','sectorDelta','parkDelta','execution','paused','trimmed')],key=k,mode='raw',phase='actual')]for k in variants])
    tbl(['净现金对母版','BTC 差 U','ETH 差 U','SOL 差 U','HYPE 差 U','半导体差 U','第三仓差 U','净差 U'],[[name(k),*pair(cash,[(v,'+,.2f')for v in ('btc','eth','sol','hype','semi','third','net')],ref=G,phase='actual',key=k)]for k in variants])
    note('目标和订单变化会延续至未来的资金、在途和交易，所以不能把所有变化日期当独立证据。账本中止盈、应减、未成交和已持量各自核算。常规固定规模损益与净值的复利比例分开。')
    head('四　锁定倍率后检验有 HYPE 阶段')
    note('仅用前 813 期按主压成本各自匹配正式版的收益年化波动。每次只改变加密倍率，半导体保持 1.075，重新执行完整三仓账本。最大相对误差 0.5%。后 487 期不改参数。')
    tbl(['开发期','加密倍率','正式波动','原波动','匹配后波动','相对误差','原年化','原回撤'],[[name(k),*pair(stats,[('scale','.5f'),('goal','.3%'),('raw_vol','.3%'),('risk_vol','.3%'),('gap','+.3%'),('raw_cagr','.2%'),('raw_dd','.2%')],key=k)]for k in subjects])
    for ph in ('actual','dual','post','late','native94'):
        tbl([periods[ph]+' · 等风险','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'risk',ph)for k in subjects])
    tbl(['有 HYPE','倍率','终值差','共同 Calmar 差','日历回撤差','主成本','压力成本'],[[name(k),'原倍率'if mode=='raw'else'等风险',*pair(hit,[('relative','+.3%'),('cm_delta','+.4f'),('dd_delta','+.3%')],key=k,mode=mode),*[one(hit,key=k,mode=mode,cost=c)['reasons']or'通过'for c in costs]]for k in variants for mode in modes])
    note('末两列列出未达到正式版的指标。后段仅能否决，不能凭后段表现替换开发期选择。等名义与同预留仅作归因，详见 allocation.csv。')
    tbl(['有 HYPE · 对 MS254C','倍率','终值差','回撤差','共同 Calmar 差'],[[name(k),label,*pair(pairs,[('relative','+.4%'),('dDD','+.6%'),('dCM','+.5f')],key=k,ref=G,phase='post',mode=mode)]for k in variants for mode,label in [('raw','原倍率'),('risk','等风险')]])
    head('五　执行顺序和极端压力')
    note('首次延迟回放的交接首个收盘存在差异。精简入口把应继续运行的篮子调整也延迟了一天，MS271E 与 MS254C 在当期仍保留 2.5% 篮子调整。初始结果单独留档。修订入口 r1 恢复这一先后顺序，重放全部延迟路径，另对全部候选的常规原倍率双成本复跑并逐字段核对。其他七种执行情景沿用原结果。最终以 06b-pressure 的汇总和 13-effects 的逐路径比较为准。')
    scenes0=table(pressC,'scenarios');union=table(pressC,'union')
    note('模型压力 100% 发出预警，200% 是本次研究否决线。两者均不能解释为实际强平概率。八种执行环境分别核对 1.3 倍冲击及 1.5 倍固定压力。对照在相同输入、相同倍率下复用核验过的历史路径。')
    for mode in modes:
        tbl(['原倍率' if mode=='raw' else '等风险','综合峰值','固定峰值','综合预警天','超过上限天','延迟年化','延迟回撤','延迟对正式终值'],[[name(k),two(union,'peak','.2%',key=k,mode=mode,phase='actual',type='pressure'),two(union,'peak','.2%',key=k,mode=mode,phase='actual',type='heavy'),*pair(union,[('alerts','.0f'),('over','.0f')],key=k,mode=mode,phase='actual',type='pressure'),*pair(scenes0,[('cagr','.2%'),('dd','.2%'),('relative','+.2%')],key=k,mode=mode,case='single',phase='actual')]for k in subjects])
    tbl(['原倍率对同环境正式版',*['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']],[[name(k),*[two(scenes0,'relative','+.2%',key=k,mode='raw',case=sc,phase='actual')for sc in scenes]]for k in variants])
    titles=['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']
    for mode,label in [('raw','原倍率'),('risk','等风险')]:
        tbl([label+' 对母版',*[name(k)for k in variants]],[[title0,*[two(eq0,'rel','+.3%',key=k,mode=mode,case=scene)for k in variants]]for scene,title0 in zip(scenes,titles)])
    note('上表逐个环境与同成本 MS254C 配对。百分数变化分别为相对累计终值与绝对回撤变化。成交环境并非独立行情。')
    head('六　窗口、贡献集中与反事实')
    def ratioWin(k,mode,width,tail):
        return '／'.join(r0['wins']+'/'+r0['n'] for c in costs for r0 in [one(win,key=k,cost=c,mode=mode,ref=B,phase='actual',width=width,tail=tail)])
    for mode,label in [('raw','原倍率'),('risk','配平')]:
        tbl([label,'126首端','126末端','252首端','252末端','正段','负段','有效正段','最大占比','前三占比'],[[name(k),*[ratioWin(k,mode,n,t)for n in (126,252)for t in (0,1)],*pair(conc,[('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%')],key=k,ref=B,phase='actual',mode=mode,group='events')]for k in variants])
    note('胜负按共同收盘 Calmar。每个成本与对齐分别至少胜 60%。相对净值对数正贡献最大的单段与前三段上限分别 30% 与 60%。不足五段记证据不足。固定63期分组、年度归因另见明细表。')
    def result(k,case):
        t=pick(test,key=k,case=case,phase='late'if case in ('expand','roll')else'actual')
        return two(t,'relative','+.2%')if len(t)==2 else '不足'
    tbl(['原倍率对正式','强度0.8','强度1.2','主选撤一','主选撤三','压选撤三','滚动重选','扩展重选'],[[name(k),*[result(k,t)for t in ('low','high','remove1-main','remove3-main','remove3-stress','roll','expand')]]for k in variants])
    note('敏感性只改变半导体新增额度步长，上下各扰动 20%，不改变主动回收与加密减仓速度。滚动 504 期和扩展训练均隔离 21 期，每 126 期用此前较低的双成本 Calmar 与正式版比较，后 487 期只作验证。移除最佳与前三贡献区间时切回正式版并重放后续交易，保留当时库存和单窗口资金状态。')
    pb=table(familyC,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('累计 1,635 条历史记录，原 1,620 项加五个版本及十个步长邻档。分区间按双成本净收益路径去重，DSR 校正计 1,641 次。所有样本均为已见历史。')
    tbl(['阶段内配平','区块长度','2.5%','中位','97.5%','两档均正','原倍率修正 DSR'],[[name(k),n,*pair(w,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(w[0]['both']),'.2%'),two(table(auditC,'dsr'),'adjusted','.2%',phase='actual',key=k)]for k in variants for n in (63,126)for w in [pick(ev('sample'),key=k,mode='risk',phase='actual',ref=B,width=n)]])
    head('七　判定与复核')
    note('原倍率双成本年化至少各增 20 个百分点或日历回撤至少各减 5 个百分点为实质改善线。有 HYPE 阶段须四格全部达标。稳健性检查还保留收益、回撤、事件集中和时序等门槛。缺证不视为通过。')
    tbl(['版本','通过项','未过项','不足项','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(auditC,'verdict')])
    note('验收保留失败与缺证项。相同路径的多个版本只说明实现可替代，不能重复增加策略的稳健性证据。没有修改生产登记、账户、检阅或委托。')
    note('800 组随机测试还覆盖空篮、单币、扩充和置换。合成连续卖出需求为 8 点、上期许可为 2 点时，规则仍能给到 7 点。首次同等需求最多为 2.5 点。第三仓连续缺口合成测试同时验证先停加与主动回收。')
    tbl(['方案','登记研究编号'],[[k,v]for k,v in (ids|extra).items()])
    data={m:{c:{k:book(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS275.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS275-compact@0.1.0',goal='三仓结构、状态机与交易信号精简，保留减仓步速和主动回收',mother=ids[P],reference=ids[G],official=ids[B],ceiling=limit200,warning=alarm,versions=ids,leaders=leaders,targets={c:targetVol(c)for c in costs},review=audit0,orders=False,promoted=False,history='已见历史',findings=finding,next=nextStep,seals=seals))
    z.write_frozen(cat/'MS275.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS275.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_muq_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()
