"""Four-round MS249–252 study. Frozen, user-prioritised raw net returns and drawdowns."""
from .z8_muk_audit import *
from .z8_muk_bridge import bridgeC
from .z8_muk_episode import at
from .z8_muk_scale import attribution
from .z8_muk_inventory import detailC
from .z8_muk_isolate import isolate
from .z8_muk_flow import analysisC
expanded=home/'20-expanded'

from .z8_muk_view import dashboard
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[coverageC,planC,parityC,*stages,fitC,metricsC,pressC,integrated,testsC,familyC,auditC,attrC,bridgeC,parentC,at,attribution,detailC,isolate,analysisC,expanded]
    assert all(sealed(q)for q in roots)
    doc=['# MS249–252 · 加密风险额度向半导体转移与第三仓流动性'];web=[]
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
    note('保留正式 MS185EM 与研究母版 MS246S。开发段锁定 MS251B 和精简对照 MS252L。MS251B 原倍率年化最高，较 MS246S 增加 9.95／9.24 个百分点。最大回撤加深约 0.69／1.12 点，较低 Calmar 从 18.271 降到 17.789。')
    note('MS249R、MS251J、MS251B 在入篮后两种倍率、两档成本的终值及共同收盘 Calmar 都高于正式版，但原倍率日历回撤更深。MS250W、MS252L 的入篮段原倍率过线，等风险终值与 Calmar 落后。五项都未通过完整入篮验收。')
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
    note('MS246S 的加密规则、BTC 轮换、半导体原方向及第三仓选标资格保持不变。释放按成交后的风险变化估算，只能增加当日半导体的增强申请。资金仍归统一账户，硬性风险与原有分步审批继续约束实际目标。')
    support0=table(coverageC,'support')
    tbl(['覆盖条件','满足期','不满足期','分段数','有 HYPE 满足期'],[[label,*[two(support0,'n','.0f',condition=tag,side=i)for i in [1,0]],two(support0,'clusters','.0f',condition=tag,side=1),two(support0,'post','.0f',condition=tag,side=1)] for tag,label in [('gross','加密已确认减仓'),('net','扣掉同期所有加仓后仍净减'),('clean','净减且暂无新加密缺口'),('trend','半导体双周期为正'),('overlap','净减且半导体双正'),('both','双核均有未满足需求'),('park','双缺口与第三仓同在'),('entry','双缺口与第三仓新增'),('passive','双缺口与超缓冲预留'),('excess','双缺口且旧仓待退')]])
    note('预检按冻结母版 MS246S 的已核准数据计数。净减用上一个收盘价格折算，表中采用名义额，模型另按非线性分档冲击损失折算额度。相距超过 21 期计新观察段。双缺口且超过原有 2.5 点缓冲的闲置预留只有约三个日期，未围绕它们调阈值。')
    note('第一轮 MS249R。逐币先按上期已批准的减仓与当前实际净减少数量取小，以上期价格计量。按 1.3 倍冲击的压力差确认释放，再扣除 BTC 和成分币实际净买的消耗。五期内按先入先出扣减，不用计划卖单、仓位价格下跌或暂停买入创造信用。额度限制当期增强申请存量，不能逐日累加。加密重启与在途覆盖优先。')
    note('当半导体自身 21、63 期上游权益趋势都为正且有原方向时才申请。若组合压力已达 85%，不放行额外申请。其余按增量风险、已有义务、第三仓占用与原倍率上限取严。首次额外名义上限为账户 2.5 点，续步最多再加 5 点。计量申请后还有后续倍率、仓龄和执行限制。')
    note('第二轮 MS250W。在保留旧第三仓占用的情况下，用双核心申请分别扣去同向库存及在途，同时有缺口时取两倍较小者，先抵第三仓原计划净下降，再分步限制第三仓新增。第三轮 MS251J 联用两项。MS251B 在让位连续有效且仍有缺口时额外压低第三仓目标。未成交前按旧仓和新义务继续占用。')
    note('第四轮 MS252L。只认最近一个区间的净释放，删除五期队列与主动压低第三仓存量的机制。每期新增名义步长固定不超过 2.5 点，只有已持或暂停的需求不产生可调拨现金。')
    note('对照和候选均沿用先有持有资格、再核定风险与订单的顺序。半导体沿用组合内的已核准目标与原上游分腿收益结算，加密使用分钟成交和资金费，第三仓按原开盘及余量假设。未把历史模拟当作真实账户成交。')
    cash=table(attrC,'cash');pairs=table(integrated,'pairs');eff=table(integrated,'effect');cross=table(integrated,'cross');contest=table(integrated,'exits');grouped=table(analysisC,'groups');fees=table(analysisC,'cash')
    tbl(['主窗原倍率','净释放期','转移申请期','观察段','平均额外申请','平均半导体目标差','平均加密目标差','第三仓停加期','第三仓多减期','平均预留','平均实占'],[[name(k),*pair(eff,[('returnDays','.0f'),('asks','.0f'),('clusters','.0f'),('avgAsk','.3%'),('sector','+.3%'),('crNom','+.3%'),('paused','.0f'),('trimmed','.0f'),('bank','.3%'),('hold','.3%')],mode='raw',phase='actual',key=k)]for k in variants])
    note('申请额不等于最后批准的名义差。MS251B 主成本有 281 期提出额外申请，其中 258 期半导体目标大于母版。未提出新申请时，过去的授权、成交价格与资金路径也可能带来后续差异。')
    for ph in ('actual','post'):
        tbl([periods[ph]+' · 对 MS246S','BTC 差 U','ETH 差 U','SOL 差 U','HYPE 差 U','半导体差 U','第三仓差 U','净差 U'],[[name(k),*pair(cash,[(v,'+,.0f')for v in ('btc','eth','sol','hype','semi','third','net')],ref=G,phase=ph,key=k)]for k in variants])
    note('四币按逐笔成交和逐分钟资金费、持有数量重建，每日与加密净额核对。BTC 申请未改变，最终净额可因组合资金审批而变化。金额按固定执行规模累计，不能直接相加到指数收益。')
    tbl(['对 MS246S 原倍率','转移','仅流动性','联合','交互差','继续回收增量','主动回收版合计','精简'],[[periods[ph],*pair(cross,[(u,'+.3%')for u in ('transfer','liquidity','joint','interaction','recall','retire','lean')],mode='raw',phase=ph)]for ph in ['actual','dual','post','late','native94']])
    note('上表为相对母版的对数增长，交互差为联合减去两个单项，继续回收增量是 MS251B 减 MS251J。各项按本版重新模拟，包含资金与持仓延续。')
    head('固定母版需求，检查双核恢复时的缺口')
    note('同一倍率口径和成本下固定 MS246S 的相同日期和方向，把审批前各腿需求扣掉同向库存与在途后，选两核心均有正缺口的日期。以原需求为上限，比较加密下一共同收盘净库存按期初价格计值与半导体最终批准量。末期无下一快照不计。缺口是反复申报的累计需求，含风控、执行和主动保护差异，不等同于损益或缺钱。')
    for how,ph in [('raw','actual'),('raw','dual'),('raw','post'),('risk','actual'),('risk','post')]:
        tbl([periods[ph]+(' 原倍率'if how=='raw'else' 等风险'),'样本期','加密批准缺口 U','加密净持缺口 U','半导体批准缺口 U','合计缺口率','两仓同缺期','较母版改善期','恶化期','累计差 U'],[[name(k),*pair(contest,[('days','.0f'),('cryptoDenied',',.0f'),('cryptoGap',',.0f'),('sectorGap',',.0f'),('share','.3%'),('both','.0f'),('better','.0f'),('worse','.0f'),('delta','+,.0f')],mode=how,phase=ph,key=k)]for k in [G,*variants]])
    note('合计缺口只含加密净持与半导体批准两列，不重复加加密批准。MS251B 降低了原倍率合计缺口，半导体改善多于加密退步。固定开发风险后，加密倍率下降又使合计缺口高于同口径母版。')
    tbl(['原倍率对 MS246S','净现金差 U','调拨费差 U','费用合计差 U','资金费差 U','平均现金预留差','第三仓标的不同期','同预留且同第三仓收益的核心终值差'],[[name(k),*pair(fees,[('net','+,.1f'),('transferDiff','+,.1f'),('feeDiff','+,.1f'),('fundingDiff','+,.1f'),('reserveDiff','+.3%'),('assetChange','.0f'),('samePark','+.3%')],key=k,mode='raw',phase='actual')]for k in variants])
    for ph in ['actual','post']:
        tbl([periods[ph]+' 原倍率 MS251B','期数','半导体批准目标高于母版期','加密差 U','半导体差 U','第三仓差 U','净差 U'],[[name0,*pair(grouped,[('n','.0f'),('higher','.0f'),('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f')],group=group0,key='251B',mode='raw',phase=ph)]for group0,name0 in [('gain','追加且上期加密非负'),('loss','追加且上期加密为负'),('idle','没有追加申请')]])
    note('按上期已知的加密净收益分组仅作事后解释。没有追加申请也能产生增量，因为增强退坡、配额、旧义务与成交统计延续。费用已经包含在净值中。')
    tbl(['原倍率主窗','参照','年化差','回撤差','Calmar 差','年换手差','双成本保留判据'],[[name(v['key']),name(v['ref']),*pair(q,[('dYear','+.3%'),('dDD','+.3%'),('dCM','+.3f'),('turn','+.2f')]),'通过' if all(r['preserved']=='True'for r in q)else'未过']for v in pick(pairs,cost='main',phase='actual',mode='raw')for q in [pick(pairs,key=v['key'],ref=v['ref'],phase='actual',mode='raw')]])
    note('相对 MS251B，精简版两档年化少 10.09／8.52 个百分点，回撤减轻约 0.69／1.10 个百分点，未过收益保留标准。')
    note('精简保留要求两档年化降幅不超过 0.5 个百分点、回撤加深不超过 0.1 个百分点、Calmar 至少保留 99.5%。表中对所有配对统一展示，精简版对照联合版 MS251J 和开发期锁定的 MS251B。')
    head('三　固定正式风险目标和有 HYPE 四项验收')
    tbl(['版本','原倍率训练波动','配平加密基础倍率','配平训练波动','相对正式误差','有 HYPE 波动'],[[name(k),*pair(stats,[('raw_vol','.3%'),('scale','.5f'),('risk_vol','.3%'),('gap','+.3%')],key=k),two(main,'vol','.2%',key=k,phase='post',mode='risk',ref=B)]for k in subjects])
    note('正式版倍率固定 1.075，原开发期 813 个共同收益的样本波动率按 252 年化。主压两档目标分别为 63.587% 与 63.854%。各候选及两份母版只用开发期调整加密基础倍率，半导体锁在 1.075，区间 0.80 至 1.25，至多六次，绝对相对误差须在 0.5% 内。保持完整资金流与交易限制，不按后段反向调节。低波动对照允许向上配平。')
    for ph in ['actual','dual','post','late','native94']:
        tbl([periods[ph]+' · 固定等风险','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'risk',ph)for k in subjects])
    tbl(['有 HYPE 四格','倍率','相对终值','Calmar 差','回撤差','未达项'],[[name(k),tag,*pair(hit,[('relative','+.3%'),('cm_delta','+.3f'),('dd_delta','+.3%')],key=k,mode=mode),'／'.join(one(hit,cost=c,mode=mode,key=k)['reasons']or'通过'for c in costs)]for k in variants for mode,tag in [('raw','原'),('risk','配平')]])
    tbl(['去代理主窗 · 原倍率对 MS246S','同预留终值差','等名义终值差','名义残差'],[[name(k),*pair(ev('allocation'),[('sameReserve','+.3%'),('equalNom','+.3%'),('nomResidual','.2e')],key=k,ref=G,phase='actual',mode='raw')]for k in variants])
    note('同预留对照将母版双核收益按候选每日实际可用现金比例重标。上方同预留且同第三仓收益一列还固定第三仓损益。等名义按各仓平均持有量重标。两类均为事后归因，不替代完整重放的风险配平。')
    peaks=table(integrated,'peaks');legs=table(at,'legs')
    tbl(['入篮后原倍率','主成本共同高点','主成本共同低点','共同最大回撤','日历最大回撤','共同 Calmar'],[[name(k),one(peaks,key=k,mode='raw',phase='post',cost='main')['high'],one(peaks,key=k,mode='raw',phase='post',cost='main')['trough'],*pair(peaks,[('commonDD','.3%'),('calendarDD','.3%'),('calmar','.3f')],key=k,mode='raw',phase='post')]for k in subjects])
    tbl(['5月11日至18日对正式','BTC','ETH','SOL','HYPE','半导体','第三仓','对数差合计'],[[name(k),*pair(legs,[(key,'+.3%')for key in ('btc','eth','sol','hype','semi','third','log')],phase='may',key=k,ref=B)]for k in subjects])
    note('2026-05-11 至 05-18 是两份母版及本轮五版入篮后的共同收盘最大回撤段。相对 MS246S，MS251B 主成本该段对数收益少约 0.905 个百分点，半导体贡献 −0.812 点。5 月 11 日无新增转移申请，13 至 15 日再度有申请。')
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
    tbl(['原倍率延迟一期','主成本区间起点','旧库存按峰值计价 U','新增买入按峰值计价 U','延后卖出计价 U','旧库存压力','新增买入影响','全部买入先成交','同期按实际模拟卖出'],[[name(k),one(inv,key=k,cost='main')['date'],*pair(inv,[('openingAtPeak',',.0f'),('buysAtPeak',',.0f'),('salesAtPeak',',.0f'),('preStress','.3%'),('addStress','+.3%'),('stress','.3%'),('withSales','.3%')],key=k)]for k in (G,'249R','251J','251B','252L')])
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
    note('邻档只扰动新增申请及第三仓让位步长，保留交易时钟。各成本按原倍率相对正式版的对数差选正贡献最大的区间并切回正式，完整账户连续重放。滚动 504 期和扩展训练隔离 21 期，每 126 期与正式二选一，比较后 487 期。')
    pb=table(familyC,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('原 1,525 项加五条新路径及十条邻档，共 1,540 条，校正 DSR 加计历史六项中断。额外固定增强与只回收的归因路径不参与选型，另给出扩展累计审查。')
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
    note('事后把所有候选都按 MS246S 训练期锁定的倍率再走一次三仓，区分机制差和倍率变化。终值差按倍数连乘，Calmar 差按差值相加。此处仅作解释，不用于重选参数或替代正式等风险验收。')


    head('转移时点是否有额外价值')
    sub=table(isolate,'compare');ep=table(expanded,'pbo')
    note('事后保留 MS251B 的第三仓规则并关闭转移，或换成半导体双强时申请固定额外名义。固定额按开发期 MS251B 在趋势与额度满足的日期上的平均额外申请计算，仍受原增速和压力审批限制。实际平均敞口和风险有差异。该对照不入选、不调参。')
    for ph in ('earlyClean','actual','dual','post','late'):
        tbl([periods.get(ph,'开发 813 期'),'平均额外申请','平均半导体目标','对 MS246S 终值','年化','回撤','Calmar','半导体现金差 U'],[[tag,*pair(sub,[('extra','.3%'),('sector','.3%'),('relative','+.3%'),('cagr','.2%'),('dd','.2%'),('calmar','.3f'),('cashSemi','+,.0f')],key=k,phase=ph,ref=G)]for k,tag in [('parkOnly','只回收'),('fixedTrend','固定名义上限'),('251B','MS251B')]])
    tbl(['加入事后对照','总记录','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(ep,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(ep,phase=ph,n=8)]])

    head('六　验收和版本')
    note('原倍率年化和日历回撤均胜正式版仅是优先观察条件。实质改善要求两档年化各增至少 20 个百分点或回撤各减至少 5 个百分点。配平后收益、风险、入篮表现、滚动重选、集中度和其余审查另行保留。')
    tbl(['版本','通过项','未过项','不足项','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(auditC,'verdict')])
    note('关闭 MS251B、MS252L 额外干预，主、压两档均复现 MS246S 的净值、订单和分钟压力。合成核验覆盖需求置换、库存变化、部分成交、退出未成交、回补和第三仓保护上限。所有转移只作用于日级研究申请。')
    note('固定波动标尺使旧版的配平收益与早期横向研究数字不同。独立前瞻不计分亦不作否决。所有结果均为历史模拟，未修改正式检阅、仓位、订单或真实资金。')
    parentIds={v['version']:ref0+' '+k+' '+tag for ref0,cfg in read(parentC/'protocol.json')['parameters']['detail']['cases'].items()for k,tags in cfg.items()for tag,v in tags.items()}
    tbl(['方案','版本'],[[k,v]for k,v in (ids|extra).items()]+[[v,k]for k,v in parentIds.items()]+[[k+' 同倍率',v]for k,v in read(attribution/'protocol.json')['parameters']['detail']['versions'].items()]+[[k,v]for k,v in read(isolate/'protocol.json')['parameters']['detail']['controls'].items()])
    data={m:{c:{k:book(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS252.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS252-transfer@0.1.0',goal='加密实际净减仓后的半导体增强、第三仓归还与双核资金竞争',official=ids[B],ceiling=limit200,warning=alarm,versions=ids,leaders=leaders,targets={c:targetVol(c)for c in costs},review=audit0,orders=False,promoted=False,history='已见历史',next='保留MS246S研究母版，MS251B仅作收益观察。分离转移强度与两核同时收缩的风险，避免按既有回撤点选门槛。',seals=seals))
    z.write_frozen(cat/'MS252.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS252.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_muk_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()