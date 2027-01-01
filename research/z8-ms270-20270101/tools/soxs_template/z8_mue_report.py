"""Four-round MS225–228 study. Frozen, user-prioritised raw net returns and drawdowns."""
from .z8_mue_all import *
from .z8_mue_bridge import bridgeC
from .z8_mue_diagnosis import diag
from .z8_mue_view import dashboard
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[coverageC,planC,parityC,*stages,fitC,metricsC,pressC,addon,integrated,testsC,familyC,auditC,attrC,diag,bulk.addon,finalC,bridgeC]
    assert all(sealed(q)for q in roots)
    doc=['# MS225–228 · 币间配比、弱势限额和第三仓回收'];web=[]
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
    test=table(testsC,'checks');stats=table(fitC,'fit');audit0=read(finalC/'results.json')['results']
    name=lambda k:{D:'MS188D',J:'MS189R'}.get(k,'MS'+k)
    periods={'actual':'主窗 1,300','dual':'无 HYPE 982','post':'有 HYPE 318','late':'后 487','native94':'原生重叠 94','full':'含代理 1,409'}
    leaders=leadersC()
    note('保留正式 MS185EM。在新增八版中，MS226W 的原倍率双成本较低 Calmar 最高，MS228L 的年化最高。MS226W 比 MS223G 两档年化各多约 1 个百分点，但仍未追平 MS222T 的年化。MS228L 与开发期锁定的 MS226W 相比，两档回撤加深 0.34／0.29 个百分点，未通过精简。八版均在有 HYPE 段落后。')
    note('MS226W 相对正式版在主窗原倍率年化提高 12.36／9.95 个百分点，最大回撤减轻 1.51／1.45 个百分点。配平后主窗终值落后 7.40%／6.24%，较低 Calmar 提高到 17.88。后 487 期和有 HYPE 段的风险调整表现不足。')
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
    head('二　三个融合问题和一次精简')
    note('基础申请 B 来自正式版，逐币配比依据 D 来自 MS188D，W 是按本账本持仓和浮盈重算的 MS195WF 盈利扩张申请。MS222T 在保留 W 总量下向 D 的配比移动。MS223G 在 D 低于 B 时限制弱币的新增，保留 W 允许的已持有部分。BTC 原始申请、基础调拨时钟和份额、半导体基础授权冻结。三仓额度、旧仓和成交反馈连续重算。')
    support0=table(coverageC,'support')
    tbl(['覆盖条件','满足期','不满足期','分段数','有 HYPE 满足期'],[[label,*[two(support0,'n','.0f',condition=tag,side=i)for i in [1,0]],two(support0,'clusters','.0f',condition=tag,side=1),two(support0,'post','.0f',condition=tag,side=1)] for tag,label in [('rotate','向该币转配'),('blocked','弱腿受限'),('conflict','转配与弱势冲突'),('shortWeak','短势为负'),('longStrong','长势为正'),('pullback','长中势正且短势降温'),('fade','中短势不正'),('profit','盈利扩张')]])
    note('覆盖取母版原始记录。一日可有多个成员，任一满足即计，同一日可同时出现同向与反向信号。相邻观察相隔超过 21 期计新段。早期资料只用于当时可见的信号，未给 HYPE 上市前补价。')
    note('第一轮检验顺序。MS225TG 先按 MS222T 转配，再用 MS223G 限制弱腿新增。MS225GT 先限制新增，再按配比移动。若某条弱腿会超过许可，全篮按同一比例缩小转配幅度。')
    note('第二轮只改变第三仓预留资金回收的参考需求，实际加密申请仍按 MS223G。MS226N 合并成分币的同向申请、持有与在途，再计算需求，BTC 和半导体仍单独核算。MS226W 用限制新增前的 W 申请估算回收，继承原三期记忆。两版均按最终目标和真实模拟库存核准资金，待卖不释放。')
    note('第三轮基于 MS223G 区分回调和衰退。MS227P 在长期和中期都强而短期降温时，按长中势较小值乘中短势差额逐步放回被扣的新增。MS227F 在 D 未判弱但中短势都负时，取绝对值较小者额外限制超过实际已持的新增。')
    note('第四轮把配比和新增许可先合并再分步执行。MS228L 保留 W 的原状态，额外两个调节状态合为一个。MS228S 再去掉 W，采用基础总量和 D 的配比。上调需要连续资格、浮盈覆盖 52% 冲击，且不高于原持有与基础较小额的四分之一。')
    note('每层调节幅度限基础申请的四分之一，增加每期至多 5 点，削减 10 点。资格失效、依据消失或保护收紧时即时收回无依据部分。此前已触发的硬性风控保留。原申请为零的腿不得获新资格，待退出库存继续承压。')
    totals=table(attrC,'totals');cash=table(attrC,'cash');decomp=table(diag,'growth');pairs=table(integrated,'pairs')
    tbl(['主窗原倍率','较基础增加期','较基础下降期','成分币平均申请','成分币平均持有','四币手续费 U','资金费 U'],[[name(k),*pair(totals,[('plus','.0f'),('minus','.0f'),('avgGross','.2%'),('actual','.2%'),('fees',',.0f'),('funding','+,.0f')],key=k,phase='actual')]for k in variants])
    note('MS225GT 逐期核对转配前后的同账本申请总额守恒，最终批准和已成交名义仍受资金、风险和执行限制。')
    for ph in ('actual','post'):
        tbl([periods[ph]+' · 对 MS223G','BTC 差 U','ETH 差 U','SOL 差 U','HYPE 差 U','半导体差 U','第三仓差 U','净差 U'],[[name(k),*pair(cash,[(v,'+,.0f')for v in ('btc','eth','sol','hype','semi','third','net')],ref=G,phase=ph,key=k)]for k in variants])
    note('四币按逐笔成交和逐分钟资金费、持有数量重建，每日与加密净额核对。BTC 申请未改变，最终净额可因组合资金审批而变化。金额按固定执行规模累计，不能直接相加到指数收益。')
    tbl(['对 MS223G · 原倍率','终值差','累计净现金差 U','净现金除以本金','复利损耗改善','相对对数增长'],[[name(k),*pair(decomp,[('relative','+.3%'),('cash','+,.0f'),('simple','+.3%'),('drag','+.3%'),('log','+.3%')],key=k,phase='actual',ref=G)]for k in variants])
    note('相对对数净值变化可拆成累计日收益差与复利损耗差。损耗是每天 r 减 log(1+r) 的累计值。以下直接看改变回收规则相对 MS223G 的影响。')
    refund=table(diag,'refund')
    tbl(['相对 MS223G','区间','回收需求提高期','下降期','第三仓目标变化期','平均预留','原平均预留','加密差 U','半导体差 U','第三仓差 U','净差 U'],[[name(k),periods[ph],*pair(refund,[('up','.0f'),('down','.0f'),('different','.0f'),('avgReserve','.3%'),('refReserve','.3%'),('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('net','+,.0f')],key=k,phase=ph)]for k in ['226N','226W']for ph in ['actual','dual','post','late','native94']])
    note('MS226W 主成本在 532 期提高回收需求，但相对 MS223G 只有 220 期第三仓目标发生变化。主窗净现金多约 680／800 U，主要来自第三仓。有 HYPE 段的双核心贡献合计反而降低，净增全部依靠第三仓抵消。')
    tbl(['原倍率主窗','参照','年化差','回撤差','Calmar 差','年换手差','双成本保留判据'],[[name(v['key']),name(v['ref']),*pair(q,[('dYear','+.3%'),('dDD','+.3%'),('dCM','+.3f'),('turn','+.2f')]),'通过' if all(r['preserved']=='True'for r in q)else'未过']for v in pick(pairs,cost='main',phase='actual',mode='raw')for q in [pick(pairs,key=v['key'],ref=v['ref'],phase='actual',mode='raw')]])
    note('精简保留要求两档年化降幅不超过 0.5 个百分点、回撤加深不超过 0.1 个百分点、Calmar 至少保留 99.5%。表中对所有配对统一展示，只有精简版与训练锁定融合版的比较用于精简验收。')
    head('三　固定正式风险目标和有 HYPE 四项验收')
    tbl(['版本','原倍率训练波动','配平基础倍率','配平训练波动','相对正式误差','有 HYPE 波动'],[[name(k),*pair(stats,[('raw_vol','.3%'),('scale','.5f'),('risk_vol','.3%'),('gap','+.3%')],key=k),two(main,'vol','.2%',key=k,phase='post',mode='risk',ref=B)]for k in subjects])
    note('正式版倍率固定 1.075，原开发期 813 个共同收益的样本波动率按 252 年化。主压两档目标分别为 63.587% 与 63.854%。各候选只用开发期调整双核心倍率，区间 0.80 至 1.25，绝对相对误差须在 0.5% 内。保持完整资金流与交易限制，不按后段反向调节。低波动对照允许向上配平。')
    for ph in ['actual','dual','post','late','native94']:
        tbl([periods[ph]+' · 固定等风险','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'risk',ph)for k in subjects])
    tbl(['有 HYPE 四格','倍率','相对终值','Calmar 差','回撤差','未达项'],[[name(k),tag,*pair(hit,[('relative','+.3%'),('cm_delta','+.3f'),('dd_delta','+.3%')],key=k,mode=mode),'／'.join(one(hit,cost=c,mode=mode,key=k)['reasons']or'通过'for c in costs)]for k in variants for mode,tag in [('raw','原'),('risk','配平')]])
    tbl(['去代理主窗 · 原倍率','同预留终值差','等名义终值差','名义残差'],[[name(k),*pair(ev('allocation'),[('sameReserve','+.3%'),('equalNom','+.3%'),('nomResidual','.2e')],key=k,ref=B,phase='actual',mode='raw')]for k in variants])
    note('同预留和等名义只作归因。使用候选可用核心金额重标正式核心净损益，等名义则按各仓平均持有量重标。均不替代正式波动匹配。')

    head('有 HYPE 段的资金与回报差异')
    note('MS226W 相对正式版在入篮后，原倍率加密净现金多 968／1,111 U，其中 HYPE 多 460／456 U。半导体少 1,056／975 U，第三仓少 1,408／1,297 U。以下分仓收益差按当日总收益差到对数收益差的换算系数分解。三仓之和为相对终值的自然对数，复合后才得到表中终值差。')
    bridge=table(bridgeC,'attribution')
    for k in leaders:
        for m0,label in [('raw','原倍率'),('risk','配平')]:
            v0=pick(bridge,key=k,ref=B,mode=m0,phase='post')
            tbl([name(k)+' '+label,'对正式终值','加密对数差','半导体对数差','第三仓对数差','第三仓平均占用差','净现金差 U'],[['全段' if q['block']=='period'else q['start']+' 至 '+q['end'],*pair(v0,[('relative','+.3%'),('crypto','+.3%'),('semi','+.3%'),('third','+.3%'),('thirdUse','+.3%'),('netU','+,.0f')],start=q['start'],end=q['end'])]for q in pick(v0,cost='main')])
    note('MS226W 同时下调双核基础倍率后，入篮段相对自身原倍率终值下降 7.76%／6.86%，半导体的对数贡献差为 −7.56%／−6.64%。这是同一账户路径下的损益归因，包含后续审批和仓位反馈。仅凭分仓差额无法识别单一因果关系。')
    note('按五行复核，木与火对应趋势形成和盈利扩张，两种回调处理未优于原限额。水对应可回收预留，MS226W 的回收信号改善了相对 MS223G 的现金收益。土对应资金承载，在入篮后同时缩减双核心压低了半导体收益。金对应新增约束和旧仓义务，回撤改善仍须通过换仓阻塞和延迟检验。')
    head('四　压力上限 200% 与成交顺序')
    pressure=table(finalC,'union');cases=table(finalC,'scenarios')
    note('只用前 813 期开发数据。先检查超限和风险匹配，再看相对正式与两母版原倍率年化和回撤同时改善的成本格数、最差年化差、最差回撤改善以及较低 Calmar。融合与精简分别锁定 '+name(leaders[0])+' 和 '+name(leaders[1])+'。八种环境分批复算，第一批包括两项锁定版和七项对照，另六个未锁定候选的补充结果仅作核查。16-all 补足 10-audit 暂缺的压力项，未按结果重选。')
    for mode,tag in [('raw','原倍率'),('risk','配平')]:
        tbl([tag,'环境数','1.3 倍峰值','预警日','超限日','1.5 倍峰值','预警日','超限日'],[[name(k),8,*[two(pressure,c,fmt,type=t,mode=mode,phase='actual',key=k)for t in ['pressure','heavy']for c,fmt in [('peak','.3%'),('alerts','.0f'),('over','.0f')]]]for k in subjects])
    note('100% 及以上为资金占用预警，200% 为研究验收上限，超过才记超限。两者与冲击倍数不同。1.3 倍综合压力包括持仓、审批、在途、买入先成交等最严边界。1.5 倍采用固定执行本金。按相同日期取峰值后计数。压力只表示模型缺口，不代表真实强平概率。')
    sceneTitles=['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']
    for k in leaders+extras():
        tbl([name(k),'原倍率年化','原倍率回撤','原倍率对正式','配平对正式','配平 Calmar 差','原倍率1.3峰值'],[[title,*pair(cases,[('cagr','.2%'),('dd','.2%'),('relative','+.3%')],mode='raw',key=k,phase='actual',case=sc),*pair(cases,[('relative','+.3%'),('cmDelta','+.3f')],mode='risk',key=k,phase='actual',case=sc),two(cases,'peak','.3%',mode='raw',key=k,phase='actual',case=sc)]for sc,title in zip(scenes,sceneTitles)])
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
    note('邻档只扰动融合强度或简化状态目标。MS226 只扰动回收需求差异。各成本独立选原倍率下最有利区段，切回正式申请并从头重走账户。缺少足够正贡献段时不强行撤销。滚动 504 期和扩展训练隔离 21 期，每 126 期与正式二选一，平局选正式，列出后 487 期累计终值差。')
    pb=table(familyC,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('原 1,422 项加本轮八项和 16 条邻档共 1,446 项，按两成本共同去重。八分块 PBO 上限 20%，DSR 对三项历史中断另计惩罚。两套分析不能提供独立前瞻证据。')
    tbl(['阶段内配平','区块长度','2.5%','中位','97.5%','两档均正','原倍率修正 DSR'],[[name(k),n,*pair(w,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(w[0]['both']),'.2%'),two(table(familyC,'dsr'),'adjusted','.2%',phase='actual',key=k)]for k in variants for n in (63,126)for w in [pick(ev('sample'),key=k,mode='risk',phase='actual',ref=B,width=n)]])
    note('同位置同步循环抽块 5,000 次。两档均正为既有主窗相对终值的重抽样比例，不是前瞻获利概率。')
    head('六　验收和版本')
    note('原倍率年化和日历回撤均胜正式版仅是优先观察条件。实质改善要求两档年化各增至少 20 个百分点或回撤各减至少 5 个百分点。配平后收益、风险、入篮表现、滚动重选、集中度和其余审查另行保留。')
    tbl(['版本','通过项','未过项','不足项','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(finalC,'verdict')])
    note('融合强度归零后，MS225TG 的主压净值和订单复现 MS195WF，MS226N 复现 MS223G。逐币目标做了标签置换、增删成员、空仓、残仓和目标清零的合成检验。历史成交仅有原始篮子的模拟，合成成员未参与收益计算。')
    note('固定波动标尺使旧版的配平收益与早期横向研究数字不同。独立前瞻不计分亦不作否决。所有结果均为历史模拟，未修改正式检阅、仓位、订单或真实资金。')
    tbl(['方案','版本'],[[k,v]for k,v in (ids|extra).items()])
    data={m:{c:{k:book(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS228.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS228-fusion@0.1.0',goal='优先原倍率年化与回撤，固定正式波动，三轮融合与一轮精简',official=ids[B],ceiling=limit200,warning=alarm,versions=ids,leaders=leaders,diagnostics=extras(),targets={c:targetVol(c)for c in costs},review=audit0,orders=False,promoted=False,history='已见历史',next='检验新增许可受限与第三仓回收的时序差，区分预留和实际占用，不按已见HYPE阶段重选。',seals=seals))
    z.write_frozen(cat/'MS228.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS228.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mue_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()