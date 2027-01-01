"""MS254C: a reduction in code paths versus a change in permission."""
from .z8_mup_audit import *
from .z8_mup_view import dashboard
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[coverageC,planC,parityC,*stages,fitC,metricsC,pressC,integrated,testsC,familyC,auditC,attrC,parentC,compatC]
    assert all(sealed(q)for q in roots)
    doc=['# MS254C 三轮精简 · MS270 至 MS272'];web=[]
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
    note('开发期按保留线和删减范围锁定 '+name(leaders[0])+'。精简母版是 MS254C，正式组合为 MS185EM。没有修改历史策略、正式登记、检阅或订单。')
    finding='若要求保留 MS254C 的原有卖出步速，优先 MS271E 紧凑实现。MS271L 常规双成本逐值相同，但遇到大额连续减仓有意改变了行为。若允许实际删一项交易判断，开发期锁定的 MS272C 达到精简保留线，原倍率主窗年化高 0.356／0.242 个百分点，日历回撤加深 0.080／0.076 个百分点。'
    nextStep='建议保留第三仓主动回收，不采用 MS272W 或 MS272J。MS272C 额外主动卖出从 22／23 期减到 9／9 期，微小收益主要来自 ETH，回撤和较低 Calmar 均逊于 MS254C。保留精简研究对照，不据此改变正式 MS185EM。'
    note(finding)
    note(nextStep)
    note('精简保留线按每一档成本单独检查。相对 MS254C 净年化最多少 0.5 个百分点，日历回撤最多加深 0.1 个百分点，共同收盘 Calmar 至少保留 99.5%。另列年化、回撤和 Calmar 全部不退的严格结果。程序等价、经济近似和独立晋升分开判断。')
    note('2021 年 5 月 3 日至 2026 年 12 月 10 日共 1,409 期，前 109 期按正式代理路径过渡。主窗从 2021 年 10 月 6 日共同收盘归一，1,300 期。其中前 813 期开发，后 487 期只作检验。2025 年 9 月 5 日 HYPE 入篮，前后分别为 982 和 318 期。各段仅重置评价高水位。原生合约重叠 94 期另列。所有结果均为已见历史。')
    note('固定 75,000 U 模拟执行，净收益按日复合。年化表示净值指数增长，实收损益单列。主／压成本依次计入手续费、资金费、调拨和借贷成本。原倍率 1.075，日历回撤含周末，Calmar 使用共同收盘回撤。相对终值按同期净值倍数之比减一计算。')
    note('纽约共同收盘及 UTC 20 点加密时钟保持原样。分钟只负责计价、模拟成交和风险核验。加密逐分钟盯市，每条常规路径复核 2,723,100 分钟。半导体和第三仓按日结算损益、按承诺计入压力，不覆盖三仓同步盘中跳空的全部风险。')
    head('一　实际删了什么')
    tbl(['轮次','版本','删除或替换的内容','边界'],[
        ['第一轮','MS270E','卖出盈亏和保护标签归因，重复释放计算','执行量与风险消耗仍逐期核实'],
        ['第二轮','MS271E','去掉待售统计、主动买回许可，合并保护与卖出','保留逐币上一次卖出许可的等价核验版'],
        ['第二轮','MS271L','再删上一期卖出许可，改用固定 2.5 点上限','极端连续减仓可能慢于原版'],
        ['第三轮','MS272C','去掉前次短效率复核，只看本期快慢效率','保留原盈利保护、第三仓主动回收'],
        ['第三轮','MS272W','第三仓只停加，不再主动回收和连续加速','保留上期短效率复核'],
        ['第三轮','MS272J','合并 MS272C 与 MS272W','检查两项交互，不相加外推']])
    note('MS254C 原本依据各币净减量与前期批准意图的交集计算释放。最近 5 期的新增占用按时间先后抵扣。对旧额度施加半导体走弱折扣，同步下跌只收紧超出上次已经批准的边际压力。上述公式没有使用卖出盈亏分类。MS270E 在一次审批中完成净减量核定和额度结转，删除额外的逐笔卖出分类回调与另一套五期队列。成本和成交仍由原账本结算。')
    note('在加密仓的盈利保护层，原程序生成 5 期应减量和实减量，按 3 个成分币统计共 30 个窗口数值。但该分支没有使用等待率。实际需要下行矩阵的对角项、盈利回吐、快慢效率、数量锚和恢复确认。上游的下行矩阵仍可供其他模块使用。原主动恢复通道输出恒为零，暂停额外加仓的判断保留。')
    note('MS271L 对每期主动卖出统一限制为账户 2.5 个百分点，删除 3 个逐币上次许可值。这是额外主动减仓的限额，不限制原生清仓和硬保护。母版会先保留仍适用的旧许可，新增部分再受首次 2.5 点或连续 5 点限制。MS271E 是看到合成边界后补做的等价实现，保留这一原始步速，不参与选优。')
    note('MS272C 沿用当前短效率为负的前提。原来上次短效率与本次中期效率各有半票，现在只看本次中期效率是否也为负。双负时全额进入原有上限，否则不额外主动卖出。MS272W 在双核都有未满足需求时，仅停止第三仓新增，先扣除原有计划回收，每期最多 2.5 点。第三仓老仓和在途义务仍然占用。')
    note('这里的删减数量只针对列出的计算和跨日状态，不把审计字段数量等同于策略信号数量。三项硬限制保持原样，包括不预支未成交卖单、先覆盖已有义务、转移新增的原 85% 审批线。')
    proof=table(compatC,'proof')
    eq0=table(integrated,'alignment')
    eq1=table(integrated,'identity')
    ledger=table(integrated,'ledger')
    support=table(coverageC,'support')
    tbl(['母版触发覆盖','主／压次数','无 HYPE','有 HYPE'],[[label,*pair(support,[(f,'.0f')for f in ('n','dual','post')],key=t,side=1,mode='raw')] for t,label in [('sale','主动卖出'),('extraBuy','额外主动买回'),('over2','主动卖出需求超过 2 点'),('over2half','主动卖出需求超过 2.5 点'),('unequalConfirm','两种确认结果不同'),('recall','第三仓主动回收'),('lend','向半导体传递额度')]])
    note('常规原倍率下，原主动卖出单日需求峰值为 '+two(support,'maxDirect','.4%',key='sale',side=1,mode='raw')+'。下表用合成卖出需求检查正常样本没有覆盖的边界。')
    tbl(['本期需卖','上期许可','母版可卖','MS271L 可卖'],[[format(float(r[k]),'.1%')for k in ('desired','oldSale','mother','lean')]for r in table(parityC,'boundary')if float(r['desired'])in (.024,.026,.08)])
    note('MS271E 的常规原倍率及等风险独立回放共四组，相对母版逐值改变 '+str(sum(int(v['changed'])for v in proof))+' 项。八情景下另在 MS270E 同一输入逐次比较原与精简算法的保护强度、批准输出及下次状态，共核对 '+str(sum(int(v['authorizations'])for v in eq1))+' 次许可。计数包含内部前缀预热，不是独立行情样本。')
    tbl(['版本','完全相同路径 / 32','常规账本非零差值数','最大目标差','最大日历净值差','最大压力差'],[[name(k),str(sum(v['exact']=='True'for v in q))+'/32',sum(int(v['changed'])for v in pick(ledger,key=k)),*[format(max(float(r[t])for r in q),'.5g')for t in ('goal','cal','pressure')]]for k in variants for q in [pick(eq0,key=k)]])
    note('每组路径逐值比较共同与日历净值、目标、已持、订单统计、分仓日收益和两套压力指标及子项。另核对常规完整账本、预留、调拨与成交。未改变的历史路径不能证明未来所有输入都等价。')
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
    tbl(['方案','原倍率保留','等风险保留','原倍率严格不退','等风险严格不退','有 HYPE 不退于正式','晋升判定'],[[name(r['key']),*[yn(r[k]) for k in ('raw','risk','rawStrict','riskStrict','hype')],r['rankStatus']]for r in retention])
    for md in modes:
        tbl(['主窗对母版 · '+('原倍率'if md=='raw'else'等风险'),'年化差','回撤差','Calmar 差','保留率','相对终值','年换手差'],[[name(k),*pair(pairs,[('dYear','+.4%'),('dDD','+.4%'),('dCM','+.4f'),('cmRatio','.3%'),('relative','+.4%'),('turn','+.3f')],ref=G,mode=md,key=k,phase='actual')]for k in variants])
    head('三　传导与实际变化')
    flow=table(integrated,'flow');cash=table(attrC,'cash')
    tbl(['原倍率','主动卖出期','卖出改变期','加密目标改变期','半导体目标改变期','第三仓目标改变期','订单变化期','第三仓停加期','额外收回期'],[[name(k),*pair(flow,[(f,'.0f')for f in ('active','sellDelta','crDelta','sectorDelta','parkDelta','execution','paused','trimmed')],key=k,mode='raw',phase='actual')]for k in variants])
    tbl(['净现金对母版','BTC 差 U','ETH 差 U','SOL 差 U','HYPE 差 U','半导体差 U','第三仓差 U','净差 U'],[[name(k),*pair(cash,[(v,'+,.2f')for v in ('btc','eth','sol','hype','semi','third','net')],ref=G,phase='actual',key=k)]for k in variants])
    note('目标和订单变化会延续至未来的资金、在途和交易，所以不能把所有变化日期当独立证据。账本中盈利保护、应减量、未成交和已持量各自核算。常规固定规模损益与净值的复利比例分开。')
    head('四　锁定倍率后检验有 HYPE 阶段')
    note('仅用前 813 期按主压成本各自匹配正式版的收益年化波动。每次只改变加密倍率，半导体保持 1.075，重新执行完整三仓账本。最大相对误差 0.5%。后 487 期不改参数。')
    tbl(['开发期','加密倍率','正式波动','原波动','匹配后波动','相对误差','原年化','原回撤'],[[name(k),*pair(stats,[('scale','.5f'),('goal','.3%'),('raw_vol','.3%'),('risk_vol','.3%'),('gap','+.3%'),('raw_cagr','.2%'),('raw_dd','.2%')],key=k)]for k in subjects])
    for ph in ('actual','dual','post','late','native94'):
        tbl([periods[ph]+' · 等风险','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'risk',ph)for k in subjects])
    tbl(['有 HYPE','倍率','终值差','共同 Calmar 差','日历回撤差','主成本','压力成本'],[[name(k),'原倍率'if mode=='raw'else'等风险',*pair(hit,[('relative','+.3%'),('cm_delta','+.4f'),('dd_delta','+.3%')],key=k,mode=mode),*[one(hit,key=k,mode=mode,cost=c)['reasons']or'通过'for c in costs]]for k in variants for mode in modes])
    note('末两列列出未达到正式版的指标。后段仅能否决，不能凭后段表现替换开发期选择。等名义与同预留仅作归因，详见 allocation.csv。')
    tbl(['有 HYPE · 对 MS254C','倍率','终值差','回撤差','共同 Calmar 差'],[[name(k),label,*pair(pairs,[('relative','+.4%'),('dDD','+.6%'),('dCM','+.5f')],key=k,ref=G,phase='post',mode=mode)]for k in variants for mode,label in [('raw','原倍率'),('risk','等风险')]])
    head('五　执行顺序和极端压力')
    scenes0=table(pressC,'scenarios');union=table(pressC,'union')
    note('模型压力 100% 发出预警，200% 是本次研究否决线。两者均不能解释为实际强平概率。八种执行环境分别核对 1.3 倍冲击及 1.5 倍固定压力。对照在相同输入、相同倍率下复用核验过的历史路径。')
    for mode in modes:
        tbl(['原倍率' if mode=='raw' else '等风险','综合峰值','固定峰值','综合预警天','超过上限天','延迟年化','延迟回撤','延迟对正式终值'],[[name(k),two(union,'peak','.2%',key=k,mode=mode,phase='actual',type='pressure'),two(union,'peak','.2%',key=k,mode=mode,phase='actual',type='heavy'),*pair(union,[('alerts','.0f'),('over','.0f')],key=k,mode=mode,phase='actual',type='pressure'),*pair(scenes0,[('cagr','.2%'),('dd','.2%'),('relative','+.2%')],key=k,mode=mode,case='single',phase='actual')]for k in subjects])
    tbl(['原倍率对同环境正式版',*['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']],[[name(k),*[two(scenes0,'relative','+.2%',key=k,mode='raw',case=sc,phase='actual')for sc in scenes]]for k in variants])
    titles=['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']
    for mode,label in [('raw','原倍率'),('risk','等风险')]:
        tbl([label+' · 同情景','MS271L 终值差','MS272C 终值差','MS272C 回撤差','MS272W 终值差','MS272J 终值差'],[[title0,*[two(eq0,f,'+.3%',key=k,mode=mode,case=scene)for k,f in [(L2,'rel'),(C,'rel'),(C,'dDD'),(W3,'rel'),(J3,'rel')]]]for scene,title0 in zip(scenes,titles)])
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
    note('额外转移、第三仓步长以及新固定卖出上限作 0.8 和 1.2 扰动。滚动 504 期与扩展训练隔离 21 期，每 126 期按两档较低 Calmar 在候选和正式版之间重选一次。滚动与扩展列仅看后 487 期。')
    pb=table(familyC,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('累计 1,620 条记录，含五个精简版本和十个步长邻档。按各自区间双成本路径去重。MS271E 是原卖出规则的另一实现，不另算收益证据。DSR 计入原六次中断，共 1,626 次。')
    tbl(['阶段内配平','区块长度','2.5%','中位','97.5%','两档均正','原倍率修正 DSR'],[[name(k),n,*pair(w,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(w[0]['both']),'.2%'),two(table(auditC,'dsr'),'adjusted','.2%',phase='actual',key=k)]for k in variants for n in (63,126)for w in [pick(ev('sample'),key=k,mode='risk',phase='actual',ref=B,width=n)]])
    direct=table(parentC,'checks')
    tbl(['MS272C 对 MS271L','单独撤回','终值差','Calmar 差'],[[label,desc,*pair(direct,[('relative','+.4%'),('excessCM','+.5f')],case=case,phase='actual')]for label0,desc0 in [('main','主成本选段'),('stress','压力成本选段')]for n,label in [(1,'最佳'),(3,'前三')]for desc,case in [(desc0,label0+str(n))]])
    note('MS272C 的微小收益改善依赖少数区间。按压力成本选最大贡献段切回上一轮，主压终值均落后。撤前三段后落后约 0.185%／0.203%。切换时只恢复前一日短效率判断，全程重新结算，未从其他版本复制仓位。')
    head('七　判定与复核')
    note('原倍率双成本年化至少各增 20 个百分点或日历回撤至少各减 5 个百分点为实质改善线。有 HYPE 阶段须四格全部达标。稳健性检查还保留收益、回撤、事件集中和时序等门槛。缺证不视为通过。')
    tbl(['版本','通过项','未过项','不足项','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(auditC,'verdict')])
    note('验收保留失败与缺证项。相同路径的多个版本只说明实现可替代，不能重复增加策略的稳健性证据。没有修改生产登记、账户、检阅或委托。')
    ctrl={v['version']:v['source']for v in read(parentC/'protocol.json')['parameters']['detail']['choices']}
    tbl(['方案','版本'],[[k,v]for k,v in (ids|extra).items()]+[['271E',ident]]+[[v,k]for k,v in ctrl.items()])
    data={m:{c:{k:book(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS272.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS272-lean@0.1.0',goal='以MS254C为母版合并传导、压缩卖出状态和简化信号',official=ids[B],mother=ids[G],ceiling=limit200,warning=alarm,versions=ids,compatible=ident,leaders=leaders,targets={c:targetVol(c)for c in costs},review=audit0,orders=False,promoted=False,history='已见历史',findings=finding,next=nextStep,seals=seals))
    z.write_frozen(cat/'MS272.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS272.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mup_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()
