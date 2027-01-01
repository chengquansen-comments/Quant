"""MS276-279 research review and bundled visual."""
from .z8_mur_audit import *
from .z8_mur_view import dashboard
from .z8_mur_scale import attribution
from .z8_mur_cycle import out as regimes
from .z8_mur_drawdown import out as depths
from .z8_mur_blockage import out as blocked
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[coverageC,planC,parityC,*stages,fitC,metricsC,pressC,integrated,testsC,familyC,auditC,attrC,motherC,attribution,regimes,depths,blocked]
    assert all(sealed(q)for q in roots)
    doc=['# MS276–279 · 上游申请与三仓资金竞争'];web=[]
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
    finding='保留 MS275E 作为研究母版，MS276D 作为原倍率收益观察。六个方案对正式 MS185EM 均通过有 HYPE 四格检验，但对 MS275E 的原倍率入篮后终值均有退步。MS276D 原倍率主窗年化和最大回撤均有改善，按相同风险匹配后终值却少 1.02%／0.27%。'
    nextStep='不采用 MS279L 替代联合版。MS277R 可作为低回撤对照。下一步若继续，优先检验重复折扣是否集中在错误减仓或持仓滞后，并保留不干预对照。当前结果不足以改变正式版。'
    note(finding);note(nextStep)
    note('母版为 MS275E 的修正交接实现。先用开发期锁定 '+name(leaders[0])+'，再用后段及有 HYPE 段作反证。MS279L 为精简对照。正式 MS185EM 独立比较。没有修改正式登记、仓位检阅、账户或委托。')
    note('2021 年 5 月 3 日至 2026 年 12 月 10 日共 1,409 期，前 109 期按正式代理路径过渡。主窗从 2021 年 10 月 6 日共同收盘归一，1,300 期。其中前 813 期开发，后 487 期只作检验。2025 年 9 月 5 日 HYPE 入篮，前后分别为 982 和 318 期。各段仅重置评价高水位。原生合约重叠 94 期另列。所有结果均为已见历史。')
    note('固定 75,000 U 模拟执行，净收益按日复合。年化表示净值指数增长，实收损益单列。主／压成本依次计入手续费、资金费、调拨和借贷成本。原倍率 1.075，日历回撤含周末，Calmar 使用共同收盘回撤。相对终值按同期净值倍数之比减一计算。')
    note('纽约共同收盘及 UTC 20 点加密时钟保持原样。分钟只负责计价、模拟成交和风险核验。加密逐分钟盯市，每条常规路径复核 2,723,100 分钟。半导体和第三仓按日结算损益、按承诺计入压力，不覆盖三仓同步盘中跳空的全部风险。')
    head('一　四轮如何改动')
    tbl(['轮次','版本','干预','参照'],[
        ['1','MS276D','只抵扣单币和篮子同向降仓重叠的部分','MS275E'],
        ['2','MS277R','成分币已增强时收回重复的加密总倍率','MS275E'],
        ['3','MS278W','第三仓按调整后双核心需求逐步归还','MS275E'],
        ['3','MS278P','仅合并正负两端的额度抵扣','两个单项'],
        ['3','MS278J','两端抵扣再加资金回收','MS278P 与 MS278W'],
        ['4','MS279L','正负两端改用篮子净额，不再逐腿求重合','MS278J 和开发代表']])
    note('第一轮。先计算各币从原生请求到单币调节后的负差，再计算篮子降仓造成的负差，按二者较小额在各腿间同比例抵扣，恢复不超过篮子折扣前的申请。原有仓龄、盈利锁定、保护性减仓和下游审批继续生效。')
    note('第二轮。BTC 原请求为零时，比较成分币相对原生请求各自增加的正额之和，和加密总倍率超过 1 的名义增量。只收回较小的重复部分。余额继续服从原有审批，不能直接算作可动用现金。')
    note('第三轮。沿用第三仓先停新增、持续缺口再主动回收。仅将计算资金需求的参考从木火申请逐步移向篮子调节后的目标。它尚未通过最终风险审批，不能视为实成交需求。单独和联合模拟，以识别其他两仓的反馈。')
    note('第四轮。先合计成分币名义再算差额，方向相反的变化可相互抵消。保留相同资金回收算法。三项软调节的步长独立，首次 2.5 点，连续 5 点，均相对当期母版目标，不累加到实仓。原有卖出步速和第三仓主动回收步速未改。在途、反向与未平义务仍计入。')
    support=table(coverageC,'support');pr=table(integrated,'preserved');eq0=table(integrated,'alignment')
    tbl(['母版支持度','开发期','无 HYPE','有 HYPE','主窗'],[[label,*pair(support,[(v,'.0f')for v in ('dev','dual','post','n')],role=role,level='0.0',side=1,mode='raw')]for role,label in [('down','单币与篮子同时减仓'),('up','正增强重叠估计'),('claim','两种资金请求不等'),('jointGap','双核同时有缺口'),('passive','被动预留归还'),('active','第三仓主动回收')]])
    note('支持度是母版发生重合的次数，部分条件尚未扣除 BTC 轮换及预留等限制。实际动作单列。下表是三仓连续账本在常规原倍率下的干预，额度分别在申请阶段、倍率审批阶段和资金回收参考上计算，不能相加。')
    usage=table(integrated,'usage')
    tbl(['方案','抵扣重复降仓','收回正增强','改变回收参考','主动收回期','预留均值差','第三仓占用差','加密实占差','半导体实占差'],[[name(k),*pair(usage,[('down','.0f'),('gross','.0f'),('water','.0f'),('activeCount','.0f'),('reserve','+.3%'),('park','+.3%'),('avgHeldC','+.3%'),('avgHeldS','+.3%')],key=k,mode='raw',phase='actual')]for k in variants])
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
    common=table(integrated,'interaction')
    tbl(['原倍率对 MS275E','减仓抵扣','收回增强','回收单项','双端交互','再加回收','回收净交互','联合总计','精简相对联合'],[[periods[ph],*pair(common,[(f,'+.3%')for f in ('down','up','water','duplex','extraWater','cross','joint','leanDelta')],phase=ph,mode='raw')]for ph in ('actual','dual','post','late')])
    note('上表为相对对数收益。双端交互为两项联合减去两项各自增量。再加回收是联合相对双端的差，回收净交互进一步扣除回收单项。交互包含持仓、在途、调拨与成交的后续反馈。')
    note('MS276D 在无 HYPE 段、入篮后对母版的方向相反。入篮后主成本 ETH 和 SOL 各少赚约 116 和 117 U，HYPE 多赚约 47 U。按自然时间分段无法分离成分变化和行情变化，不据此指定特殊币种。')
    draw=table(depths,'events')
    tbl(['压力成本原倍率','峰值日','谷底日','恢复日','回撤深度','20% 天数'],[[name(r['key']),r['peakDate'],r['low'],r['recovered']or'尚未',format(float(r['depth']),'.3%'),r['d20']]for r in pick(draw,cost='stress',mode='raw',phase='actual')if r['key']in (G,A,U,F) and int(r['d20'])])
    note('MS276D 在压力成本下的最大回撤较浅，但多出 2021 年 11 月 28 日触底、深度约 20.13% 的回撤。深度、次数与恢复时间应分开看。')
    cycle=table(regimes,'regimes')
    tbl(['MS276D 对母版','市场状态','期数','触发期','同段对数增益','触发日对数增益','其余对数增益'],[[periods[ph],kind,*pair(cycle,[('n','.0f'),('touched','.0f'),('allLog','+.3%'),('onLog','+.3%'),('offLog','+.3%')],key=A,mode='raw',phase=ph,window=21,stage=kind)]for ph in ('actual','post')for kind in ('修复','扩张','转弱','收缩')])
    note('此处是冻结路径生成后的描述性归因。采用 WX02 的双核等权指数 21 与 63 期状态配下一期损益，另存快慢时钟。干预后库存持续影响其他日期，不能根据这张表倒选新时点。')
    note('主时钟下，主窗原倍率相对母版的净对数贡献在转弱期为正、扩张期为负。换成 5 与 21 期后两个方向均反转。市场阶段对周期敏感，不支持仅凭某个周期直接做新的条件开关。')
    head('四　锁定倍率后检验有 HYPE 阶段')
    note('仅用前 813 期按主压成本各自匹配正式版的收益年化波动。每次只改变加密倍率，半导体保持 1.075，重新执行完整三仓账本。最大相对误差 0.5%。后 487 期不改参数。')
    tbl(['开发期','加密倍率','正式波动','原波动','匹配后波动','相对误差','原年化','原回撤'],[[name(k),*pair(stats,[('scale','.5f'),('goal','.3%'),('raw_vol','.3%'),('risk_vol','.3%'),('gap','+.3%'),('raw_cagr','.2%'),('raw_dd','.2%')],key=k)]for k in subjects])
    for ph in ('actual','dual','post','late','native94'):
        tbl([periods[ph]+' · 等风险','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'risk',ph)for k in subjects])
    tbl(['有 HYPE','倍率','终值差','共同 Calmar 差','日历回撤差','主成本','压力成本'],[[name(k),'原倍率'if mode=='raw'else'等风险',*pair(hit,[('relative','+.3%'),('cm_delta','+.4f'),('dd_delta','+.3%')],key=k,mode=mode),*[one(hit,key=k,mode=mode,cost=c)['reasons']or'通过'for c in costs]]for k in variants for mode in modes])
    note('末两列列出未达到正式版的指标。后段仅能否决，不能凭后段表现替换开发期选择。等名义与同预留仅作归因，详见 allocation.csv。')
    tbl(['有 HYPE · 对 MS275E','倍率','终值差','回撤差','共同 Calmar 差'],[[name(k),label,*pair(pairs,[('relative','+.4%'),('dDD','+.6%'),('dCM','+.5f')],key=k,ref=G,phase='post',mode=mode)]for k in variants for mode,label in [('raw','原倍率'),('risk','等风险')]])
    scaleD=table(attribution,'decomposition')
    tbl(['等风险收益拆解','母版加密倍率','当前加密倍率','同倍率下的差','重配倍率的差','最终对母版的差'],[[name(k),*pair(scaleD,[('fixed','.5f'),('own','.5f'),('control','+.3%'),('rescale','+.3%'),('net','+.3%')],key=k,phase='actual')]for k in variants])
    note('将六项规则分别固定在母版的已配平加密倍率上，独立重演全程，随后与自身配平路径对照。两项相对终值按乘法衔接。此项在锁定以后补做，仅作归因。MS278J 在母版倍率下落后 6.15%／3.77%，重配后才转正。')
    tbl(['精简对比','参照','年化差','日历回撤差','共同 Calmar 差','净终值差'],[[mname,name(g),*pair(pairs,[('dYear','+.3%'),('dDD','+.3%'),('dCM','+.4f'),('relative','+.3%')],ref=g,key=L0,phase='actual',mode=m)]for m,mname in [('raw','原倍率'),('risk','等风险')]for g in dict.fromkeys([F,leaders[0]])])
    note('MS279L 对联合版的主成本回撤更浅，但两档年化均下降，压力成本回撤加深，严格精简保留线未过。')
    head('五　执行顺序和极端压力')
    scenes0=table(pressC,'scenarios');union=table(pressC,'union')
    note('模型压力 100% 发出预警，200% 是本次研究否决线。两者均不能解释为实际强平概率。八种执行环境分别核对 1.3 倍冲击及 1.5 倍固定压力。对照在相同输入、相同倍率下复用核验过的历史路径。')
    for mode in modes:
        tbl(['原倍率' if mode=='raw' else '等风险','综合峰值','固定峰值','综合预警天','超过上限天','延迟年化','延迟回撤','延迟对正式终值'],[[name(k),two(union,'peak','.2%',key=k,mode=mode,phase='actual',type='pressure'),two(union,'peak','.2%',key=k,mode=mode,phase='actual',type='heavy'),*pair(union,[('alerts','.0f'),('over','.0f')],key=k,mode=mode,phase='actual',type='pressure'),*pair(scenes0,[('cagr','.2%'),('dd','.2%'),('relative','+.2%')],key=k,mode=mode,case='single',phase='actual')]for k in subjects])
    tbl(['原倍率对同环境正式版',*['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']],[[name(k),*[two(scenes0,'relative','+.2%',key=k,mode='raw',case=sc,phase='actual')for sc in scenes]]for k in variants])
    titles=['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']
    for mode,label in [('raw','原倍率'),('risk','等风险')]:
        tbl([label+' 对母版',*[name(k)for k in variants]],[[title0,*[two(eq0,'rel','+.3%',key=k,mode=mode,case=scene)for k in variants]]for scene,title0 in zip(scenes,titles)])
    note('上表逐个环境与同成本 MS275E 比较累计终值。成交环境并非独立行情。')
    events0=table(blocked,'events')
    tbl(['阻塞对照 · 主成本','收盘','SOL 目标','母版 SOL 目标','期末 SOL 名义','母版期末 SOL 名义','加密差 U','三仓净差 U'],[[r['decision'],r['end'],*[format(float(r[f]),'.2%')for f in ('current_goal_SOL','mother_goal_SOL','current_core_SOL','mother_core_SOL')],*[format(float(r[f]),'+,.1f')for f in ('crypto','net')]]for r in pick(events0,key=A,case='stuck',cost='main',side='worst',mode='raw')])
    note('换仓阻塞时六项原倍率终值都落后于母版。表格按 MS276D 主成本相对母版最差的三个期间事后列示，包含价格变化、库存及其他腿的联动。目标接近不代表实际成交接近，不应把全部损失归于单币。常规情景、其他候选与双成本明细见 18-blockage。')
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
    note('步长邻档只调整本次新增软规则的首次及续步上限，原有卖出和主动回收规则不变。滚动 504 期及扩展训练隔离 21 期，每 126 期按双档较低 Calmar 在正式与候选中选择。撤销正贡献段时，按各档成本各自选日期，切回相应参照并重新核算后续账本。')
    parentRows=table(motherC,'checks')
    def off(k,tag):
        rows=pick(parentRows,key=k,phase='actual',case=tag)
        return two(rows,'relative','+.3%')if len(rows)==2 else'正段不足'
    tbl(['原倍率对 MS275E','主选撤一','主选撤三','压选撤一','压选撤三'],[[name(k),*[off(k,tag)for tag in ('main1','main3','stress1','stress3')]]for k in variants])
    for mode,label in [('raw','原倍率'),('risk','配平')]:
        def winsM(k,width,tail):
            return '／'.join(r0['wins']+'/'+r0['n']for c0 in costs for r0 in [one(win,key=k,cost=c0,mode=mode,ref=G,phase='actual',width=width,tail=tail)])
        tbl([label+'对母版','126首','126尾','252首','252尾','正段','负段','最大正段','前三正段'],[[name(k),*[winsM(k,n,t)for n in (126,252)for t in (0,1)],*pair(conc,[('positive','.0f'),('negative','.0f'),('top1','.2%'),('top3','.2%')],key=k,ref=G,phase='actual',mode=mode,group='events')]for k in variants])
    pb=table(familyC,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('累计 1,653 条历史记录，含本轮 6 项和 12 个邻档。每个区间按双成本净收益去重，DSR 以 1,659 次试验校正。原生重叠及有币期数据量有限。不同版本和相同路径不能视为独立支持。')
    tbl(['阶段内配平','区块长度','2.5%','中位','97.5%','两档均正','原倍率修正 DSR'],[[name(k),n,*pair(w,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(w[0]['both']),'.2%'),two(table(auditC,'dsr'),'adjusted','.2%',phase='actual',key=k)]for k in variants for n in (63,126)for w in [pick(ev('sample'),key=k,mode='risk',phase='actual',ref=B,width=n)]])
    head('七　判定与复核')
    note('原倍率双成本年化至少各增 20 个百分点或日历回撤至少各减 5 个百分点为实质改善线。有 HYPE 阶段须四格全部达标。稳健性检查还保留收益、回撤、事件集中和时序等门槛。缺证不视为通过。')
    tbl(['版本','通过项','未过项','不足项','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(auditC,'verdict')])
    note('验收保留失败与缺证项。相同路径的多个版本只说明实现可替代，不能重复增加策略的稳健性证据。没有修改生产登记、账户、检阅或委托。')
    note('关闭三项新增干预后，正常及延迟两档成本逐值复现 MS275E 的组合路径。1,600 组合成情形核对成分置换、空篮、额度和倍率约束。无真实账户接管，也未把事后诊断用作本轮选参。')
    controls={r['id']:r['source']for r in read(motherC/'protocol.json')['parameters']['detail']['cases']}
    tbl(['方案','研究编号'],[[k,v]for k,v in (ids|extra).items()]+[[v,k]for k,v in controls.items()]+[[k+' 同母版倍率',v]for k,v in read(attribution/'protocol.json')['parameters']['detail']['versions'].items()])
    data={m:{c:{k:book(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS279.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS279-upstream@0.1.0',goal='三仓上游重复折扣、重复放大与软资金回收联合，三轮优化与一轮精简',mother=ids[G],official=ids[B],ceiling=limit200,warning=alarm,versions=ids,leaders=leaders,targets={c:targetVol(c)for c in costs},review=audit0,orders=False,promoted=False,history='已见历史',findings=finding,next=nextStep,seals=seals))
    z.write_frozen(cat/'MS279.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS279.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mur_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()
