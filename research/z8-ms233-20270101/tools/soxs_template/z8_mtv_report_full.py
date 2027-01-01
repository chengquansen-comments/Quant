"""MS194–197: report and offline view attached to the research catalog."""
from .z8_mtv_audit import *
from .z8_mtv_contrast_r1 import detaildir
from .z8_mtv_model import labels as descriptions
from .z8_mtv_delay import lag
from .z8_mtv_isolation import isolate,pool0
from .z8_mtv_view import dashboard
from html import escape

def output(path,body):
    v=body.encode('utf-8')
    if path.exists():assert path.read_bytes()==v
    else:atomic_write(path,v)

def report():
    roots=[coverage,lag,plan,*stages,matched,stress,tests,metrics,audit,detaildir,isolate]
    assert all(sealed(p)for p in roots)
    win=selected();record=results()
    meta=read(audit/'results.json')['results']
    doc=['# MS194–197 · 从趋势形成到盈利扩张与反弹恢复'];web=[]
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
    condition=ev('hype');dual=ev('dual')
    survived=[k for k in active if all(v['status']=='通过'for v in pick(condition,key=k))]
    note('在 9 项新方案中，有 HYPE 段四组都满足底线的有 '+str(len(survived))+' 项。预先用开发期锁定的检验对象为 '+name(win)+'，综合验收'+meta['verdict']+'。保留唯一正式版 MS185EM，未改动账户、策略登记、自动化或委托。')
    note('主成本／压力成本。排名用两档共同收盘 Calmar 较低值，同时核查每一档。日历回撤包括周末。区间终值差为相对同一参照的累计变化。相对终值差未经年化。')
    def missed(v,mode):
        return '／'.join(one(v,mode=mode,cost=c)['reasons']or '通过' for c in costs)
    tbl(['HYPE 入篮后','原倍率落后项','等风险落后项','总判定'],[[name(k),missed(v,'raw'),missed(v,'risk'),v[0]['allCells']]for k in [D,J,*active]for v in [pick(condition,key=k)]])
    note('z8-hype-floor@1.0.0 单独否决。2025-09-05 入篮后 318 期，用未舍入值对照 MS185EM，同区间终值和 Calmar 均不能低，日历最大回撤不能高。原倍率与配平各两个成本，没有用其他区间抵消失败。')
    for m0,lab in [('raw','原倍率'),('risk','配平')]:
        tbl(['有 HYPE · '+lab,'对正式终值','Calmar 差','日历回撤差'],[[name(k),*pair(condition,[('relative','+.3%'),('cm_delta','+.4f'),('dd_delta','+.4%')],key=k,mode=m0)]for k in [D,J,*active]])
    note('2021-05-03 至 2026-12-10 共 1,409 个共同收益期。前 109 期新方案与 MS185EM 走同一代理。MS188D、MS189R 维持各自原路径。主评价在 2021-10-06 交接收盘归一并重置评价水位，保留原启动库存及后续账本，共 1,300 期。前 813 期至 2024-12-31，后 487 期含入篮前 169 期和入篮后 318 期。入篮前主对照为去代理 982 期。所有历史已见。')
    note('固定执行规模 75,000 U，指数按日净收益复合，年化按实际天数。主压为 10／30 基点及原资金费、借贷、调拨与冲击。沿用纽约共同收盘和冻结 UTC 20 点时钟，分钟只模拟成交与估值。上游资本、正式保护和投票定义不变，重新计算三仓库存、承诺、实际模拟成交、利润、审批及费用。')
    head('一　木生火如何落到交易')
    ct=table(coverage,'counts')
    tbl(['母版原有申请','条件为真期数','条件为假期数','真值分段','有 HYPE 真值期'],[[lab,two(ct,'days','.0f',tag=q,side=1),two(ct,'days','.0f',tag=q,side=0),two(ct,'clusters','.0f',tag=q,side=1),two(ct,'post','.0f',tag=q,side=1)]for q,lab in [('trend','20日为正'),('lead','20日强于BTC'),('profit','持仓浮盈'),('carry','持仓浮盈且中势正'),('repair','中势负且短势相对修复'),('new','首次或恢复申请')]])
    note('各时点至少一腿满足即计一次，真与假可在不同币同时发生。间隔超过21期计新段。覆盖先于原型。按各币已完成的 5、20、63 日对数收益和除以平方和开根，再用双曲正切压缩。木取中势、长势及20日对BTC相对强度均值。原有 BTC、入篮、方向和清仓不变，成分币统一公式。')
    note('W 在木为负时按弱度的四分之一逐步留现。T 只在合格申请间转配，中心化后保持总量。F 用中短势正部的较小值确认扩张，当前及前次都获准，原有库存浮盈且仍持有才允许新增。新增最多为确认强度乘实际库存与当前申请较小者的四分之一，并受浮盈除以 52% 限制。这是本腿额度边界，不能保证全账户压力安全。浮盈使用实际模拟成交均价，不含未实现的未来利润。')
    note('R 在中势为负且短势转正时按两者较小绝对值的八分之一试补。WR 和 A 只补回 W 扣留的部分，A 再加盈利扩张。S 去掉长势和对 BTC 相对强度，L 进一步取消盈利扩张。许可调整比例每次上调不超过5点、普通收回10点，失去持有资格或浮盈覆盖时按上限立即收回。均须经过原三仓风控与挂单。')
    eng=dict(zip(active,descriptions))
    for n,group in enumerate(groups):
        tbl([['第一轮 · 木','第二轮 · 火','第三轮 · 反弹','第四轮 · 精简'][n],'规则','开发低 Calmar','去代理低 Calmar','无 HYPE 终值差','有 HYPE 终值差','后487期终值差'],[[name(k),eng[k],low(stats,'risk_cm',key=k),low(main,key=k,phase='actual',mode='risk'),*[two(direct,'relative','+.3%',key=k,phase=ph,mode='risk')for ph in ['dual','post','late']]]for k in group])
    note('各轮组内开发代表依次为 '+ '、'.join(name(k)for k in record['groups'])+'。先按开发原及配平常规1.3倍缺口少、匹配合格、1.5倍相对正式缺口增量少，再按双档较低配平 Calmar、原 Calmar 和配平索提诺排序。首位为 '+name(record['top'])+'。原及配平两档各保留最优项99.5% Calmar、年化少不超过0.5点、回撤加深不超过0.1点且安全排序一样才优先选L、S。未按后段重选。')
    head('二　统一风险标尺')
    tbl(['方案','配平基础倍率','开发波动','对正式误差','对188D误差','后段波动','训练1.5倍超限日'],[[name(k),*pair(stats,[('scale','.6f'),('risk_vol','.3%'),('gap','+.3%'),('motherGap','+.3%')],key=k),two(main,'vol',key=k,mode='risk',phase='late'),two(stats,'risk_heavy','.0f',key=k)]for k in keys])
    note('等风险只使用前 813 个执行收益期共同收盘净收益样本标准差。每档选全组最低训练波动，只缩双核心较高的一侧，倍率限制 0.8 至 1.075，最多四轮。各路径对正式版和 MS188D相对误差均须在 0.5% 内。后段不重新拟合。')
    def line(k,m0,ph):
        v=pick(main,key=k,mode=m0,phase=ph)
        return [name(k),*pair(v,[('cagr','.2%'),('dd','.3%'),('calmar','.4f')]),low(v),*pair(v,[('sortino','.3f'),('n20','.0f'),('d20','.0f')])]
    for m0,lab in [('raw','原倍率'),('risk','等风险')]:
        for ph in ('actual','late','dual','post'):
            tbl([phases0[ph]+' · '+lab,'年化','日历最大回撤','Calmar','较低值','索提诺','20%次数','20%天数'],[line(k,m0,ph)for k in (keys if ph in ('actual','dual','post','late')else shortkeys)])
    tbl(['等风险 · '+name(win),'对正式终值','对188D终值','对正式 Calmar 差','对188D Calmar 差','对照低 Calmar','本版低 Calmar'],[[title,*[two(q,f,fmt)for f,fmt in [('relative','+.3%'),('excessCM','+.4f')]for q in (r,v)],low(r,'refCM'),low(r)]for ph,title in phases0.items()for r in [pick(direct,phase=ph,key=win,mode='risk')]for v in [pick(own,phase=ph,key=win,mode='risk')]])
    tbl(['无 HYPE 982期 · 等风险','对正式终值','对188D终值','对189R终值','低 Calmar','对正式回撤差'],[[name(k),*[two(m,'relative','+.3%',key=k,ref=g,mode='risk',phase='dual')for g in controls],low(main,key=k,phase='dual',mode='risk'),'／'.join(format(float(q['dd'])-float(q['refDD']),'+.3%')for q in pick(direct,key=k,mode='risk',phase='dual'))]for k in active])
    head('三　盈利扩张、恢复与转配')
    changes=ev('changes');cover=table(detaildir,'eligibility')
    tbl(['原倍率去代理','有增仓期','有减仓期','有浮盈预算期','反弹修复期','增量均值','最大单日新增','有效分段'],[[name(k),*pair(changes,[(f,'.0f')for f in ('up','down','withProfit','withRepair')]+[('meanAdd','.3%'),('maxAdd','.2%'),('episodes','.0f')],key=k,phase='actual',mode='raw')]for k in active])
    note('新增、减少统计逐币申请，相对正式申请在当天的变化，两者可以同一天发生。金额变化占统一权益的比例，处在第三仓预留、仓龄与最终风控之前，不能当成实际成交。')
    tbl(['MS195WF 主成本','标的','可用期','当期有申请','扩张期','扩张占有申请期','减少期'],[[phases0[ph],q['leg'],q['valid'],q['qualified'],q['expanded'],format(float(q['expanded'])/max(1.,float(q['qualified'])),'.1%')if int(q['qualified'])else '无',q['reduced']]for ph in ['actual','post']for q in pick(cover,key='195WF',cost='main',mode='raw',phase=ph)])
    effect=table(detaildir,'effects')
    tbl(['单项差异 · 原倍率','区间','终值差','Calmar 差','回撤变化'],[[name(k)+' 对 '+name(ref0),phases0[ph],*pair(effect,[('relative','+.3%'),('excessCM','+.3f'),('dDD','+.3%')],mode='raw',phase=ph,key=k,ref=ref0)]for k,ref0 in [('195WF','194W'),('195WF','195F'),('196WR','194W'),('196A','195WF'),('197S','196A'),('197L','196WR')]for ph in ['actual','post']])
    tbl(['等风险对母版','方案','加密差 U','半导体差 U','第三仓差 U','合计 U','同预留终值差','等名义终值差'],[[phases0[ph],name(k),*pair(allocation,[('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f'),('sameReserve','+.3%'),('equalNom','+.3%')],ref=B,key=k,phase=ph,mode='risk')]for ph in ['actual','late','post']for k in active])
    tbl(['后487期对正式','版本','加密差 U','半导体差 U','第三仓差 U','合计 U','预留平均差'],[[tag,name(k),*pair(allocation,[('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f'),('deltaReserve','+.3%')],ref=B,key=k,phase='late',mode=m0)]for m0,tag in [('raw','原倍率'),('risk','配平')]for k in [D,J,win]])
    note('金额为固定规模净贡献之和。相同预留以候选逐日可用核心金额乘参照单位核心净收益并保留参照第三仓净贡献。等名义按各仓平均持有量重标，残差与逐日对数终值归因见 allocation.csv。两项只作事后归因。')
    note('首次未把信号放在资金预审之前，导致可用余额判断不一致而被断言拦截。保留失败记录，01b 先读取同一决策日已完成的库存再更新申请，并逐日校验资金预审与正式审批使用的输入完全一致。原有方向和资格不受浮盈或残仓单独改变。候选与母版逐条核对未触及的原始申请，模拟盈亏按实有数量乘收盘与持仓均价差校验。成分置换、空篮、缺席成员及盈利正负等测试见 checks。')
    tbl(['原倍率去代理','净值倍数','10% 次数','15% 次数','最长回撤天数','最差日','尾部5%日均损','上涨捕获','夏普','平均名义','年换手'],[[name(k),*pair(main,[('multiple',',.1f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.2f'),('gross','.2%'),('turn','.2f')],mode='raw',phase='actual',key=k)]for k in shortkeys])
    tbl(['原倍率去代理','成交率','减仓成交率','费用 U','资金费 U','调拨费 U','第三仓平均预留','实际平均占用','旧仓未退日'],[[name(k),*pair(execution,[('fill','.2%'),('sell','.2%'),('costs',',.0f'),('fund','+,.0f'),('transfer',',.0f'),('meanReserve','.2%'),('hold','.2%'),('oldDays','.0f')],key=k,ref=D if k==B else B,phase='actual',mode='raw')]for k in shortkeys])
    head('追加诊断　仅缩加密申请会怎样')
    iso=table(isolate,'compare')
    note('观察到半导体基础缩放的机会成本后，对四个含浮盈扩张的方案统一追加检验。正式版保持原倍率，只调整候选加密申请去匹配正式版的开发期组合波动。半导体基础申请保持一致，后续审批和资金流转仍会改变。仅用于定位收益来源，不能替换事前选型、HYPE 门槛和压力结论。')
    tbl(['仅缩加密','加密申请系数','波动偏差','入篮后终值差','入篮后 Calmar 差','去代理终值差','常规资金线峰值','超限天数'],[[name(k),*pair(iso,[('alpha','.4f'),('gap','.3%'),('relative','+.3%'),('excessCM','+.3f')],key=k,phase='post'),*pair(iso,[('relative','+.3%'),('peak13','.3%'),('hits','.0f')],key=k,phase='actual')]for k in pool0])
    tbl(['入篮后 MS195WF','加密差 U','半导体差 U','第三仓差 U'],[[lab,*pair(allocation,[('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f')],key='195WF',ref=B,phase='post',mode=u)]for lab,u in [('原倍率','raw'),('主检验等风险','risk')]]+[['仅缩加密',*pair(iso,[('coinDelta','+,.0f'),('semiDelta','+,.0f'),('thirdDelta','+,.0f')],key='195WF',phase='post')]])
    head('四　极端冲击与执行失灵')
    union=table(stress,'union');cmp=table(stress,'compare')
    delayed=table(lag,'delay')
    tbl(['全部原倍率','正常 1.3 峰值','正常越线日','晚一期峰值','晚一期越线日','晚一期对正式终值','晚一期 Calmar 差'],[[name(k),*pair(regular,[('after_pressure','.3%'),('after_hits','.0f')],key=k),*pair(delayed,[('max13','.3%'),('hits','.0f'),('relative','+.3%'),('excessCM','+.4f')],key=k,phase='actual')]for regular in [sum([table(path0,'screen')for path0 in stages],[])]for k in active])
    peaks=table(lag,'peaks')
    tbl(['盈利扩张 · 压力成本','决策日','原持仓峰值','含在途','同分钟买先成','全部买先成','第三仓前额'],[[name(q['key']),q['day'],*[format(float(q[k]),'.3%')for k in ['held','pending','tie','buy','third']]]for q in peaks if q['cost']=='stress' and float(q['peak'])>=1.])
    note('在查看常规结果后追加九项原倍率延期诊断，不据此重新选择。四个包含浮盈扩张的方案在相同的压力情景下重放。表中全部买入先行是最坏顺序假设，并不表示实盘强平频率。')
    tbl(['八情景并集','倍率','1.3倍峰值','资金缺口日','含额外缓冲警戒日','1.5倍缺口日','较188D新增日期数'],[[name(k),lab,*pair(q,[('peak','.3%'),('hits','.0f'),('alarms','.0f'),('heavy','.0f')]),'／'.join(str(len([a for a in r['added'].split('|')if a]))for r in q)]for m0,lab in [('raw','原'),('risk','配平')]for k in [*controls,win]for q in [pick(union,key=k,phase='actual',mode=m0,n=8)]])
    tbl(['标准六项','倍率','1.3倍峰值','1.5倍超限日','实仓峰值','含在途峰值','全部买入先行'],[[name(k),lab,*pair(union,[('peak','.3%'),('heavy','.0f'),('equity','.3%'),('pending','.3%'),('first','.3%')],mode=m0,key=k,phase='actual',n=6)]for m0,lab in [('raw','原'),('risk','配平')]for k in [*controls,win]])
    note('1.3 倍冲击含加密 52%、行业杠杆工具 58.5%、SPY 19.5%、第三仓 45% 与 15% 维持要求。按保证金分档、已有库存、在途、同分钟与全部买入先行取严。100% 是模型资金线，不能等同强平概率。额外审批缓冲在实际风险比较中不重复计入，内部警戒单列。1.5 倍固定执行本金是更重的边界测试。主压分别按日期取并集。压力深入重放覆盖锁定项及三对照，其他方案包含常规和额外的延迟检查。对照原倍率复用上轮逐项核实的同一口径。')
    labels=['常规','晚一期','加密半量','第三仓双向半量','换仓阻塞','去布油','仅卖慢','仅买慢']
    def delta(rr,g):
        return '／'.join(format(float(one(rr,cost=c,key=win)['multiple'])/float(one(rr,cost=c,key=g)['multiple'])-1,'+.3%')for c in costs)
    for ph in ['actual','late']:
        tbl([phases0[ph]+' · 等风险','对188D终值','对正式终值','低 Calmar','188D','正式','压力峰值'],[[title,delta(rr,D),delta(rr,B),*[low(rr,'calmar',key=g)for g in (win,D,B)],two(rr,'stress','.3%',key=win)]for sc,title in zip(scenes,labels)for rr in [pick(cmp,mode='risk',phase=ph,case=sc)]])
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
    tbl(['年度 · 等风险','相对正式','相对188D','去该年对正式','去该年对188D'],[[str(yr),*[two(yr0,f,'+.3%',key=win,ref=g,year=yr,mode='risk')for f in ('relative','without')for g in (B,D)]]for yr0 in [ev('years')]for yr in range(2021,2027)])
    wins=ev('windows')
    def wt(w0,tail):return '／'.join(q['wins']+'胜'+q['n']+'窗'for c in costs for q in [one(w0,tail=tail,cost=c)])
    tbl(['等风险参照','阶段','长度','首端','末端'],[[name(g),phases0[ph],n,wt(q,0),wt(q,1)]for g in [B,D]for ph in ('actual','dual','late','post')for n in (126,252)for q in [pick(wins,mode='risk',phase=ph,key=win,ref=g,width=n)]])
    note('要求各成本、各对齐均至少四窗且胜率不低于60%。后 487 期和有 HYPE 段的单独窗口数不足。')
    walk=table(tests,'walk')
    methods={'expand':'扩展','roll':'滚动','expandSafe':'扩展先风险','rollSafe':'滚动先风险','handover-'+D:'从188D切入','handover-'+B:'从正式切入'}
    tbl(['后487期时序重放','原倍率对正式终值','对正式 Calmar 差','对188D终值','对188D Calmar 差'],[[label,*[two(replayed,f,fmt,case=k,phase='late',ref=g)for g in (B,D)for f,fmt in [('relative','+.3%'),('excessCM','+.3f')]]]for k,label in methods.items()])
    tbl(['锁定日','下一段首日','期数','扩展','滚动','扩展先风险','滚动先风险'],[[r0['lock'],r0['signal'],r0['n'],*[name(one(walk,case=method,signal=r0['signal'])['choice'])for method in list(methods)[:4]]]for r0 in pick(walk,case='expand')])
    note('观察窗和交易窗隔 21 期，扩展或滚动504期，每126期在 12 个版本内重选。先风险组优先减少已发生的常规 1.3 倍缺口和相对正式的 1.5 倍增量。切入后保留上一期模拟订单和资金，未将早期表现视为独立样本外。')
    head('六　家族选择偏差与结论')
    pbo=table(audit,'pbo');ds=table(audit,'dsr')
    tbl(['去重口径','阶段','记录','去重','六块 PBO','八块 PBO'],[[tag,phases0[ph],v['records'],v['unique'],format(float(one(pbo,phase=ph,scope=scope,n=6)['pbo']),'.2%'),format(float(v['pbo']),'.2%')]for scope,tag in [('union','累计'),('raw','本轮原倍率'),('risk','本轮配平')]for ph in ['actual','dual','post','late','full']for v in pick(pbo,phase=ph,scope=scope,n=8)])
    note('累计 1,307 条旧路径，加本轮 9 项和 2 邻档，共 1,318 条记录。主压净收益联合去重。历史中断两项另计入 DSR 惩罚，按 1,320 次修正。历史族 PBO 用原倍率较低 Calmar，未逐折重新生成规则。配平组使用已锁定的开发倍率，均仅作诊断。本轮锁定对象去代理自相关修正 DSR 为 '+two(ds,'adjusted','.4%',phase='actual',key=win)+'。绝对表现强不等于相对增量可靠。')
    bs=ev('sample')
    tbl(['等风险参照','阶段','抽块长度','2.5% 分位','中位','97.5% 分位','双档均正比例'],[[name(g),phases0[ph],n,*pair(v,[('low','+.3%'),('mid','+.3%'),('high','+.3%')]),format(float(one(v,cost='main')['both']),'.2%')]for g in (B,D)for ph in ('actual','late','post')for n in (63,126)for v in [pick(bs,key=win,mode='risk',ref=g,phase=ph,width=n)]])
    note('两成本同时抽取相同位置的连续相对对数收益块，循环5,000次。区间是给定路径的经验分位数，未重新优化模型。实际收益对照的标准误不应按独立日收益估计。')
    gates=table(audit,'gates')
    tbl(['验收项','结论','核验要求'],[[r0['gate'],r0['status'],r0['rule']]for r0 in gates])
    note('盈利扩张是原倍率下的增量来源，单独回补没有守住入篮段。增加名义后风险集中在旧仓未退时的新增义务。没有版本可以替代正式 MS185EM。下一项研究应先检验能否只从已确认释放的额度中支持盈利腿，守住原压力门槛。补充单项归因首版因汇总字段重名而中断，11b 仅改列名，不改变路径。')
    versions=ids|extra|{k+'-cryptoMatch':'Z8.MS'+k+'-cryptoMatch@0.1.0'for k in pool0}|read(tests/'protocol.json')['parameters']['detail']['ids']
    tbl(['方案','版本'],[[k,v]for k,v in versions.items()])
    data={m0:{c:{k:book(c,k,m0)['nav'].tolist() for k in keys}for c in costs}for m0 in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS197.html',dashboard(web,data,dates,phases).replace('value="'+win+'">MS','value="'+win+'" selected>MS',1))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='MS194-197@0.1.0',goal='趋势形成、盈利扩张与反弹修复，入篮段单独否决',official=ids[B],controls=[ids[D],ids[J]],registry=versions,winner=win,training=record,verdict=meta,seals=seals,gates=gates,hype_pass=survived,history='已见历史',promoted=False,orders=False,next='用已确认的释放额度约束盈利加仓，保持原压力门槛'))
    z.write_frozen(cat/'MS197.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS197.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mtv_view.py')),seals=seals))
    print('sealed report',digest(home/'report.md'))
if __name__=='__main__':report()