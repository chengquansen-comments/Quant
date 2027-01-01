"""Four-round MS221–224 study. Frozen, user-prioritised raw net returns and drawdowns."""
from .z8_mud_merge import *
from .z8_mud_diagnosis import diag
from .z8_mud_view import dashboard
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[home/'00-coverage',coverageC,planC,parityC,*stages,fitC,metricsC,pressC,addon,integrated,testsC,familyC,auditC,attrC,diag]
    assert all(sealed(q)for q in roots)
    doc=['# MS221–224 · 趋势防守与盈利扩张融合'];web=[]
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
    note('保留正式 MS185EM。MS222T 原倍率年化最高，MS223G 的低档 Calmar 和回撤组合更有吸引力。两种简化均未保住原倍率收益。八项均未通过有 HYPE 段四组验收。')
    note('固定 75,000 U 执行，净指数按日复合。2021-05-03 至 2026-12-10，前 109 个代理收益期按正式路径过渡，2021-10-06 交接共同收盘归一，从下一期计主窗 1,300 期。有 HYPE 段起点为 2025-09-05。各段重置评价高水位，库存、资金和在途连续。保留 BTC 轮换，不增加独立 BTC 名义。')
    note('左为主成本，右为压力成本。1.075 原倍率的净年化和含周末的日历最大回撤优先。Calmar 分母是共同收盘回撤，较低值取两档较小者。终值差是该区间的净值倍数之比减一，不是年化。日线确定交易意图，UTC 20 点与纽约共同收盘沿用原时钟，分钟只用于执行和压力。')
    head('一　原倍率收益、回撤和尾部损失')
    def row(k,mode,ph):
        q=pick(main,key=k,phase=ph,mode=mode,ref=B)
        return [name(k),*pair(q,[('cagr','.2%'),('dd','.3%'),('n20','.0f'),('d20','.0f'),('calmar','.3f')]),low(q),two(q,'relative','+.3%')]
    for ph in periods:
        tbl([periods[ph]+' · 原倍率','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'raw',ph)for k in subjects])
    for ph in ('actual','dual','post'):
        tbl(['对母版 · '+periods[ph],'母版','年化差（百分点）','回撤差（百分点）','终值差','Calmar 差'],[[name(k),name(g),*['／'.join(format(100*(float(v[col])-float(v[ref])),'+.3f') for v in q)for col,ref in [('cagr','refYear'),('dd','refDD')]],*pair(q,[('relative','+.3%'),('excessCM','+.3f')])]for k in variants for g in [W,D] for q in [pick(main,key=k,ref=g,phase=ph,mode='raw')]])
    tbl(['主窗原倍率','净值倍数','夏普','索提诺','10% 次数','15% 次数','最长回撤天数','最差日','尾部 5% 均损','上涨捕获','平均名义','年换手'],[[name(k),*pair(main,[('multiple',',.1f'),('sharpe','.3f'),('sortino','.3f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('gross','.2%'),('turn','.2f')],key=k,ref=B,phase='actual',mode='raw')]for k in subjects])
    tbl(['主窗原倍率','成交率','减仓成交率','费用 U','资金费 U','调拨费 U','第三仓预留','第三仓占用','旧仓未退日'],[[name(k),*pair(ev('execution'),[('fill','.2%'),('sell','.2%'),('costs',',.0f'),('fund','+,.0f'),('transfer',',.0f'),('meanReserve','.2%'),('hold','.2%'),('oldDays','.0f')],key=k,ref=B,mode='raw',phase='actual')]for k in subjects])
    head('二　三个融合问题和一次精简')
    note('各币在相同日级时钟下按自己的历史、资格、净持仓和浮盈分别计算。B 表示正式版基础申请，D 表示 MS188D 的逐币申请，W 表示按候选当期实际模拟持仓重算的 MS195WF 申请。两种策略只生成一份净目标。原上游资本份额、BTC 申请、半导体基础授权和第三仓规则冻结。审批与实际模拟成交反馈独立重算。')
    support0=table(coverageC,'support')
    tbl(['覆盖条件','满足期','不满足期','分段数','有 HYPE 满足期'],[[label,*[two(support0,'n','.0f',condition=tag,side=i)for i in [1,0]],two(support0,'clusters','.0f',condition=tag,side=1),two(support0,'post','.0f',condition=tag,side=1)] for tag,label in [('lower','D 低于基础'),('higher','D 高于基础'),('profit','W 高于基础'),('both','同币共同增加'),('conflict','W 增且 D 降'),('weak','双方都降')]])
    note('覆盖取母版原始记录。一日可有多个成员，任一满足即计，同一日可同时出现同向与反向信号。相邻观察相隔超过 21 期计新段。早期资料只用于当时可见的信号，未给 HYPE 上市前补价。')
    note('第一轮把订单缓冲和配比合并分开检验。MS221B 保留 W 的仓位规则，只在原新增买单审批中启用 D 的币价缓冲。MS221M 按同一币两个申请的均值分步靠近。')
    note('第二轮分离总量和币间结构。MS222T 保持本版 W 的当日总申请，向 D 配比移动，所有币使用相同的可行步幅。MS222P 以 B 和 D 较低者为基础，只加 W 高于 B 的部分。')
    note('第三轮以冲突日为主。MS223G 在 D 低于 B 时，额外把 W 的新增限制到 D 和已持有额的较高者，不强行减掉已经持有且 W 允许的额度。MS223C 在 W 的基础上只保留双方都支持的增强。审批和交易后的真实模拟仓位可因上层风控进一步变化。')
    note('第四轮删除 W 的独立趋势判断与记忆。MS224L 直接采用 D 的增减方向，增强还受连续资格、浮盈覆盖 52% 冲击和已持与基础较小额的四分之一限制，只维护一个额外状态。MS224S 再保留订单缓冲。两者在同一日均只提交一份净需求。')
    note('调节幅度限基础申请的四分之一，增加每期至多 5 点，削减 10 点。资格失效、依据消失或保护收紧时即时收回无依据部分。此前已触发的硬性风控保留。原申请为零的腿不得获新资格，待退出库存继续承压。')
    totals=table(attrC,'totals');cash=table(attrC,'cash');decomp=table(diag,'growth');pairs=table(integrated,'pairs')
    tbl(['主窗原倍率','较基础增加期','较基础下降期','平均申请','平均持有','四币手续费 U','资金费 U'],[[name(k),*pair(totals,[('plus','.0f'),('minus','.0f'),('avgGross','.2%'),('actual','.2%'),('fees',',.0f'),('funding','+,.0f')],key=k,phase='actual')]for k in variants])
    note('MS222T 的额度守恒在 W 申请和新申请之间逐日检查。独立账本的已持、成本、浮盈与成交不同，因而不保证母版最终实仓名义相等。')
    for ph in ('actual','post'):
        tbl([periods[ph]+' · 对 MS195WF','BTC 差 U','ETH 差 U','SOL 差 U','HYPE 差 U','半导体差 U','第三仓差 U','净差 U'],[[name(k),*pair(cash,[(v,'+,.0f')for v in ('btc','eth','sol','hype','semi','third','net')],ref=W,phase=ph,key=k)]for k in variants])
    note('四币按逐笔成交和逐分钟资金费、持有数量重建，每日与加密净额核对。BTC 申请未改变，最终净额可因组合资金审批而变化。金额按固定执行规模累计，不能直接相加到指数收益。')
    tbl(['对 MS195WF · 原倍率','终值差','累计净现金差 U','净现金除以本金','复利损耗改善','相对对数增长'],[[name(k),*pair(decomp,[('relative','+.3%'),('cash','+,.0f'),('simple','+.3%'),('drag','+.3%'),('log','+.3%')],key=k,phase='actual',ref=W)]for k in variants])
    note('事后归因把相对对数净值变化拆为累计日收益差与复利损耗差。损耗是每天 r 减 log(1+r) 的累计值，包含收益分布的高阶影响。MS223G 主成本的现金减少被损耗下降抵消，压力成本未完全抵消。')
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

    head('四　压力上限 200% 与成交顺序')
    pressure=table(integrated,'union');cases=table(integrated,'scenarios')
    note('只用前 813 期开发数据。先检查超限和波动匹配，再看原倍率相对正式与两母版年化和回撤同时改善的成本格数、最差年化差、最差回撤改善和较低 Calmar。融合、精简各锁定一项，分别为 '+name(leaders[0])+' 和 '+name(leaders[1])+'。'+ '、'.join(name(k)for k in extras())+' 在看到常规结果后补足八环境，仅作追加复核，不替换锁定对象。其他新版只做常规和晚一期，未覆盖不作通过。')
    for mode,tag in [('raw','原倍率'),('risk','配平')]:
        tbl([tag,'环境数','1.3 倍峰值','预警日','超限日','1.5 倍峰值','预警日','超限日'],[[name(k),8 if k in anchors+leaders+extras() else 2,*[two(pressure,c,fmt,type=t,mode=mode,phase='actual',key=k)for t in ['pressure','heavy']for c,fmt in [('peak','.3%'),('alerts','.0f'),('over','.0f')]]]for k in subjects])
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
    note('邻档只扰动融合强度或简化状态目标。221B 扰动额外提交缓冲。各成本独立选原倍率下最有利区段，切回正式申请并从头重走账户。缺少足够正贡献段时不强行撤销。滚动 504 期和扩展训练隔离 21 期，每 126 期与正式二选一，平局选正式，列出后 487 期累计终值差。')
    pb=table(familyC,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('原 1,398 项加本轮八项和 16 条邻档共 1,422 项，按两成本共同去重。八分块 PBO 上限 20%，DSR 对三项历史中断另计惩罚。两套分析不能提供独立前瞻证据。')
    tbl(['阶段内配平','区块长度','2.5%','中位','97.5%','两档均正','原倍率修正 DSR'],[[name(k),n,*pair(w,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(w[0]['both']),'.2%'),two(table(familyC,'dsr'),'adjusted','.2%',phase='actual',key=k)]for k in variants for n in (63,126)for w in [pick(ev('sample'),key=k,mode='risk',phase='actual',ref=B,width=n)]])
    note('同位置同步循环抽块 5,000 次。两档均正为既有主窗相对终值的重抽样比例，不是前瞻获利概率。')
    head('六　验收和版本')
    tbl(['版本','通过项','未过项','不足项','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(auditC,'verdict')])
    note('把订单缓冲关闭后，MS221B 与 MS195WF 的主压净值、订单误差均为零；把 MS224L 强度归零，两档都与正式版相同。置换、空仓、残仓与重入条件采用独立检查。00-coverage 仅为沿用原框架时的 BTC 覆盖诊断，实际融合冻结前使用 00b-input 的双母版覆盖。'.replace('；','。'))
    note('固定波动标尺使旧版的配平收益与早期横向研究数字不同。独立前瞻不计分亦不作否决。所有结果均为历史模拟，未修改正式检阅、仓位、订单或真实资金。')
    tbl(['方案','版本'],[[k,v]for k,v in (ids|extra).items()])
    data={m:{c:{k:book(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS224.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS224-fusion@0.1.0',goal='优先原倍率年化与回撤，固定正式波动，三轮融合与一轮精简',official=ids[B],ceiling=limit200,warning=alarm,versions=ids,leaders=leaders,diagnostics=extras(),targets={c:targetVol(c)for c in costs},review=audit0,orders=False,promoted=False,history='已见历史',next='仅观察分歧期限制新增的跨阶段成本及不同篮子中的资金传递，不按已见HYPE区间重选。',seals=seals))
    z.write_frozen(cat/'MS224.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS224.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mud_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()