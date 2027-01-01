"""Three optimization rounds and a simplification against official MS185EM."""
from .z8_muo_audit import *
from .z8_muo_view import dashboard
from .z8_muo_execution import out as attribution
from .z8_muo_bridge_r1 import bridgeID
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[coverageC,planC,parityC,*stages,fitC,metricsC,pressC,integrated,testsC,familyC,auditC,attrC,parentC,attribution,bridgeC]
    assert all(sealed(q)for q in roots)
    doc=['# MS266–269 · 修复信号与第二次加仓'];web=[]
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
    note('开发期锁定 '+name(leaders[0])+' 和精简对照 '+name(leaders[1])+'。正式版仍为 MS185EM。研究结果不改变调仓或委托。')
    summary='正式 MS185EM 保持不变。确认追加 MS267C 比只做首步 MS266P 的主窗净年化多 0.128／0.015 个百分点，日历最大回撤加深 0.032／0.043 个百分点，两档共同 Calmar 都下降。相对机械追加 MS267M，终值低 0.046%／0.114%。未证实第二次加仓具有独立价值。'
    nextStep='停止扩大第二档。若继续研究，优先检查首步确认后是实际加仓、少减仓还是仍未兑现，分开检验失败修复时暂停新增的成本。保留 MS254C 独立研究对照，不按后段重新挑选模型。'
    note(summary)
    note('唯一母版是正式 MS185EM。MS254C 仅作历史对照。没有继承其风险转移规则。试验保留基础份额时钟、加密成分币对称与原 BTC 轮换、半导体方向与第三仓资金约束。独立重算授权、未平仓位、成交、费用和回收。')
    note('2021 年 5 月 3 日至 2026 年 12 月 10 日共 1,409 期，前 109 期按正式代理路径过渡。主窗从 2021 年 10 月 6 日共同收盘归一，1,300 期。其中前 813 期开发，后 487 期只作检验。2025 年 9 月 5 日 HYPE 入篮，前后分别为 982 和 318 期。各段仅重置评价高水位。原生合约重叠 94 期另列。所有结果均为已见历史。')
    note('固定 75,000 U 模拟执行，净收益按日复合。年化表示净值指数增长，实收损益单列。主／压成本依次计入手续费、资金费、调拨和借贷成本。原倍率 1.075，日历回撤含周末，Calmar 使用共同收盘回撤。相对终值按同期净值倍数之比减一计算。')
    note('纽约共同收盘及 UTC 20 点加密时钟保持原样。分钟只负责计价、模拟成交和风险核验。加密逐分钟盯市，每条常规路径复核 2,723,100 分钟。半导体和第三仓按日结算损益、按承诺计入压力，不覆盖三仓同步盘中跳空的全部风险。')
    head('一　原倍率收益、回撤和尾部损失')
    def row(k,mode,ph):
        q=pick(main,key=k,phase=ph,mode=mode,ref=B)
        return [name(k),*pair(q,[('cagr','.3%'),('dd','.3%'),('n20','.0f'),('d20','.0f'),('calmar','.3f')]),low(q),two(q,'relative','+.3%')]
    for ph in periods:
        tbl([periods[ph]+' · 原倍率','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'raw',ph)for k in subjects])
    tbl(['主窗原倍率','净值倍数','夏普','索提诺','10% 次数','15% 次数','最长回撤天数','最差日','尾部 5% 均损','上涨捕获','平均名义','年换手'],[[name(k),*pair(main,[('multiple',',.1f'),('sharpe','.3f'),('sortino','.3f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('gross','.2%'),('turn','.2f')],key=k,ref=B,phase='actual',mode='raw')]for k in subjects])
    tbl(['主窗原倍率','成交率','减仓成交率','费用 U','资金费 U','调拨费 U','第三仓预留','第三仓占用','旧仓未退日'],[[name(k),*pair(ev('execution'),[('fill','.2%'),('sell','.2%'),('costs',',.0f'),('fund','+,.0f'),('transfer',',.0f'),('meanReserve','.2%'),('hold','.2%'),('oldDays','.0f')],key=k,ref=B,mode='raw',phase='actual')]for k in subjects])
    head('二　先确认首步，再谈第二次')
    note('沿用 WX02 双核等权对数市场指数，指数价格高于 21 期均线、快线不高于 63 期慢线时进入修复。价格高于快线且快线高于慢线为扩张。下一状态仅作事后检验。每个阶段按已完成收盘决定下一期间动作。')
    note('MS266P 在修复期只给当前合格目标最多 1.25 个账户名义百分点。每天相对母版当期原申请重新计算，不累加。原仓位仍由正式规则决定。额外额度仅用于原方向，按两核心可用额度比例分配，先核对未平、反向、在途和第三仓义务。新增的审批压力上限为 85%。')
    note('MS267C 只在同一段修复持续且能确认首步已经实际净增后允许追加。以此前价格计算，逐腿扣除原生需求与同向旧库存的较大者，受最终批准数量与实际库存约束，旧仓净减先抵首步。价格上涨不增加凭据。第二档最多为已确认额与 1.25 点的较小值乘确认强度。原有保护仍可限制成交。')
    note('确认强度取两项乘积的平方根，再乘不高于 1 的成交量系数。第一项是入段以来正对数净涨幅占全部绝对变动的比例，第二项是近 5 个完成共同期上行与下行收益平方差的正部占总平方和比例。成交量系数用当时合格成分币的成交额对各自此前 21 日均值之比的中位数。BTC 单列。')
    note('MS267M 保留同样的首步证据要求，第二档改用开发期 112 个可观察后续日确认强度均值 44.56%。这是强度近似对照。审批余额、旧仓和价格变化导致最终名义金额仍有差异。')
    note('MS268F 只把紧邻扩张前一天已批准第二档的额外敞口继续保留。最多 5 期，按 100%、80%、60%、40%、20% 乘自修复起点以来涨幅留存比例，且不超过前一期。MS269L 只用价格推进效率做第二档和延续判断，删去上下行能量、成分币量能和峰值留存的独立判断。')
    pairs=table(integrated,'pairs')
    for ph in ('actual','dual','post','late'):
        tbl([periods[ph],'对照','年化差','日历回撤差','Calmar 差','相对终值','加密差 U','半导体差 U','第三仓差 U','净现金差 U'],[[name(r),name(g),*pair(pairs,[('dYear','+.4%'),('dDD','+.4%'),('dCM','+.4f'),('relative','+.4%'),('crypto','+,.2f'),('semi','+,.2f'),('third','+,.2f'),('cash','+,.2f')],key=r,ref=g,mode='raw',phase=ph)]for r,g in [(T,B),(M,T),(F,T),(F,M),(H,F),(K,H),(F,G)]])
    head('三　能否识别启动，以及二档真的加仓了吗')
    note('28 次修复有 9 次直接转为扩张，其余 19 次随后转弱或收缩。该分类只检验相邻状态，不说明此后必然上涨。第二个和第三个收盘仅比较仍在修复的相同风险集，样本有重叠。双侧 Fisher 检验为描述性参考，未校正多重试验。')
    detects=table(auditC,'detection')
    tbl(['共同收盘','条件','满足后转扩张','不满足后转扩张','双侧 p'],[[q['step'],'强度为正' if q['filter']=='signal'else'二档获准',q['yesExpand']+'/'+q['yes'],q['noExpand']+'/'+q['no'],format(float(q['p']),'.4f')] for q in pick(detects,cost='main',mode='raw')])
    cov=table(integrated,'coverage');ex=table(attribution,'summary')
    for ph in ('actual','dual','post'):
        tbl([periods[ph],'首步获准期','二档许可期','覆盖修复段','净新增期','净新增段','许可累计 U','确认净增 U','旧仓覆盖 U','余量 U'],[[name(k),*pair(cov,[(v,'.0f')for v in ('pilot','second','episodes','received','filledCount')],key=k,mode='raw',phase=ph),*pair(ex,[(v,',.1f')for v in ('budget','new','kept','unconfirmed')],key=k,phase=ph)]for k in (M,F,H,K)])
    note('名义许可累计为各日额外额度之和，可能连续覆盖同一存量，不能当作交易量。二档确认净增按下一收盘同向持量，以前收盘价折算，超过原生、首步及旧仓的部分再受审批限制。半导体是日结持仓代理。旧仓覆盖指二档有已持数量覆盖，是否少卖须配对首步版逐腿核对。')
    note('入篮后确认版的 3 次二档许可没有可确认的净新增。2026-04-08 主成本下 SOXS 空头起始均为 22,322.88 U，首步版减至约 20,839 U，确认版减至约 21,145 U。增量来自少平约 306 U。入篮后相对首步版的净现金增益约 18.9／18.6 U，来自半导体仓。')
    out0=table(integrated,'outcome')
    tbl(['相对首步版','追加期数','实际期间数','净现金差 U','对数贡献'],[[label0,*pair(out0,[('days','.0f'),('n','.0f'),('cash','+,.2f'),('netLog','+.5%')],mode='raw',key=F,phase='actual',group=tag)]for tag,label0 in [('expand','后来扩张'),('other','未直接扩张'),('outside','修复期外')]])
    events0=table(attribution,'episodes')
    def eventCash(c,q):
        v=one(events0,cost=c,episode=q['episode'])
        return format(float(v['cash']),'+,.2f') if v['cash']else'无介入'
    tbl(['逐次撤回','起点','结束','随后','主成本覆盖','二档凭据 U','撤回前减撤回后 U','撤回后对首步终值'],[[q['episode'],q['first'],q['end'],'扩张'if q['expand']=='1'else'未转扩张',q['style'],two(events0,'new',',.2f',episode=q['episode']),'／'.join(eventCash(c,q)for c in costs),two(events0,'netWithout','+.4%',episode=q['episode'])]for q in pick(events0,cost='main')if q['delta']or one(events0,cost='stress',episode=q['episode'])['delta']])
    note('单次撤回只在该段把 MS267C 切回 MS266P，随后的库存、授权、损益继续重算到主窗末日。每项影响含后续反馈，不能相加。这里的贡献与修复阶段内直接损益不同。')
    br=table(bridgeC,'bridge')
    tbl(['事后首档延续','覆盖段数','保留期数','比较基准','相对终值','Calmar 差'],[[periods[ph],*pair(br,[('episodes','.0f'),('steps','.0f')],mode='raw',phase=ph),'MS267C',*pair(br,[('relative','+.4%'),('excessCM','+.4f')],mode='raw',phase=ph)]for ph in ('actual','dual','post')])
    note('MS268F 在正常回放没有一次延续。其路径与确认版相同，不能重复计票。看到零覆盖后另做 MS268B，允许仅延续前一日有许可的首步，保持原衰减与同一倍率。仅做事后诊断，计入试验家族，不参评。11-bridge 的压力峰值字段与净值高点日期重名，中断后仅改字段并复跑，全部保存数组逐值一致。')
    tbl(['精简检验','参照','净年化差','日历回撤差','Calmar 差','通过保留线'],[['MS269L',name(g),*pair(p,[('dYear','+.3%'),('dDD','+.3%'),('dCM','+.4f')]),'／'.join('是'if one(p,cost=c)['preserved']=='True'else'否'for c in costs)]for g in dict.fromkeys(['268F',leaders[0]])for p in [pick(table(integrated,'pairs'),ref=g,key='269L',phase='actual',mode='raw')]])
    note('精简要求相对完整延续版和开发优选两档年化下降不超过 0.5 点、回撤加深不超过 0.1 点、Calmar 保留至少 99.5%。这一门槛衡量删减代价，不是对正式版的晋升凭据。')
    head('四　锁定倍率后检验有 HYPE 阶段')
    note('仅用前 813 期按主压成本各自匹配正式版的收益年化波动。每次只改变加密倍率，半导体保持 1.075，重新执行完整三仓账本。最大相对误差 0.5%。后 487 期不改参数。')
    tbl(['开发期','加密倍率','正式波动','原波动','匹配后波动','相对误差','原年化','原回撤'],[[name(k),*pair(stats,[('scale','.5f'),('goal','.3%'),('raw_vol','.3%'),('risk_vol','.3%'),('gap','+.3%'),('raw_cagr','.2%'),('raw_dd','.2%')],key=k)]for k in subjects])
    for ph in ('actual','dual','post','late','native94'):
        tbl([periods[ph]+' · 等风险','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'risk',ph)for k in subjects])
    tbl(['有 HYPE','倍率','终值差','共同 Calmar 差','日历回撤差','主成本','压力成本'],[[name(k),'原倍率'if mode=='raw'else'等风险',*pair(hit,[('relative','+.3%'),('cm_delta','+.4f'),('dd_delta','+.10%')],key=k,mode=mode),*[one(hit,key=k,mode=mode,cost=c)['reasons']or'通过'for c in costs]]for k in variants for mode in modes])
    note('末两列列出未达到正式版的指标。后段仅能否决，不能凭后段表现替换开发期选择。等名义与同预留仅作归因，详见 allocation.csv。')
    note('五条常规路径的开发期波动误差均在 0.24% 停止范围内，等风险校准保留 1.075。原与等风险两套数值相同，不能作为两份独立证据。MS254C 例外，按其历史匹配倍率重放。')
    note('入篮后峰谷都是 2025-10-08 至 10-11。五项的净值和共同 Calmar 均高于正式版，日历最大回撤在未取整精度略深，差距小于 0.00000004 个百分点。该区间确认追加版无新木火动作，仍有极微小目标和持仓路径差。严格按大于零否决，未用舍入放宽门槛。即使忽略这项差距，主窗回撤与 Calmar 和事件集中仍未过关。')
    head('五　执行顺序和极端压力')
    scenes0=table(pressC,'scenarios');union=table(pressC,'union')
    note('模型压力 100% 发出预警，200% 是本次研究否决线。两者均不能解释为实际强平概率。八种执行环境分别核对 1.3 倍冲击及 1.5 倍固定压力。对照在相同输入、相同倍率下复用核验过的历史路径。')
    for mode in modes:
        tbl(['原倍率' if mode=='raw' else '等风险','综合峰值','固定峰值','综合预警天','超过上限天','延迟年化','延迟回撤','延迟对正式终值'],[[name(k),two(union,'peak','.2%',key=k,mode=mode,phase='actual',type='pressure'),two(union,'peak','.2%',key=k,mode=mode,phase='actual',type='heavy'),*pair(union,[('alerts','.0f'),('over','.0f')],key=k,mode=mode,phase='actual',type='pressure'),*pair(scenes0,[('cagr','.2%'),('dd','.2%'),('relative','+.2%')],key=k,mode=mode,case='single',phase='actual')]for k in subjects])
    tbl(['原倍率对同环境正式版',*['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']],[[name(k),*[two(scenes0,'relative','+.2%',key=k,mode='raw',case=sc,phase='actual')for sc in scenes]]for k in variants])
    direct=table(auditC,'direct')
    tbl(['确认追加相对同环境','常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢'],[[name(g),*[two(direct,'relative','+.4%',ref=g,mode='raw',case=sc,phase='actual')for sc in scenes]]for g in (T,M)])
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
    note('步长邻档 0.8 和 1.2 只调整首步与第二档额度。原倍率按同成本与正式的对数终值差挑选正贡献段切回，完整账户时序重演。滚动 504 期及扩展训练均隔离 21 期，每 126 期和正式二选一，比较后 487 期。')
    pb=table(familyC,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('累计 1,605 项，含前序 1,569 项、上轮 20 条固定干预、本轮 5 条路径、10 条邻档及事后延续诊断。按各段双成本收益路径去重做 PBO，DSR 计 1,611 次含原六次中断。')
    tbl(['阶段内配平','区块长度','2.5%','中位','97.5%','两档均正','原倍率修正 DSR'],[[name(k),n,*pair(w,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(w[0]['both']),'.2%'),two(table(auditC,'dsr'),'adjusted','.2%',phase='actual',key=k)]for k in variants for n in (63,126)for w in [pick(ev('sample'),key=k,mode='risk',phase='actual',ref=B,width=n)]])
    parentRows=table(parentC,'checks')
    def off(k,ref,tag):
        rows=pick(parentRows,key=k,ref=ref,phase='actual',case=tag)
        return two(rows,'relative','+.2%') if len(rows)==2 else '正段不足'
    tbl(['追加规则','切回参照','主选撤一','主选撤三','压选撤一','压选撤三'],[[name(F),name(g),*[off(F,g,tag)for tag in ('main1','main3','stress1','stress3')]]for g in (T,M)])
    note('切回母版时仍用本次连续运行的实持、在途、压力与额度，未从母版复制库存。列出相对该母版的终值差，主选与压选表示按哪一档成本选出撤销区间。')
    head('七　判定与复核')
    note('原倍率双成本年化至少各增 20 个百分点或日历回撤至少各减 5 个百分点为实质改善线。有 HYPE 阶段须四格全部达标。稳健性检查还保留收益、回撤、事件集中和时序等门槛。缺证不视为通过。')
    tbl(['版本','通过项','未过项','不足项','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(auditC,'verdict')])
    note('关闭新增额度后，双成本正式版净值、日历、仓位、在途订单和分钟压力均按原精度复现。另核对币种置换、空篮、时间前缀以及部分成交和反向情形。')
    note('独立前瞻不计作否决或已通过。本文仅报告已见历史模拟，未修改正式登记、仓位检阅或执行。')
    nextStep='停止扩大第二档。若继续研究，优先检查首步确认后是实际加仓、少减仓还是仍未兑现，分开检验失败修复时暂停新增的成本。保留 MS254C 独立研究对照，不按后段重新挑选模型。'
    note(nextStep)
    xtra={r['version']:r['source']for r in read(parentC/'protocol.json')['parameters']['detail']['settings']}
    tbl(['方案','版本'],[[k,v]for k,v in (ids|extra).items()]+[['268B',bridgeID]]+[[v,k]for k,v in xtra.items()])
    data={m:{c:{k:book(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS269.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS269-woodfire@0.1.0',goal='验证修复识别和第二次加仓相对首步与机械追加是否有独立价值',official=ids[B],reference=ids[G],ceiling=limit200,warning=alarm,versions=ids,leaders=leaders,targets={c:targetVol(c)for c in costs},review=audit0,postHoc=bridgeID,orders=False,promoted=False,history='已见历史',failed=['11-bridge'],findings=summary,next=nextStep,seals=seals))
    z.write_frozen(cat/'MS269.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS269.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_muo_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()
