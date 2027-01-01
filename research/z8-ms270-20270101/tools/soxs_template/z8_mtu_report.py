"""MS190–193: report and offline view attached to the research catalog."""
from .z8_mtu_audit_r1 import *
from .z8_mtu_diagnostic import detaildir
from .z8_mtu_view import dashboard
from html import escape

def output(path,body):
    v=body.encode('utf-8')
    if path.exists():assert path.read_bytes()==v
    else:atomic_write(path,v)

def report():
    roots=[plan,*stages,matched,stress,tests,metrics,audit,detaildir]
    assert all(sealed(p)for p in roots)
    win=selected();record=results()
    meta=read(audit/'results.json')['results']
    doc=['# MS190–193 · 三仓资金竞争、重复防守与趋势恢复'];web=[]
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
    name=lambda k:{B:'MS185EM',D:'MS188D',J:'MS189R'}.get(k,'MS'+k)
    ev=lambda f:table(metrics,f)
    m=ev('metrics');allocation=ev('allocation');execution=ev('execution')
    stats=table(matched,'fit')
    main=[q for q in m if q['ref']==(D if q['key']==B else B)]
    own=pick(m,ref=D);direct=pick(m,ref=B)
    phases0={'actual':'去代理 1,300','late':'后 487','dual':'无 HYPE 982','post':'有 HYPE 318','lateTwo':'后段入篮前 169','native94':'原生重叠 94','full':'含代理 1,409','pre':'含代理无 HYPE 1,091','earlyClean':'开发 813'}
    late0=pick(own,key=win,mode='risk',phase='late')
    shortkeys=list(dict.fromkeys([*controls,*record['groups'],win]))
    note('新方案训练排名首位为 '+name(record['top'])+'。按事先约定的精简保留条件，锁定 '+name(win)+' 进入深入检验。把母版放回训练排名后第一名为 '+name(record['withParent'])+'。综合验收'+meta['verdict']+'，唯一正式策略保留 MS185EM。')
    note('后 487 期，锁定方案等风险终值相对 MS188D 为 '+two(late0,'relative','+.3%')+'，相对 MS185EM 为 '+two(direct,'relative','+.3%',key=win,mode='risk',phase='late')+'。单独看后段有所修复，去代理全段较低 Calmar 仍未超过 MS188D。')
    note('完整日历 2021-05-03 至 2026-12-10，共同收盘 1,409 个收益期。新机制从 2021-10-06 执行段开始，前 109 期共用 MS188D 代理。主评价对各版执行起点重新归一，策略状态和资金义务保留。先用 813 期校准并按开发选择，2024-12-31 后 487 期冻结。2025-09-05 收盘前后分成 982 期和 318 期。后段包含入篮前 169 期。全部历史已见，分段不能单独识别成分币的因果贡献。')
    note('左主成本、右压力成本。固定执行 75,000 U，单边 10／30 基点和原交易、借贷、资金及调拨费用，净指数按日复合。年化按实际天数。Calmar 使用共同收盘，回撤另列含周末日历净值。日线决策时钟和冻结短市截止不变，分钟仅撮合与压力核验。上游参考时钟沿用正式定义，重算加密、半导体、第三仓的预留、增强、审批、实际模拟库存与成交。没有使用真实账户收入或余额。')
    head('一　预先冻结的四轮比较')
    supp=table(plan,'support')
    tbl(['母版触发','实际期数','跨段数','开发段','后487期','有 HYPE'],[[label,*pair(supp,[(f,'.0f')for f in ['n','episodes','dev','late','post']],key=tag,side=1)]for tag,label in [('cut','D06 主动收缩'),('upThird','收缩且第三仓增加'),('increaseReserve','收缩且预留更高'),('duplicate','收缩且新增受限'),('impulse','收缩且短势转正'),('restoration','收缩且有反弹额度')]])
    note('与 MS185EM 同日三条非 BTC 申请的总额比较。只计算母版少申请的净额，资格、原生 BTC 和成分规则独立。间隔超过 21 期按另一段计数。原信号稀疏，采用原速分步恢复，未按市场日期或币名设例外。')
    labels=['水 · 未承诺额度','金 · 已减与再防守','木火 · 恢复','精简 · 复用状态']
    txt=dict(zip(active,rules.TEXT))
    for n,group in enumerate(groups):
        tbl([labels[n],'规则','训练低 Calmar','去代理低 Calmar','对母版终值差','后段终值差','有 HYPE 终值差'],[[name(k),txt[k],low(stats,'risk_cm',key=k),low(main,key=k,phase='actual',mode='risk'),*[two(own,'relative','+.3%',key=k,phase=ph,mode='risk')for ph in ('actual','late','post')]]for k in group])
    note('P 每期最多收回 5 点未承诺被动预留，保留 2.5 点初始缓冲。W 再把当日三币缺口留给核心恢复，只限制第三仓新增，不动持有资格和应退旧仓。G 用加密相对已减比例抵扣额外的上行缓冲，最低为零。F 按 D06 正冲量，恢复系数每期上调最多 1/8、回落 1/4，只在两版同向且仍获准的腿内补回，不超原缺口。A 联合 W、G、F。S 用母版已分步的反弹系数替代新的恢复状态。')
    note('精简版 L 直接取三币保留比例 q。正式三币有申请时，q 为 MS188D 三币总申请除以正式三币总申请，上限 1。无申请时 q 为 1。第三仓只将原新增部分乘 q，加密只把附加波动缓冲乘 q。原有存量、在途、第三仓旧义务、80% 许可、95% 保护、联合压力线及半导体恢复步骤不变。相对 D06 新增一个共享比例，省去本轮独立恢复状态。')
    note('组内代表依次为 '+ '、'.join(name(k)for k in record['groups'])+'。选择按开发期原与配平压力缺口少、匹配合格、1.5 倍相对母版额外超限天数少，再按最低配平 Calmar、原倍率 Calmar、配平索提诺。精简保留条件为相同安全排序下原与配平双成本各保留至少 99.5% Calmar，年化最多低 0.5 个百分点，回撤最多加深 0.1 个百分点。先试 L 再试 S。')
    head('二　统一风险标尺')
    tbl(['方案','配平基础倍率','开发波动','对正式误差','对母版误差','后段波动','训练1.5倍超限日'],[[name(k),*pair(stats,[('scale','.6f'),('risk_vol','.3%'),('gap','+.3%'),('motherGap','+.3%')],key=k),two(main,'vol',key=k,mode='risk',phase='late'),two(stats,'risk_heavy','.0f',key=k)]for k in keys])
    note('等风险只使用前 813 个执行收益期共同收盘净收益样本标准差。每档选全组最低训练波动，只缩双核心较高的一侧，倍率限制 0.8 至 1.075，最多四轮。各路径对正式版和母版相对误差均须在 0.5% 内。后段不重新拟合。与上轮不同，正式校准倍率随本次统一目标略有变化。以下另列上轮标尺的复核。')
    def line(k,m0,ph):
        v=pick(main,key=k,mode=m0,phase=ph)
        return [name(k),*pair(v,[('cagr','.2%'),('dd','.3%'),('calmar','.4f')]),low(v),*pair(v,[('sortino','.3f'),('n20','.0f'),('d20','.0f')])]
    for m0,lab in [('raw','原倍率'),('risk','等风险')]:
        for ph in ('actual','late','dual','post'):
            tbl([phases0[ph]+' · '+lab,'年化','日历最大回撤','Calmar','较低值','索提诺','20%次数','20%天数'],[line(k,m0,ph)for k in (keys if ph=='actual'else shortkeys)])
    tbl(['等风险 · '+name(win),'对正式终值','对母版终值','对正式 Calmar 差','对母版 Calmar 差','对照低 Calmar','本版低 Calmar'],[[title,*[two(q,f,fmt)for f,fmt in [('relative','+.3%'),('excessCM','+.4f')]for q in (r,v)],low(r,'refCM'),low(r)]for ph,title in phases0.items()for r in [pick(direct,phase=ph,key=win,mode='risk')]for v in [pick(own,phase=ph,key=win,mode='risk')]])
    tab=table(detaildir,'samefit')
    tbl(['上轮配平标尺','正式倍率','原标尺波动差','对正式终值差','本版与正式低 Calmar'],[[phases0[ph],two(q,'scale','.6f'),two(q,'gap','+.3%'),two(q,'relative','+.3%'),low(q)+' / '+low(q,'refCM')]for ph in ('actual','late','post')for q in [pick(tab,key=win,phase=ph)]])
    head('三　钱去了哪里')
    changes=ev('changes')
    tbl(['后487期原倍率','减少被动预留期','限制第三仓新增期','降低额外缓冲期','加回期','触发段','加密受限期'],[[name(k),*pair(changes,[(v,'.0f')for v in ['passive','blocked','discount','restored','episodes','constraints']],key=k,phase='late',mode='raw')]for k in active])
    alt=table(detaildir,'buffer')
    tbl(['固定同一订单','区段','缓冲变小期','实际多批期','有效段数','多批名义合计 U'],[[name(k),phases0[ph],*pair(alt,[('weaker','.0f'),('changed','.0f'),('episodes','.0f'),('more',',.1f')],key=k,phase=ph)]for k in (win,'191G')for ph in ['actual','late','post']])
    note('补充诊断只在原订单回放旁边重算旧缓冲，不改变成交或后续状态。多批名义按各日新增可批量乘价格累加，未扣掉不同日期可能对应的同一未满足需求，不能当作现金、实际成交或利润。逐项核对诊断前后净值、订单与库存一致。')
    tbl(['等风险对母版','方案','加密差 U','半导体差 U','第三仓差 U','合计 U','同预留终值差','等名义终值差'],[[phases0[ph],name(k),*pair(allocation,[('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f'),('sameReserve','+.3%'),('equalNom','+.3%')],ref=D,key=k,phase=ph,mode='risk')]for ph in ['actual','late','post']for k in record['groups']])
    tbl(['后487期对正式','版本','加密差 U','半导体差 U','第三仓差 U','合计 U','预留平均差'],[[tag,name(k),*pair(allocation,[('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f'),('deltaReserve','+.3%')],ref=B,key=k,phase='late',mode=m0)]for m0,tag in [('raw','原倍率'),('risk','配平')]for k in [D,J,win]])
    note('金额为固定规模净贡献之和。相同预留以候选逐日可用核心金额乘参照单位核心净收益并保留参照第三仓净贡献。等名义按各仓平均持有量重标，残差与逐日对数终值归因见 allocation.csv。两项只作事后归因。')
    assets=pick(ev('assets'),phase='late',key=win,mode='raw',ref=D)
    tbl(['第三仓标签','模拟净贡献 U','母版净贡献 U','差 U'],[[asset,*pair(assets,[('net','+,.1f'),('refNet','+,.1f'),('gap','+,.1f')],asset=asset)]for asset in sorted(set(r['asset']for r in assets))])
    note('按当期选中标的归组，含换仓和未平仓影响，BNO 标签含其合约交接。不同标签间的正负抵消会降低第三仓合计贡献。')
    tbl(['原倍率去代理','净值倍数','10% 次数','15% 次数','最长回撤天数','最差日','尾部5%日均损','上涨捕获','夏普','平均名义','年换手'],[[name(k),*pair(main,[('multiple',',.1f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.2f'),('gross','.2%'),('turn','.2f')],mode='raw',phase='actual',key=k)]for k in shortkeys])
    tbl(['原倍率去代理','成交率','减仓成交率','费用 U','资金费 U','调拨费 U','第三仓平均预留','实际平均占用','旧仓未退日'],[[name(k),*pair(execution,[('fill','.2%'),('sell','.2%'),('costs',',.0f'),('fund','+,.0f'),('transfer',',.0f'),('meanReserve','.2%'),('hold','.2%'),('oldDays','.0f')],key=k,ref=D if k==B else B,phase='actual',mode='raw')]for k in shortkeys])
    head('四　极端冲击与执行失灵')
    union=table(stress,'union');cmp=table(stress,'compare')
    tbl(['八情景并集','倍率','1.3倍峰值','资金缺口日','含额外缓冲警戒日','1.5倍缺口日','较母版新增日期数'],[[name(k),lab,*pair(q,[('peak','.3%'),('hits','.0f'),('alarms','.0f'),('heavy','.0f')]),'／'.join(str(len([a for a in r['added'].split('|')if a]))for r in q)]for m0,lab in [('raw','原'),('risk','配平')]for k in [*controls,win]for q in [pick(union,key=k,phase='actual',mode=m0,n=8)]])
    tbl(['标准六项','倍率','1.3倍峰值','1.5倍超限日','实仓峰值','含在途峰值','全部买入先行'],[[name(k),lab,*pair(union,[('peak','.3%'),('heavy','.0f'),('equity','.3%'),('pending','.3%'),('first','.3%')],mode=m0,key=k,phase='actual',n=6)]for m0,lab in [('raw','原'),('risk','配平')]for k in [*controls,win]])
    note('1.3 倍冲击含加密 52%、行业杠杆工具 58.5%、SPY 19.5%、第三仓 45% 与 15% 维持要求。按保证金分档、已有库存、在途、同分钟与全部买入先行取严。100% 是模型资金线，不能等同强平概率。额外审批缓冲在实际风险比较中不重复计入，内部警戒单列。1.5 倍固定执行本金是更重的边界测试。主压分别按日期取并集。压力深入重放覆盖锁定项及三对照，其他方案仅常规分钟检查。对照原倍率复用上轮逐项核实的同一口径。')
    labels=['常规','晚一期','加密半量','第三仓双向半量','换仓阻塞','去布油','仅卖慢','仅买慢']
    def delta(rr,g):
        return '／'.join(format(float(one(rr,cost=c,key=win)['multiple'])/float(one(rr,cost=c,key=g)['multiple'])-1,'+.3%')for c in costs)
    for ph in ['actual','late']:
        tbl([phases0[ph]+' · 等风险','对母版终值','对正式终值','低 Calmar','母版','正式','压力峰值'],[[title,delta(rr,D),delta(rr,B),*[low(rr,'calmar',key=g)for g in (win,D,B)],two(rr,'stress','.3%',key=win)]for sc,title in zip(scenes,labels)for rr in [pick(cmp,mode='risk',phase=ph,case=sc)]])
    head('五　关键事件与时间稳定性')
    replayed=table(tests,'replay')
    for g in (B,D):
        owncases=pick(replayed,ref=g,phase='actual')
        opts={'low':'强度 0.8','high':'强度 1.2','may':'2026年5月两日切回母版'}
        for c,label in [('main','主'),('stress','压')]:
            for count in [1,3]:opts['remove-'+g+'-'+c+str(count)]='撤'+label+'档前'+str(count)
        tbl(['原倍率对 '+name(g),'终值差','Calmar 差','最大回撤'],[[desc,*pair(v,[('relative','+.3%'),('excessCM','+.4f'),('dd','.3%')])]for key,desc in opts.items()for v in [pick(owncases,case=key)]if v])
    note('以两档各自的原倍率区间相对净对数增量排序，撤销最大或前三正段，切回相应参照当时申请并连续重算后续库存。前 109 期仅作交接诊断。分组与单段结果见 07-tests。')
    tab=ev('concentration')
    tbl(['等风险参照','窗口','正贡献段数','有效正段数','负段数','最大占比','前三占比','静态去最佳','静态去前三'],[[name(g),phases0[ph],*pair(tab,[('positive','.0f'),('effective','.2f'),('negative','.0f'),('top1','.2%'),('top3','.2%'),('removed','+.3%'),('removed3','+.3%')],key=win,ref=g,mode='risk',phase=ph,group='events')]for g in [B,D]for ph in ('actual','late','dual','post')])
    tbl(['年度 · 等风险','相对正式','相对母版','去该年对正式','去该年对母版'],[[str(yr),*[two(yr0,f,'+.3%',key=win,ref=g,year=yr,mode='risk')for f in ('relative','without')for g in (B,D)]]for yr0 in [ev('years')]for yr in range(2021,2027)])
    wins=ev('windows')
    def wt(w0,tail):return '／'.join(q['wins']+'胜'+q['n']+'窗'for c in costs for q in [one(w0,tail=tail,cost=c)])
    tbl(['等风险参照','阶段','长度','首端','末端'],[[name(g),phases0[ph],n,wt(q,0),wt(q,1)]for g in [B,D]for ph in ('actual','dual','late','post')for n in (126,252)for q in [pick(wins,mode='risk',phase=ph,key=win,ref=g,width=n)]])
    note('要求各成本、各对齐均至少四窗且胜率不低于60%。后 487 期和有 HYPE 段的单独窗口数不足。')
    walk=table(tests,'walk')
    methods={'expand':'扩展','roll':'滚动','expandSafe':'扩展先风险','rollSafe':'滚动先风险','handover-'+D:'从母版切入','handover-'+B:'从正式切入'}
    tbl(['后487期时序重放','原倍率对正式终值','对正式 Calmar 差','对母版终值','对母版 Calmar 差'],[[label,*[two(replayed,f,fmt,case=k,phase='late',ref=g)for g in (B,D)for f,fmt in [('relative','+.3%'),('excessCM','+.3f')]]]for k,label in methods.items()])
    tbl(['锁定日','下一段首日','期数','扩展','滚动','扩展先风险','滚动先风险'],[[r0['lock'],r0['signal'],r0['n'],*[name(one(walk,case=method,signal=r0['signal'])['choice'])for method in list(methods)[:4]]]for r0 in pick(walk,case='expand')])
    note('观察窗和交易窗隔 21 期，扩展或滚动504期，每126期在 12 个版本内重选。先风险组优先减少已发生的常规 1.3 倍缺口和相对母版的 1.5 倍增量。切入后保留上一期模拟订单和资金，未将早期表现视为独立样本外。')
    head('六　家族选择偏差与结论')
    pbo=table(audit,'pbo');ds=table(audit,'dsr')
    tbl(['去重口径','阶段','记录','去重','六块 PBO','八块 PBO'],[[tag,phases0[ph],v['records'],v['unique'],format(float(one(pbo,phase=ph,scope=scope,n=6)['pbo']),'.2%'),format(float(v['pbo']),'.2%')]for scope,tag in [('union','累计'),('raw','本轮原倍率'),('risk','本轮配平')]for ph in ['actual','dual','post','late','full']for v in pick(pbo,phase=ph,scope=scope,n=8)])
    note('累计 1,296 条旧路径，加本轮 9 项和 2 邻档，共 1,307 条记录。主压净收益联合去重。历史中断两项另计入 DSR 惩罚，按 1,309 次修正。历史族 PBO 用原倍率较低 Calmar，未逐折重新生成规则。配平组使用已锁定的开发倍率，均仅作诊断。MS193L 去代理自相关修正 DSR 为 '+two(ds,'adjusted','.4%',phase='actual',key=win)+'。绝对表现强不等于相对增量可靠。')
    bs=ev('sample')
    tbl(['等风险参照','阶段','抽块长度','2.5% 分位','中位','97.5% 分位','双档均正比例'],[[name(g),phases0[ph],n,*pair(v,[('low','+.3%'),('mid','+.3%'),('high','+.3%')]),format(float(one(v,cost='main')['both']),'.2%')]for g in (B,D)for ph in ('actual','late','post')for n in (63,126)for v in [pick(bs,key=win,mode='risk',ref=g,phase=ph,width=n)]])
    note('两成本同时抽取相同位置的连续相对对数收益块，循环5,000次。区间是给定路径的经验分位数，未重新优化模型。实际收益对照的标准误不应按独立日收益估计。')
    gates=table(audit,'gates')
    tbl(['验收项','结论','核验要求'],[[r0['gate'],r0['status'],r0['rule']]for r0 in gates])
    note('MS193L 在后段收回少量收益，未消除有 HYPE 段的回撤差距。更严格的第三仓限额会影响盈利延续。额外缓冲对加密实际批准量的影响非常稀疏。优先保留 MS188D 的现有保护，MS189R 作为双成本较低 Calmar 领先的对照，MS193L 作为精简研究对照。下一步先分析第三仓承接资金后持有资产本身的损失与换仓成本，再决定是否重构资金分配。')
    note('首次适配器在未调拨时重算回收记录，出现约 1.39×10⁻¹⁷ 的浮点差异。01b 保留未改变记录并逐字段校验，不放宽误差。首次失败本地保留，交付副本隐藏用户目录。审计脚本在运行前将手写总数改为从清单计数。未修改模型参数、目标、正式账户或检阅。')
    versions=ids|extra|read(tests/'protocol.json')['parameters']['detail']['ids']
    tbl(['方案','版本'],[[k,v]for k,v in versions.items()])
    data={m0:{c:{k:book(c,k,m0)['nav'].tolist() for k in keys}for c in costs}for m0 in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS193.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='MS190-193@0.1.0',goal='母版三仓额度协调、减少重复防守和后段收益修复',official=ids[B],parent=ids[D],control=ids[J],registry=versions,winner=win,training=record,verdict=meta,seals=seals,gates=gates,history='已见历史',promoted=False,orders=False,conclusion='保留母版，后段微增未充分通过',next='第三仓承接后的持有损益与换仓成本'))
    z.write_frozen(cat/'MS193.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS193.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mtu_view.py')),seals=seals))
    print('sealed report',digest(home/'report.md'))
if __name__=='__main__':report()