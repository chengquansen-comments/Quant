"""MS207–210 internal redeployment study. Historical evidence only."""
from .z8_mtz_audit import *
from .z8_mtz_delay import lag
from .z8_mtz_cycles import diag,comparisons
from .z8_mtz_fixed import fixed,codes0,subjects
from .z8_mtz_survival import riskReview
from .z8_mtz_view import dashboard
from html import escape

def output(path,body):
    v=body.encode('utf-8')
    if path.exists():assert path.read_bytes()==v
    else:atomic_write(path,v)

def report():
    roots=[coverage,lag,plan,*stages,matched,stress,tests,metrics,audit,diag,fixed,riskReview]
    assert all(sealed(p)for p in roots)
    win=selected();record=results()
    meta=read(audit/'results.json')['results']
    doc=['# MS207–210 · 独立趋势阶段、同步变化与风险预算'];web=[]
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
    name=lambda k:{B:'MS185EM',D:'MS188D',J:'MS189R',E:'三币等额'}.get(k,'MS'+k)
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
    note('在 8 项新方案中，有 HYPE 段四组都满足底线的有 '+str(len(survived))+' 项。预先用开发期锁定的检验对象为 '+name(win)+'，综合验收'+meta['verdict']+'。保留唯一正式版 MS185EM，未改动账户、策略登记、自动化或委托。')
    note('主成本／压力成本。排名用两档共同收盘 Calmar 较低值，同时核查每一档。日历回撤包括周末。区间终值差为相对同一参照的累计变化。相对终值差未经年化。')
    def missed(v,mode):
        return '／'.join(one(v,mode=mode,cost=c)['reasons']or '通过' for c in costs)
    tbl(['HYPE 入篮后','原倍率落后项','等风险落后项','总判定'],[[name(k),missed(v,'raw'),missed(v,'risk'),v[0]['allCells']]for k in [D,J,E,*active]for v in [pick(condition,key=k)]])
    note('z8-hype-floor@1.0.0 单独否决。2025-09-05 入篮后 318 期，用未舍入值对照 MS185EM，同区间终值和 Calmar 均不能低，日历最大回撤不能高。原倍率与配平各两个成本，没有用其他区间抵消失败。')
    for m0,lab in [('raw','原倍率'),('risk','配平')]:
        tbl(['有 HYPE · '+lab,'对正式终值','Calmar 差','日历回撤差'],[[name(k),*pair(condition,[('relative','+.3%'),('cm_delta','+.4f'),('dd_delta','+.4%')],key=k,mode=m0)]for k in [D,J,E,*active]])
    note('2021-05-03 至 2026-12-10 共 1,409 个共同收益期。前 109 期新方案与 MS185EM 走同一代理。MS188D、MS189R 维持各自原路径。主评价在 2021-10-06 交接收盘归一并重置评价水位，保留原启动库存及后续账本，共 1,300 期。前 813 期至 2024-12-31，后 487 期含入篮前 169 期和入篮后 318 期。入篮前主对照为去代理 982 期。所有历史已见。')
    note('固定执行规模 75,000 U，指数按日净收益复合，年化按实际天数。主压为 10／30 基点及原资金费、借贷、调拨与冲击。沿用纽约共同收盘和冻结 UTC 20 点时钟，分钟只模拟成交与估值。上游资本、正式保护和投票定义不变，重新计算三仓库存、承诺、实际模拟成交、利润、审批及费用。')
    head('一　四轮规则与信号覆盖')
    ct=table(coverage,'support')
    tbl(['可见条件','真值期','假值期','真值分段','有 HYPE 真值期'],[[lab,*[two(ct,'n','.0f',key=tag,side=i)for i in (1,0)],two(ct,'episodes','.0f',key=tag,side=1),two(ct,'post','.0f',key=tag,side=1)]for tag,lab in [('fast','5 日方向为正'),('medium','20 日方向为正'),('slow','60 日方向为正'),('synchronous','各币三个周期全部同向'),('mixed','扩张数与同步走弱数相等')]])
    note('仅统计至少有一条原申请的共同日，成分币方向条件按任一满足计数。同一天不同币可分别贡献真、假记录，间隔超 21 期分段。5、20、60 个完整加密日线均含周末，交易仍按纽约共同日。每个原获准成员独立计算，预热期不能影响其他币，BTC 原申请和轮换保持不变。')
    note('木对应趋势形成，火对应趋势扩张，土控制总风险承载，金限制新增和转配，水按真实库存与在途计算可用额。周期效率等于区间累计对数收益除以每日绝对对数收益之和。每币强度为三个效率和三个方向符号的平均数。周期方向组合同时标注八个阶段，标签不各自拟合阈值。')
    note('MS207F 按各币自己的强度分步增减。MS207R 只用强度调新增配比。MS208B 用三个周期全正的成员比例减去全负比例调总额，MS208D 只用负值。分母为当时已准入且有完整历史的成员数。MS209C 在配比强度中扣除 MS206C 的下行边际风险，MS209G 同时用 B 和 C。')
    note('MS210S 只取每个方向的正负票，先每币平均再跨币平均，控制共同预算。MS210L 在同一预算下把各币票数也用于新增分配。空篮不调，单币不转配。弱信号或混合状态会缩小目标偏移，申请退出即重置。')
    note('总预算相对原成分币申请最多偏移 10%。首次 2.5 个百分点，延续同向时每期再调最多 5 点。跨方向时先归零，中性信号每期退 2.5 点。配比调整只走目标差的四分之一，首步不超过篮子 2.5 点，连续同向再加最多 5 点，单币相对偏移不超过四分之一。')
    note('配比由原预算权重乘以分数指数再归一。边际项为 63 日负收益二阶矩矩阵乘权重，再除以组合二阶矩。只从本次原申请增加且未被实仓和在途覆盖的余额转出，供需等额匹配。转配不得提高调节预算后的下行二阶矩。预算扩大本身可能提高风险，另按全部仓位模拟。')
    eng=dict(zip(active,policy.labels))
    for n,group in enumerate(groups):
        tbl([['第一轮 · 独立周期','第二轮 · 同步与分化','第三轮 · 边际风险与周期','第四轮 · 精简'][n],'规则','开发低 Calmar','去代理低 Calmar','无 HYPE 终值差','有 HYPE 终值差','后487期终值差'],[[name(k),eng[k],low(stats,'risk_cm',key=k),low(main,key=k,phase='actual',mode='risk'),*[two(direct,'relative','+.3%',key=k,phase=ph,mode='risk')for ph in ('dual','post','late')]]for k in group])
    note('各轮组内开发代表依次为 '+ '、'.join(name(k)for k in record['groups'])+'。先按开发原及配平常规1.3倍缺口少、匹配合格、1.5倍相对正式缺口增量少，再按双档较低配平 Calmar、原 Calmar 和配平索提诺排序。首位为 '+name(record['top'])+'。原及配平两档各保留最优项99.5% Calmar、年化少不超过0.5点、回撤加深不超过0.1点且安全排序一样才优先选S、L。未按后段重选。')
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
    tbl(['无 HYPE 982期 · 等风险','对正式终值','对188D终值','对189R终值','对等额终值','低 Calmar','对正式回撤差'],[[name(k),*[two(m,'relative','+.3%',key=k,ref=g,mode='risk',phase='dual')for g in controls],low(main,key=k,phase='dual',mode='risk'),'／'.join(format(float(q['dd'])-float(q['refDD']),'+.3%')for q in pick(direct,key=k,mode='risk',phase='dual'))]for k in active])
    head('三　周期信号、共振与申请变化')
    def num(q,col,fmt='.2%'):return format(float(q[col]),fmt)if q[col] else '不足'
    responses=table(diag,'response');breadth=table(diag,'breadth')
    for ph in ('dual','post'):
        tbl([phases0[ph]+' · 申请状态','5期币日数','分段','胜率','5期均值','中位','相对同日申请币等权','20期均值'],[[w['label'],w['n'],w['clusters'],*[num(w,col)for col in ['win','mean','median','excess']],num(one(responses,phase=ph,basket='request',horizon=20,code=w['code']),'mean')]for w in pick(responses,phase=ph,basket='request',horizon=5)])
    note('按原申请，计算状态发生后第 5、20 个共同日的价格变化，仅保留能在本段内看完的观察。相对收益限同日有至少两币申请。观察可能重叠，未扣费，不能视作交易盈利或独立样本。同步走弱也可能反弹。')
    titles={'allUp':'全部扩张','allDown':'全部走弱','mixUp':'扩张更多','mixDown':'走弱更多','flat':'数量相等'}
    tbl(['阶段','同步度','期数','5期胜率','5期均值','中位','20期均值'],[[phases0[ph],titles[w['group']],w['n'],*[num(w,col)for col in ['win','mean','median']],num(one(breadth,phase=ph,basket='request',horizon=20,group=w['group']),'mean')]for ph in ('dual','post')for w in pick(breadth,phase=ph,basket='request',horizon=5)])
    totals=table(diag,'totals')
    for ph in ('actual','post'):
        tbl([phases0[ph]+' · 原倍率','预算上调期','预算下调期','日均净增','内部配对期','申请变化期','批准方向相同','模拟持仓变化同向'],[[name(k),*pair(totals,[('expand','.0f'),('reduce','.0f'),('avgTotal','+.3%'),('pairs','.0f'),('applied','.0f'),('approved','.0f'),('inventory','.0f')],key=k,phase=ph,mode='raw')]for k in active])
    note('调高与调低均相对当日未调节原申请。方向相同表示批准目标差或期末模拟持仓差与转配向量内积为正，包含跨期库存影响。并非订单成交率。')
    members=ev('members')
    tbl(['有 HYPE 原倍率','标的','原申请占比','新申请占比','下行贡献前','下行贡献后','增加期数','原有申请期数'],[[name(k),q['leg'],*[format(float(q[field]),'.2%')for field in ['prior','next','risk0','risk1']],q['increase'],q['eligible']]for k in active for q in pick(members,key=k,phase='post',cost='main',mode='raw')])
    note('上表取主成本，分币风险贡献用全段各期原始或新申请对各自组合的下行二阶矩贡献求和，再按该段矩总量归一。资格以同一原始申请为准，不能通过残仓续持。另见按日清单。')
    ab=table(diag,'contrast');interaction=table(diag,'interaction')
    tbl(['原倍率','对照','去代理终值差','无 HYPE','有 HYPE','配平去代理终值差','配平 Calmar 差'],[[name(k),name(g),*[two(ab,'relative','+.3%',phase=ph,mode='raw',key=k,ref=g)for ph in ['actual','dual','post']],*pair(ab,[('relative','+.3%'),('calmar','+.4f')],key=k,ref=g,mode='risk',phase='actual')]for k,g in comparisons])
    tbl(['MS209G 联合拆解','口径','联合对正式','仅同步预算','仅新增配比','交互项'],[[phases0[ph],tag,*pair(interaction,[(v,'+.3%')for v in ['joint','synchrony','allocation','interaction']],phase=ph,mode=u)]for ph in ['actual','dual','post']for u,tag in [('raw','原倍率'),('risk','配平')]])
    note('交互项由联合相对终值除以两单项相对终值之积计算，反映非线性审批、成交和持仓反馈。原倍率可直接看组合机制，配平包含各路径倍率变化。旧 MS206C 用原研究账本，训练波动标尺相同。')
    ff=table(fixed,'compare')
    for ph in ('actual','post'):
        tbl([phases0[ph]+' · 事后对照','固定申请倍率','动态对正式','固定对正式','动态对固定','Calmar 差','日历回撤差','动态平均申请','固定平均申请'],[[name(k),*pair(ff,[('level','.5f'),('dynamic','+.3%'),('constant','+.3%'),('vsFlat','+.3%'),('cm','+.4f'),('dd','+.3%'),('avgDyn','.3%'),('avgFlat','.3%')],phase=ph,key=k)]for k in subjects])
    note('为分离平均放大和调节时序，另用每种方案开发期调整后总申请除以调整前总申请的累计比值，将其固定用于原成分币申请。全程按原倍率、审批和成交重放，BTC 不改。固定版不做内部转配。联合方案的差额还含配比变化。开发期申请校准不意味着实际持仓或后段波动相同。属于事后诊断，重复倍率不重复计作支持。')
    tbl(['等风险对母版','方案','加密差 U','半导体差 U','第三仓差 U','合计 U','同预留终值差','等名义终值差'],[[phases0[ph],name(k),*pair(allocation,[('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f'),('sameReserve','+.3%'),('equalNom','+.3%')],ref=B,key=k,phase=ph,mode='risk')]for ph in ['actual','late','post']for k in active])
    tbl(['后487期对正式','版本','加密差 U','半导体差 U','第三仓差 U','合计 U','预留平均差'],[[tag,name(k),*pair(allocation,[('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f'),('deltaReserve','+.3%')],ref=B,key=k,phase='late',mode=m0)]for m0,tag in [('raw','原倍率'),('risk','配平')]for k in [D,J,win]])
    note('金额为固定规模净贡献之和。相同预留以候选逐日可用核心金额乘参照单位核心净收益并保留参照第三仓净贡献。等名义按各仓平均持有量重标，残差与逐日对数终值归因见 allocation.csv。两项只作事后归因。')
    tbl(['原倍率去代理','净值倍数','10% 次数','15% 次数','最长回撤天数','最差日','尾部5%日均损','上涨捕获','夏普','平均名义','年换手'],[[name(k),*pair(main,[('multiple',',.1f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.2f'),('gross','.2%'),('turn','.2f')],mode='raw',phase='actual',key=k)]for k in shortkeys])
    tbl(['原倍率去代理','成交率','减仓成交率','费用 U','资金费 U','调拨费 U','第三仓平均预留','实际平均占用','旧仓未退日'],[[name(k),*pair(execution,[('fill','.2%'),('sell','.2%'),('costs',',.0f'),('fund','+,.0f'),('transfer',',.0f'),('meanReserve','.2%'),('hold','.2%'),('oldDays','.0f')],key=k,ref=D if k==B else B,phase='actual',mode='raw')]for k in shortkeys])
    head('四　极端冲击与执行失灵')
    exposure=table(riskReview,'extreme')
    tbl(['常规执行 · 去代理','原倍率峰值','配平峰值','原倍率越线天数','配平越线天数','新增1.5倍日 · 配平'],[[name(k),*[two(exposure,n,fmt,key=k,phase='actual',mode=m1)for n,fmt in [('peak','.3%'),('count','.0f')]for m1 in ['raw','risk']],two(exposure,'heavyAdded','.0f',key=k,phase='actual',mode='risk')]for k in [B,*active]])
    peaks=table(riskReview,'at_peak')
    tbl(['主成本 · 原倍率','日期','实仓','计入在途','全部新买先成','同分钟','加密目标','行业目标'],[[name(k),q['day'],*[num(q,col,'.3%')for col in ['held','pending','first','tie','cryptoGoal','semiGoal']]]for k in [B,*active]for q in [max(pick(peaks,key=k,mode='raw',cost='main'),key=lambda x:float(x['peak']))]])
    union=table(stress,'union');cmp=table(stress,'compare')
    delayed=table(lag,'delay')
    tbl(['全部原倍率','正常 1.3 峰值','正常越线日','晚一期峰值','晚一期越线日','晚一期对正式终值','晚一期 Calmar 差'],[[name(k),*pair(regular,[('after_pressure','.3%'),('after_hits','.0f')],key=k),*pair(delayed,[('max13','.3%'),('hits','.0f'),('relative','+.3%'),('excessCM','+.4f')],key=k,phase='actual')]for regular in [sum([table(path0,'screen')for path0 in stages],[])]for k in active])
    note('原倍率延迟试验对所有候选统一追加，不参与重选。八种执行条件下的完整重放仅覆盖开发锁定对象和四个对照。')
    tbl(['八情景并集','倍率','1.3倍峰值','资金缺口日','含额外缓冲警戒日','1.5倍缺口日','较188D新增日期数'],[[name(k),lab,*pair(q,[('peak','.3%'),('hits','.0f'),('alarms','.0f'),('heavy','.0f')]),'／'.join(str(len([a for a in r['added'].split('|')if a]))for r in q)]for m0,lab in [('raw','原'),('risk','配平')]for k in [*controls,win]for q in [pick(union,key=k,phase='actual',mode=m0,n=8)]])
    tbl(['标准六项','倍率','1.3倍峰值','1.5倍超限日','实仓峰值','含在途峰值','全部买入先行'],[[name(k),lab,*pair(union,[('peak','.3%'),('heavy','.0f'),('equity','.3%'),('pending','.3%'),('first','.3%')],mode=m0,key=k,phase='actual',n=6)]for m0,lab in [('raw','原'),('risk','配平')]for k in [*controls,win]])
    note('1.3 倍冲击含加密 52%、行业杠杆工具 58.5%、SPY 19.5%、第三仓 45% 与 15% 维持要求。按保证金分档、已有库存、在途、同分钟与全部买入先行取严。100% 是模型资金线，不能等同强平概率。额外审批缓冲在实际风险比较中不重复计入，内部警戒单列。1.5 倍固定执行本金是更重的边界测试。主压分别按日期取并集。压力深入重放覆盖锁定项及四个对照，其他方案包含常规和额外的延迟检查。对照原倍率复用上轮逐项核实的同一口径。')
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
    note('累计 1,340 条旧路径，加 8 项和 2 邻档，共 1,350 条记录。主压净收益联合去重。历史中断两项另计入 DSR 惩罚，按 1,352 次修正。历史族 PBO 用原倍率较低 Calmar，未逐折重新生成规则。配平组使用已锁定的开发倍率，均仅作诊断。本轮锁定对象去代理自相关修正 DSR 为 '+two(ds,'adjusted','.4%',phase='actual',key=win)+'。绝对表现强不等于相对增量可靠。')
    bs=ev('sample')
    tbl(['等风险参照','阶段','抽块长度','2.5% 分位','中位','97.5% 分位','双档均正比例'],[[name(g),phases0[ph],n,*pair(v,[('low','+.3%'),('mid','+.3%'),('high','+.3%')]),format(float(one(v,cost='main')['both']),'.2%')]for g in (B,D)for ph in ('actual','late','post')for n in (63,126)for v in [pick(bs,key=win,mode='risk',ref=g,phase=ph,width=n)]])
    note('两成本同时抽取相同位置的连续相对对数收益块，循环5,000次。区间是给定路径的经验分位数，未重新优化模型。实际收益对照的标准误不应按独立日收益估计。')
    gates=table(audit,'gates')
    tbl(['验收项','结论','核验要求'],[[r0['gate'],r0['status'],r0['rule']]for r0 in gates])
    note('放大预算的贡献须与同等风险和固定倍率对照一同判断。执行条件改变会传导至三仓，低于模型资金线不等于无实际风险。本轮保留 MS185EM，规则不变。')
    versions=ids|extra|{q+"-flat":v for q,v in codes0.items()}|{"206C":studyY.ids["206C"]}|read(tests/'protocol.json')['parameters']['detail']['ids']
    tbl(['方案','版本'],[[k,v]for k,v in versions.items()])
    data={m0:{c:{k:book(c,k,m0)['nav'].tolist() for k in keys}for c in costs}for m0 in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS210.html',dashboard(web,data,dates,phases).replace('value="'+win+'">MS','value="'+win+'" selected>MS',1))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='MS207-210@0.1.0',goal='独立趋势阶段、跨币共振与动态总额，入篮段单独否决',official=ids[B],controls=[ids[D],ids[J],ids[E]],registry=versions,winner=win,training=record,verdict=meta,seals=seals,gates=gates,hype_pass=survived,history='已见历史',promoted=False,orders=False,next='核验增量风险预算在保留其他仓额度时的可行性，先解决全部新增先成交的资金缺口'))
    z.write_frozen(cat/'MS210.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS210.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mtz_view.py')),seals=seals))
    print('sealed report',digest(home/'report.md'))
if __name__=='__main__':report()