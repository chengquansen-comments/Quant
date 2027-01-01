"""Four-round MS245–248 study. Frozen, user-prioritised raw net returns and drawdowns."""
from .z8_muj_audit import *
from .z8_muj_bridge import bridgeC
from .z8_muj_episode import at
from .z8_muj_scale import attribution
from .z8_muj_inventory import detailC
from .z8_muj_sales import salesC
from .z8_muj_buys import buysC
from .z8_muj_resume import extraC

from .z8_muj_view import dashboard
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[coverageC,planC,parityC,*stages,fitC,metricsC,pressC,integrated,testsC,familyC,auditC,attrC,bridgeC,parentC,at,attribution,detailC,salesC,buysC,extraC]
    assert all(sealed(q)for q in roots)
    doc=['# MS245–248 · 继续加仓、暂停加仓与主动减仓'];web=[]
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
    note('保留正式 MS185EM 和两份独立研究母版。开发期锁定 MS247J 和精简对照 MS248L。原倍率下，MS247J 的主窗两档较低 Calmar 为 18.272，MS246S 为 18.271。前者入篮后主成本 Calmar 低于正式，后者原倍率入篮两档均达标。不能按后段重选代表。')
    note('五个比较项在有 HYPE 段等风险终值及 Calmar 均落后正式。减少主动卖出降低了错过反弹的绝对金额，提前恢复部分买入的收益则集中在少数时点。新增许可都未通过晋升条件。')
    note('固定 75,000 U 执行，净指数按日复合。2021-05-03 至 2026-12-10，前 109 个代理收益期按正式路径过渡，2021-10-06 交接共同收盘归一，从下一期计主窗 1,300 期。有 HYPE 段起点为 2025-09-05。各段重置评价高水位，库存、资金和在途连续。保留 BTC 轮换，不增加独立 BTC 名义。')
    note('左为主成本，右为压力成本。1.075 原倍率的净年化和含周末的日历最大回撤优先。Calmar 分母是共同收盘回撤，较低值取两档较小者。终值差是该区间的净值倍数之比减一，不是年化。日线确定交易意图，UTC 20 点与纽约共同收盘沿用原时钟，分钟只用于执行和压力。')
    head('一　原倍率收益、回撤和尾部损失')
    def row(k,mode,ph):
        q=pick(main,key=k,phase=ph,mode=mode,ref=B)
        return [name(k),*pair(q,[('cagr','.2%'),('dd','.3%'),('n20','.0f'),('d20','.0f'),('calmar','.3f')]),low(q),two(q,'relative','+.3%')]
    for ph in periods:
        tbl([periods[ph]+' · 原倍率','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'raw',ph)for k in subjects])
    for ph in ('actual','dual','post'):
        tbl(['对母版 · '+periods[ph],'母版','年化差（百分点）','回撤差（百分点）','终值差','Calmar 差'],[[name(k),name(g),*['／'.join(format(100*(float(v[col])-float(v[ref])),'+.3f') for v in q)for col,ref in [('cagr','refYear'),('dd','refDD')]],*pair(q,[('relative','+.3%'),('excessCM','+.3f')])]for k in variants for g in [T,G] for q in [pick(main,key=k,ref=g,phase=ph,mode='raw')]])
    tbl(['主窗原倍率','净值倍数','夏普','索提诺','10% 次数','15% 次数','最长回撤天数','最差日','尾部 5% 均损','上涨捕获','平均名义','年换手'],[[name(k),*pair(main,[('multiple',',.1f'),('sharpe','.3f'),('sortino','.3f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('gross','.2%'),('turn','.2f')],key=k,ref=B,phase='actual',mode='raw')]for k in subjects])
    tbl(['主窗原倍率','成交率','减仓成交率','费用 U','资金费 U','调拨费 U','第三仓预留','第三仓占用','旧仓未退日'],[[name(k),*pair(ev('execution'),[('fill','.2%'),('sell','.2%'),('costs',',.0f'),('fund','+,.0f'),('transfer',',.0f'),('meanReserve','.2%'),('hold','.2%'),('oldDays','.0f')],key=k,ref=B,mode='raw',phase='actual')]for k in subjects])
    head('二　三轮优化与一轮精简')
    note('以 MS234A 的日级意图、仓位资格与风险审批为上限 U，MS242F 按当前账本持仓、浮盈回吐和趋势转弱得到的保护目标为 F，当前已持为 H。每个获准成分币用同一公式独立计算。原始 BTC 轮换、半导体和第三仓规则不变。最终只发一份模拟目标，带着库存和在途连续结算。')
    support0=table(coverageC,'support')
    tbl(['覆盖条件','满足期','不满足期','分段数','有 HYPE 满足期'],[[label,*[two(support0,'n','.0f',condition=tag,side=i)for i in [1,0]],two(support0,'clusters','.0f',condition=tag,side=1),two(support0,'post','.0f',condition=tag,side=1)] for tag,label in [('buy','保护涉及暂停买入'),('sell','保护涉及追加卖出'),('turn','暂停日价格回升'),('fast','暂停日5日方向正'),('strong','暂停日两项皆正'),('weak','额外卖出日5日方向负'),('persist','5日连续两期负'),('break','5日和20日同负'),('any','符合任一卖出确认'),('both','符合两项卖出确认'),('switch','从买入方向跨到卖出')]])
    note('预检只复核 MS242F 已见路径。样本单位是任一成员满足条件的共同决策日。同日可有其他成员处于相反状态，故两侧不能直接相加。相邻满足日相距超过 21 期计新段。')
    note('第一轮 MS245P 复用旧暂停对照，只把买入限制到 P=max(F,min(H,U))。MS245R 在该目标上提前放行，以下两项各解锁被暂停买量的一半。当期收盘价格高于上一共同收盘且此前有同向持仓是一项，5 日效率为正是另一项。只恢复当前仍允许的部分。')
    note('第二轮 MS246S 保留原暂停要求。只有 U 不高于 H、5 日方向已负，才允许动用 P−F 的额外卖量。此前一决策 5 日方向已负、当前 20 日方向为负各确认一半。原先就该卖出的数量照常执行，不在原计划买入时直接反手卖出。')
    note('第三轮 MS247J 将独立恢复和额外卖出两项联合。每个币同日两种额外授权互斥。恢复加仓和追加卖出分别按总资金限速，首次最多 2.5 个百分点，连续同向最多再加 5 点，金额不足时按当期新增需求同比分摊。状态变化时不沿用未获得的许可。')
    note('第四轮 MS248L 在额外许可层只保留 5 日带方向推进效率。正值按强度恢复，负值按绝对强度放行额外卖出，删去前次方向记忆、额外 20 日确认与价格回升判断。母版原有保护不删。效率为对数净变化除以绝对对数变化总量，取已完成日线。')
    note('MS245P 是 Z8.MS244-242F-pause@0.1.0 的比较标签。按原倍率重放，两成本的共同与日历净值、目标、分仓损益和换手均复现上轮。因此不作为独立新增路径重复投票。')
    totals=table(attrC,'totals');cash=table(attrC,'cash');pairs=table(integrated,'pairs');eff=table(integrated,'effect');cross=table(integrated,'cross')
    tbl(['主窗原倍率','保护前超基础期','保护前低于基础期','保护前平均申请','成分币平均持有','四币手续费 U','资金费 U'],[[name(k),*pair(totals,[('plus','.0f'),('minus','.0f'),('avgGross','.2%'),('actual','.2%'),('fees',',.0f'),('funding','+,.0f')],key=k,phase='actual')]for k in variants])
    tbl(['主窗原倍率','收紧期','分段数','提前恢复期','需多卖旧仓期','限制新增期','平均少批额占本金','最大少批额占本金','审批变化期','对母版净差 U'],[[name(k),*pair(eff,[('cutDays','.0f'),('clusters','.0f'),('resumed','.0f'),('forced','.0f'),('paused','.0f'),('avgCut','.3%'),('peakCut','.3%'),('changed','.0f'),('net','+,.1f')],mode='raw',key=k,phase='actual')]for k in [T,*variants]])
    for ph in ('actual','post'):
        tbl([periods[ph]+' · 对 MS242F','BTC 差 U','ETH 差 U','SOL 差 U','HYPE 差 U','半导体差 U','第三仓差 U','净差 U'],[[name(k),*pair(cash,[(v,'+,.0f')for v in ('btc','eth','sol','hype','semi','third','net')],ref=T,phase=ph,key=k)]for k in variants])
    note('四币按逐笔成交和逐分钟资金费、持有数量重建，每日与加密净额核对。BTC 申请未改变，最终净额可因组合资金审批而变化。金额按固定执行规模累计，不能直接相加到指数收益。')
    tbl(['对 MS234A 原倍率','只暂停','暂停与恢复','暂停与卖出','双许可','交互差','精简'],[[periods[ph],*pair(cross,[(u,'+.3%')for u in ('pause','resume','sell','joint','interaction','lean')],mode='raw',phase=ph)]for ph in ['actual','dual','post','late','native94']])
    note('表中为相对对数增长，交互差为 MS247J 减 MS245R 减 MS246S 再加 MS245P。各路径独立记账，差额包括后续成交、资金和持仓变化。实际净减量先扣除没有保护时的原本应卖额。最后一期没有下一次决策快照，不作成交率判断。')
    ex0=table(integrated,'exits');vw=table(salesC,'windows')
    tbl(['原倍率额外保护','有净减期','额外应卖名义 U','净减覆盖名义 U','金额覆盖率'],[[name(k),*pair(ex0,[('coveredDays','.0f'),('requests',',.0f'),('netSold',',.0f'),('coverage','.2%')],mode='raw',phase='actual',key=k,asset='all',horizon=1)]for k in [T,*variants]])
    for n in [1,5]:
        tbl(['至第 '+str(n)+' 个共同收盘','卖出样本','覆盖比例','分配卖出额 U','避开跌幅 U','错失涨幅 U','卖出手续费 U','净价差 U','扣费正比率'],[[name(k),*pair(vw,[('n','.0f'),('scope','.2%'),('proceeds',',.0f'),('saved',',.0f'),('missed',',.0f'),('fee',',.0f'),('net','+,.0f'),('win','.2%')],key=k,phase='actual',horizon=n)]for k in [T,*variants]])
    note('只用本期间同币没有买入成交的单向卖出，按回放成交均价比例分摊额外覆盖数量。未来价格只作计价。净价差为卖出所得减以后收盘同量市值及本次手续费。持有期间可能另行买卖，五期会重叠，不代表实际账户收益，也不是逐笔委托成交率。')
    totalBuy=table(buysC,'windows')
    for n in [1,5]:
        tbl(['恢复买入至第 '+str(n)+' 期','有效单向样本','额外许可 U','净买入覆盖 U','覆盖率','上涨收益 U','下跌损失 U','扣费净价差 U','扣费正比率'],[[name(k),*pair(totalBuy,[('n','.0f'),('asked',',.0f'),('received',',.0f'),('coverage','.2%'),('up',',.0f'),('down',',.0f'),('net','+,.0f'),('wins','.2%')],key=k,phase='actual',horizon=n)]for k in ['245R','247J','248L']])
    note('提前买入按下一收盘净增超过暂停版原本应买的部分估算，最多归到本期额外许可。单向买入成交均价用于后续计价。卖出或买入样本为零时，无对应比例。两个方向未来价格都不参与择时。')
    tbl(['原倍率主窗','参照','年化差','回撤差','Calmar 差','年换手差','双成本保留判据'],[[name(v['key']),name(v['ref']),*pair(q,[('dYear','+.3%'),('dDD','+.3%'),('dCM','+.3f'),('turn','+.2f')]),'通过' if all(r['preserved']=='True'for r in q)else'未过']for v in pick(pairs,cost='main',phase='actual',mode='raw')for q in [pick(pairs,key=v['key'],ref=v['ref'],phase='actual',mode='raw')]])
    note('MS248L 对 MS247J 的原倍率年化低 0.96／0.54 个百分点，日历回撤约少 0.02 点。两档年化损失均超过精简容差。')
    note('精简保留要求两档年化降幅不超过 0.5 个百分点、回撤加深不超过 0.1 个百分点、Calmar 至少保留 99.5%。表中对所有配对统一展示，精简版对照联合版 MS247J，本轮它也是训练锁定代表。')
    head('三　固定正式风险目标和有 HYPE 四项验收')
    tbl(['版本','原倍率训练波动','配平加密基础倍率','配平训练波动','相对正式误差','有 HYPE 波动'],[[name(k),*pair(stats,[('raw_vol','.3%'),('scale','.5f'),('risk_vol','.3%'),('gap','+.3%')],key=k),two(main,'vol','.2%',key=k,phase='post',mode='risk',ref=B)]for k in subjects])
    note('正式版倍率固定 1.075，原开发期 813 个共同收益的样本波动率按 252 年化。主压两档目标分别为 63.587% 与 63.854%。各候选及两份母版只用开发期调整加密基础倍率，半导体锁在 1.075，区间 0.80 至 1.25，至多六次，绝对相对误差须在 0.5% 内。保持完整资金流与交易限制，不按后段反向调节。低波动对照允许向上配平。')
    for ph in ['actual','dual','post','late','native94']:
        tbl([periods[ph]+' · 固定等风险','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'risk',ph)for k in subjects])
    tbl(['有 HYPE 四格','倍率','相对终值','Calmar 差','回撤差','未达项'],[[name(k),tag,*pair(hit,[('relative','+.3%'),('cm_delta','+.3f'),('dd_delta','+.3%')],key=k,mode=mode),'／'.join(one(hit,cost=c,mode=mode,key=k)['reasons']or'通过'for c in costs)]for k in variants for mode,tag in [('raw','原'),('risk','配平')]])
    tbl(['去代理主窗 · 原倍率','同预留终值差','等名义终值差','名义残差'],[[name(k),*pair(ev('allocation'),[('sameReserve','+.3%'),('equalNom','+.3%'),('nomResidual','.2e')],key=k,ref=B,phase='actual',mode='raw')]for k in variants])
    note('同预留和等名义只作归因。使用候选可用核心金额重标正式核心净损益，等名义则按各仓平均持有量重标。均不替代正式波动匹配。')
    peaks=table(integrated,'peaks');legs=table(at,'legs')
    tbl(['入篮后原倍率','主成本共同高点','主成本共同低点','共同最大回撤','日历最大回撤','共同 Calmar'],[[name(k),one(peaks,key=k,mode='raw',phase='post',cost='main')['high'],one(peaks,key=k,mode='raw',phase='post',cost='main')['trough'],*pair(peaks,[('commonDD','.3%'),('calendarDD','.3%'),('calmar','.3f')],key=k,mode='raw',phase='post')]for k in subjects])
    tbl(['5月11日至18日对正式','BTC','ETH','SOL','HYPE','半导体','第三仓','对数差合计'],[[name(k),*pair(legs,[(key,'+.3%')for key in ('btc','eth','sol','hype','semi','third','log')],phase='may',key=k,ref=B)]for k in subjects])
    note('2026-05-11 至 05-18 是前轮确定的共同回撤区间。主成本下 MS247J 的共同收盘回撤为 18.72%，MS246S 为 18.56%。相对 MS242F 的 SOL 对数差分别约为 −0.181% 和 +0.001%。当期差额也包含更早仓位和成交反馈。')
    head('有 HYPE 段的资金与回报差异')
    note('下表按各仓日收益差分摊当天相对对数增长。三仓对数差相加再取指数减一，得到终值差。分仓贡献包含后续重定目标与实际库存的反馈。')
    bridge=table(bridgeC,'attribution')
    for k in variants:
        for m0,label in [('raw','原倍率'),('risk','配平')]:
            v0=pick(bridge,key=k,ref=B,mode=m0,phase='post')
            tbl([name(k)+' '+label,'对正式终值','加密对数差','半导体对数差','第三仓对数差','第三仓平均占用差','净现金差 U'],[['全段' if q['block']=='period'else q['start']+' 至 '+q['end'],*pair(v0,[('relative','+.3%'),('crypto','+.3%'),('semi','+.3%'),('third','+.3%'),('thirdUse','+.3%'),('netU','+,.0f')],start=q['start'],end=q['end'])]for q in pick(v0,cost='main')])
    note('两种配平都用同一份正式开发波动。改变调节侧只属于实验对照，不改变原倍率的实际规则，也不能用入篮结果反推新倍率。')

    head('四　压力上限 200% 与成交顺序')
    pressure=table(pressC,'union');cases=table(pressC,'scenarios')
    note('开发期按压力上限与匹配误差、原倍率相对正式与双母版年化和回撤同时改善的格数、最差年化差、最差回撤改善和双成本较低 Calmar 锁定。全部八个版本均按八种环境复核，后段仅作检验。')
    for mode,tag in [('raw','原倍率'),('risk','配平')]:
        tbl([tag,'环境数','1.3 倍峰值','预警日','超限日','1.5 倍峰值','预警日','超限日'],[[name(k),8,*[two(pressure,c,fmt,type=t,mode=mode,phase='actual',key=k)for t in ['pressure','heavy']for c,fmt in [('peak','.3%'),('alerts','.0f'),('over','.0f')]]]for k in subjects])
    note('100% 及以上为资金占用预警，200% 为研究验收上限，超过才记超限。两者与冲击倍数不同。1.3 倍综合压力包括持仓、审批、在途、买入先成交等最严边界。1.5 倍采用固定执行本金。按相同日期取峰值后计数。压力只表示模型缺口，不代表真实强平概率。')
    sceneTitles=['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']
    for k in variants:
        tbl([name(k),'原倍率年化','原倍率回撤','原倍率对正式','配平对正式','配平 Calmar 差','原倍率1.3峰值'],[[title,*pair(cases,[('cagr','.2%'),('dd','.2%'),('relative','+.3%')],mode='raw',key=k,phase='actual',case=sc),*pair(cases,[('relative','+.3%'),('cmDelta','+.3f')],mode='risk',key=k,phase='actual',case=sc),two(cases,'peak','.3%',mode='raw',key=k,phase='actual',case=sc)]for sc,title in zip(scenes,sceneTitles)])
    head('旧库存与新买单如何影响压力峰值')
    inv=table(detailC,'inventory')
    tbl(['原倍率延迟一期','主成本区间起点','旧库存按峰值计价 U','新增买入按峰值计价 U','延后卖出计价 U','旧库存压力','新增买入影响','全部买入先成交','同期按实际模拟卖出'],[[name(k),one(inv,key=k,cost='main')['date'],*pair(inv,[('openingAtPeak',',.0f'),('buysAtPeak',',.0f'),('salesAtPeak',',.0f'),('preStress','.3%'),('addStress','+.3%'),('stress','.3%'),('withSales','.3%')],key=k)]for k in (G,T,'245R','246S','247J','248L')])
    note('单独重放各版延迟一期时的买入先成交峰值。统一使用该分钟价格、固定 75,000 U 分母、同一版半导体目标和第三仓义务。旧库存压力保留该区间开场加密数量，新增买入影响不提前扣掉计划卖出。右端为改用已成交数量的同分钟模拟。各列金额是标记名义，不是订单成交额。')
    head('五　窗口、贡献集中与反事实')
    def ratioWin(k,mode,width,tail):
        return '／'.join(r0['wins']+'/'+r0['n'] for c in costs for r0 in [one(win,key=k,cost=c,mode=mode,ref=B,phase='actual',width=width,tail=tail)])
    for mode,label in [('raw','原倍率'),('risk','配平')]:
        tbl([label,'126首端','126末端','252首端','252末端','正段','负段','有效正段','最大占比','前三占比'],[[name(k),*[ratioWin(k,mode,n,t)for n in (126,252)for t in (0,1)],*pair(conc,[('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%')],key=k,ref=B,phase='actual',mode=mode,group='events')]for k in variants])
    note('胜负按共同收盘 Calmar。每个成本与对齐分别至少胜 60%。相对净值对数正贡献最大的单段与前三段上限分别 30% 与 60%。不足五段记证据不足。固定63期分组、年度归因另见明细表。')
    def result(k,case):
        t=pick(test,key=k,case=case,phase='late'if case in ('expand','roll')else'actual')
        return two(t,'relative','+.2%')if len(t)==2 else '不足'
    tbl(['原倍率对正式','强度0.8','强度1.2','主选撤一','主选撤三','压选撤三','滚动重选','扩展重选'],[[name(k),*[result(k,t)for t in ('low','high','remove1-main','remove3-main','remove3-stress','roll','expand')]]for k in variants])
    note('邻档只扰动回吐保护强度，原倍率、原始趋势判断和买卖时钟保持不变。各成本独立选原倍率下最有利区段，切回正式申请并从头重走账户。缺少足够正贡献段时不强行撤销。滚动 504 期和扩展训练隔离 21 期，每 126 期与正式二选一，平局选正式，列出后 487 期累计终值差。')
    pb=table(familyC,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('旧家族 1,511 项已包含暂停路径。复核 MS245P 后以原历史记录计一次，新增四条及十条邻档共 1,525 条，DSR 另计此前六次中断。')
    tbl(['阶段内配平','区块长度','2.5%','中位','97.5%','两档均正','原倍率修正 DSR'],[[name(k),n,*pair(w,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(w[0]['both']),'.2%'),two(table(auditC,'dsr'),'adjusted','.2%',phase='actual',key=k)]for k in variants for n in (63,126)for w in [pick(ev('sample'),key=k,mode='risk',phase='actual',ref=B,width=n)]])
    note('同位置同步循环抽块 5,000 次。两档均正为既有主窗相对终值的重抽样比例，不是前瞻获利概率。')
    head('对母版的增量和收益集中')
    withdraw=table(parentC,'checks');coins=table(integrated,'contribution');dec=table(attribution,'decomposition')
    for base0 in (G,T):
        def removed(k,tag):
            rr=pick(withdraw,key=k,case=tag,phase='actual',ref=base0)
            return two(rr,'relative','+.3%')if len(rr)==2 else '不足'
        tbl(['切回 '+name(base0),'主选最大','压选最大','主选前三','压选前三'],[[name(k),*[removed(k,q)for q in ('main1','stress1','main3','stress3')]]for k in variants])
    note('按对不同母版最有利的正贡献区间独立选择。相同组合连续重演，原始库存和未成交义务不中断。正贡献不足三段不虚构撤回结果。')
    for base in (T,B):
        tbl(['原倍率对 '+name(base),'首位币主／压','占四币正增量','占比平方和','最大分腿占全部正增量','扣最大币后净差 U'],[[name(k),'／'.join(one(q,cost=c)['largest']or'不足'for c in costs),*pair(q,[('coinTop','.2%'),('coinHHI','.3f'),('legTop','.2%'),('omitted','+,.0f')])]for k in [G,*variants]for q in [pick(coins,ref=base,key=k,phase='actual')]])
    note('按两档成本各自的累计净现金差分解，负贡献不计入正贡献分母。扣最大币仅做静态归因，其他仓不重算。若相对对照的净现金为负，首位币占比只描述局部正增量，不代表总体受益。分腿集中度和时间段集中度单独判断。')
    head('配平效果来自哪里')
    for ph in ('actual','dual','post'):
        tbl([periods[ph],'母版加密倍率','本版加密倍率','同倍率对母版','重新配平影响','配平总增量','同倍率Calmar差','配平总Calmar差'],[[name(k),*pair(dec,[('fixed','.5f'),('own','.5f'),('control','+.3%'),('rescale','+.3%'),('net','+.3%'),('controlCM','+.4f'),('netCM','+.4f')],key=k,phase=ph)]for k in variants])
    note('事后把所有候选都按 MS234A 训练期锁定的倍率再走一次三仓，区分机制差和倍率变化。终值差按倍数连乘，Calmar 差按差值相加。此处仅作解释，不用于重选参数或替代正式等风险验收。')


    head('提前恢复买入是否依赖少数反弹')
    sub=table(extraC,'checks');ev0=table(extraC,'episodes')
    note('观察到恢复买入贡献集中后追加的诊断。把 MS247J 五期可计价的净买入样本按两档日期并集，相隔不超过 21 期合并。按各成本净价差选择正贡献最大与前三个时段，只有这些日期区间从联合版切到 MS246S，保留原减仓规则，复算完整账本。不参与重选。')
    tbl(['决策起点','结束边界','主成本净价差 U','压力成本净价差 U'],[[s['first'],s['end'],format(float(s['net']),'+,.1f'),format(float(one(ev0,cost='stress',first=s['first'])['net']),'+,.1f')]for s in pick(ev0,cost='main')])
    tbl(['关闭提前恢复','对 MS246S 终值差','对 MS247J 终值差','对正式终值差'],[[tag,*[two(sub,'relative','+.3%',phase='actual',ref=ref0,case=tag)for ref0 in ('246S','247J',B)]]for tag in sorted(set(u['case']for u in sub))])


    head('六　验收和版本')
    note('原倍率年化和日历回撤均胜正式版仅是优先观察条件。实质改善要求两档年化各增至少 20 个百分点或回撤各减至少 5 个百分点。配平后收益、风险、入篮表现、滚动重选、集中度和其余审查另行保留。')
    tbl(['版本','通过项','未过项','不足项','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(auditC,'verdict')])
    note('联合与精简版保护强度归零后复现 MS234A 的净值、分钟压力和订单。合成输入核对空篮至五成员、顺序置换、成员增删、库存变化、清仓和未完成减仓。未上市的历史不填充。')
    note('固定波动标尺使旧版的配平收益与早期横向研究数字不同。独立前瞻不计分亦不作否决。所有结果均为历史模拟，未修改正式检阅、仓位、订单或真实资金。')
    parentIds={v['version']:ref0+' '+k+' '+tag for ref0,cfg in read(parentC/'protocol.json')['parameters']['detail']['cases'].items()for k,tags in cfg.items()for tag,v in tags.items()}
    tbl(['方案','版本'],[[k,v]for k,v in (ids|extra).items()]+[[v,k]for k,v in parentIds.items()]+[[k+' 同倍率',v]for k,v in read(attribution/'protocol.json')['parameters']['detail']['versions'].items()]+[[k,v['version']]for k,v in read(extraC/'protocol.json')['parameters']['detail']['cases'].items()])
    data={m:{c:{k:book(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS248.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS248-permit@0.1.0',goal='独立继续买、暂停、减仓许可，少错失反弹，原倍率及有HYPE底线',official=ids[B],ceiling=limit200,warning=alarm,versions=ids,leaders=leaders,targets={c:targetVol(c)for c in costs},review=audit0,orders=False,promoted=False,history='已见历史',next='保留两份母版，记录MS246S的减仓确认与只暂停对照。先解决等风险下双核心收益的缺口，不据少数恢复点调参。',seals=seals))
    z.write_frozen(cat/'MS248.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS248.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_muj_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()