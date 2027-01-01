"""MS203–206 internal redeployment study. Historical evidence only."""
from .z8_mty_audit import *
from .z8_mty_delay import lag
from .z8_mty_trace import diag
from .z8_mty_view import dashboard
from html import escape

def output(path,body):
    v=body.encode('utf-8')
    if path.exists():assert path.read_bytes()==v
    else:atomic_write(path,v)

def report():
    roots=[coverage,lag,plan,*stages,matched,stress,tests,metrics,audit,diag]
    assert all(sealed(p)for p in roots)
    win=selected();record=results()
    meta=read(audit/'results.json')['results']
    doc=['# MS203–206 · 固定申请总额、盈利承接与自然调仓'];web=[]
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
    tbl(['可见条件','真值期','假值期','真值分段','有 HYPE 真值期'],[[lab,*[two(ct,'n','.0f',key=tag,side=i)for i in (1,0)],two(ct,'episodes','.0f',key=tag,side=1),two(ct,'post','.0f',key=tag,side=1)]for tag,lab in [('positive','残差势能为正'),('profit','合格腿有浮盈'),('sold','持有腿净卖出'),('joint','已卖出且有浮盈正势能腿'),('rising','原申请增加'),('winner','持有盈利且残差为正'),('twoNew','两腿以上原申请同时增加')]])
    note('覆盖用正式版模拟库存。至少一腿满足即计一期，真值与假值可以在不同币上并存，间隔超过21期计新段。信号用实际可见的日线，上市前无补价，成员未获准时不参与比较。原生 BTC 申请、加密持有资格、半导体基础授权、第三仓选标和执行规则沿用正式定义。')
    note('MS203X 将获准币的申请配比向下行风险贡献平价移动。MS203R 使用独立势能，过去 63 日估计币价对 BTC 的线性敏感度，最近 20 日残差之和除以残差平方和的平方根，取双曲正切。原配比乘以势能的指数值后归一化。以上只控制同组币内部竞争。')
    note('MS204P 沿用 R，接收方须保持连续申请、实际持有且残差势能为正，新增不超过浮盈除以 52%。MS204F 再限制出让方的额度不超过上个共同收盘以来净卖出的数量按现价计值。MS205N 从 F 出发，出让方和接收方再分别受原申请自然下降和上升量限制。MS205G 从 P 出发，出让方只用当日较上一期多申请的部分。')
    note('MS206L 继承 G 的新增额度限制，取消接收方盈利、原持有和正势能条件，直接按势能分配。MS206C 将势能分数换成各币对组合下行二阶矩的边际贡献取负，再除以组合二阶矩，不再用残差。方向和持有资格沿用原规则。所有版本同一公式覆盖两币和三币，空篮与单币不转配。')
    note('对目标配比差只取四分之一。单币相对原额最多偏移 25%，首次占篮子最多 2.5 个百分点，连续同向较上次实际偏移最多多 5 点。信号失效恢复原申请。出让额不超过原申请扣除同向库存和在途后的余量。两端均按比例缩到供需中较少的一侧，若下行二阶矩增加，沿转配方向等比例缩至不超过原风险，无解则保留原配比。额度不提前预支。')
    note('逐日核对的总量是审批前的同日基础申请。BTC 不参加转配。后续审批、报价和成交会反馈到仓位和账户，最终总敞口可能有差异。固定上游份额和保护时钟，保留三仓完整执行反馈。等额、MS188D、MS189R 只作参照。')
    eng=dict(zip(active,policy.labels))
    for n,group in enumerate(groups):
        tbl([['第一轮 · 等额配对','第二轮 · 盈利承接','第三轮 · 自然调仓','第四轮 · 精简'][n],'规则','开发低 Calmar','去代理低 Calmar','无 HYPE 终值差','有 HYPE 终值差','后487期终值差'],[[name(k),eng[k],low(stats,'risk_cm',key=k),low(main,key=k,phase='actual',mode='risk'),*[two(direct,'relative','+.3%',key=k,phase=ph,mode='risk')for ph in ('dual','post','late')]]for k in group])
    note('各轮组内开发代表依次为 '+ '、'.join(name(k)for k in record['groups'])+'。先按开发原及配平常规1.3倍缺口少、匹配合格、1.5倍相对正式缺口增量少，再按双档较低配平 Calmar、原 Calmar 和配平索提诺排序。首位为 '+name(record['top'])+'。原及配平两档各保留最优项99.5% Calmar、年化少不超过0.5点、回撤加深不超过0.1点且安全排序一样才优先选C、L。未按后段重选。')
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
    head('三　风险上限与实际接替')
    note('三币中，降低单一资产风险占比和降低组合回撤是两个不同的检验。以下计算三币都获准时，当日最大单币下行风险贡献的中位和95分位。以主成本的原倍率申请作横向比较。')
    def tail(k):
        x=path('main',k)['allocationX'][982:]
        sigma=features('main')['cov'][982:]
        exposures=x[:,:,0];valid=np.all(exposures>1.e-10,axis=1)
        def values(w):
            marginal=w*np.einsum('nij,nj->ni',sigma,w)
            series=(marginal.max(1)[valid]/marginal.sum(1)[valid])
            return [format(v,'.3%') for v in np.quantile(series,[.5,.95])]
        return [name(k),int(sum(valid)),*values(exposures),*values(x[:,:,1])]
    tbl(['方案','三币期数','调整前中位','调整前95分位','调整后中位','调整后95分位'],[tail(k)for k in active])
    shifts=ev('changes');roll=table(lag,'flow')
    def portion(v,col):
        return '／'.join(format(float(x[col])/float(x['donate']),'.2%')if float(x['donate'])>1.e-10 else '无'for c in costs for x in [one(v,cost=c)])
    for ph in ('actual','dual','post'):
        tbl([phases0[ph]+' · 原倍率','有新增期','有调低期','可用占拟释放','实际增加申请占拟释放','日均净减少','下行风险前','下行风险后'],[[name(k),*pair(q,[('up','.0f'),('down','.0f')]),portion(rr,'available'),portion(rr,'accepted'),two(q,'cash','.6%'),*pair(q,[('riskBefore','.3%'),('riskAfter','.3%')])]for k in active for q in [pick(shifts,key=k,mode='raw',phase=ph)]for rr in [pick(roll,key=k,phase=ph)]])
    note('可用与增加量以决策时点前后各腿申请衡量，尚未经过最终风控及挂单。风险为历史下行二阶矩的单日组合均方根，无年化。旧仓未平和在途不提前释放。等额以及 MS188D、MS189R 是既有或结构参照，不套用本轮额外预算约束。')
    members=ev('members')
    tbl(['有 HYPE 原倍率','标的','原申请占比','新申请占比','下行贡献前','下行贡献后','增加期数','原有申请期数'],[[name(k),q['leg'],*[format(float(q[field]),'.2%')for field in ['prior','next','risk0','risk1']],q['increase'],q['eligible']]for k in active for q in pick(members,key=k,phase='post',cost='main',mode='raw')])
    note('上表取主成本，分币风险贡献用全段各期原始或新申请对各自组合的下行二阶矩贡献求和，再按该段矩总量归一。资格以同一原始申请为准，不能通过残仓续持。另见按日清单。')
    effects=table(diag,'totals')
    for ph in ('actual','post'):
        tbl(['原倍率 · '+phases0[ph],'配对期数','分段数','累计单边申请 U','批准方向同向期','模拟持仓同向期','加密差 U','半导体差 U','第三仓差 U','总净差 U'],[[name(k),*pair(effects,[('count','.0f'),('clusters','.0f'),('amount',',.0f'),('approved','.0f'),('inventory','.0f'),('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('net','+,.0f')],key=k,phase=ph)]for k in active])
    note('配对期是申请变化日。分段以间隔超过 21 期划分。累计申请为转入额逐日累加。批准与持仓同向指相对正式版三币目标或持仓偏差与申请转配向量的内积大于零。这两列包含先前库存反馈，不能解释成订单成交率。U 为固定执行规模净额。')
    effects=table(diag,'pairs')
    tbl(['原倍率事后归因','旧版','配对版','旧版对正式','配对版对正式','新旧相对变化'],[[phases0[ph],name(q['previous']),name(k),*pair(effects,[('prior','+.4%'),('current','+.4%'),('change','+.4%')],key=k,phase=ph)]for ph in ['actual','dual','post']for k in ['203X','203R','204F']for q in [one(effects,phase=ph,cost='main',key=k)]])
    note('对照上轮相近信号的原倍率路径。配对同步改变了未获承接时的减量、风险边界和连续步长记忆。不能把新旧全部差额归因给单一变化。以下为转配后 1、5、20 期接收币与出让币的价格收益差，按配对申请额加权。只保留该段内观察完整者，重叠且未扣费，不能直接换算成净收益。')
    outlook=table(diag,'outcomes')
    tbl(['阶段','方案','1期','5期','20期','20期观察数'],[[phases0[ph],name(k),*[two(outlook,'weighted','+.3%',phase=ph,key=k,periods=n)for n in [1,5,20]],two(outlook,'n','.0f',phase=ph,key=k,periods=20)]for ph in ['dual','post']for k in active])
    tbl(['等风险对母版','方案','加密差 U','半导体差 U','第三仓差 U','合计 U','同预留终值差','等名义终值差'],[[phases0[ph],name(k),*pair(allocation,[('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f'),('sameReserve','+.3%'),('equalNom','+.3%')],ref=B,key=k,phase=ph,mode='risk')]for ph in ['actual','late','post']for k in active])
    tbl(['后487期对正式','版本','加密差 U','半导体差 U','第三仓差 U','合计 U','预留平均差'],[[tag,name(k),*pair(allocation,[('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f'),('deltaReserve','+.3%')],ref=B,key=k,phase='late',mode=m0)]for m0,tag in [('raw','原倍率'),('risk','配平')]for k in [D,J,win]])
    note('金额为固定规模净贡献之和。相同预留以候选逐日可用核心金额乘参照单位核心净收益并保留参照第三仓净贡献。等名义按各仓平均持有量重标，残差与逐日对数终值归因见 allocation.csv。两项只作事后归因。')
    tbl(['原倍率去代理','净值倍数','10% 次数','15% 次数','最长回撤天数','最差日','尾部5%日均损','上涨捕获','夏普','平均名义','年换手'],[[name(k),*pair(main,[('multiple',',.1f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.2f'),('gross','.2%'),('turn','.2f')],mode='raw',phase='actual',key=k)]for k in shortkeys])
    tbl(['原倍率去代理','成交率','减仓成交率','费用 U','资金费 U','调拨费 U','第三仓平均预留','实际平均占用','旧仓未退日'],[[name(k),*pair(execution,[('fill','.2%'),('sell','.2%'),('costs',',.0f'),('fund','+,.0f'),('transfer',',.0f'),('meanReserve','.2%'),('hold','.2%'),('oldDays','.0f')],key=k,ref=D if k==B else B,phase='actual',mode='raw')]for k in shortkeys])
    head('四　极端冲击与执行失灵')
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
    note('累计 1,330 条旧路径，加 8 项和 2 邻档，共 1,340 条记录。主压净收益联合去重。历史中断两项另计入 DSR 惩罚，按 1,342 次修正。历史族 PBO 用原倍率较低 Calmar，未逐折重新生成规则。配平组使用已锁定的开发倍率，均仅作诊断。本轮锁定对象去代理自相关修正 DSR 为 '+two(ds,'adjusted','.4%',phase='actual',key=win)+'。绝对表现强不等于相对增量可靠。')
    bs=ev('sample')
    tbl(['等风险参照','阶段','抽块长度','2.5% 分位','中位','97.5% 分位','双档均正比例'],[[name(g),phases0[ph],n,*pair(v,[('low','+.3%'),('mid','+.3%'),('high','+.3%')]),format(float(one(v,cost='main')['both']),'.2%')]for g in (B,D)for ph in ('actual','late','post')for n in (63,126)for v in [pick(bs,key=win,mode='risk',ref=g,phase=ph,width=n)]])
    note('两成本同时抽取相同位置的连续相对对数收益块，循环5,000次。区间是给定路径的经验分位数，未重新优化模型。实际收益对照的标准误不应按独立日收益估计。')
    gates=table(audit,'gates')
    tbl(['验收项','结论','核验要求'],[[r0['gate'],r0['status'],r0['rule']]for r0 in gates])
    note('分配机制能否提高收益取决于被减持币的相对机会成本、承接资格和三仓反馈。不能凭相关性本身断定应当减仓。本轮保留 MS185EM，规则不变。')
    versions=ids|extra|read(tests/'protocol.json')['parameters']['detail']['ids']
    tbl(['方案','版本'],[[k,v]for k,v in versions.items()])
    data={m0:{c:{k:book(c,k,m0)['nav'].tolist() for k in keys}for c in costs}for m0 in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS206.html',dashboard(web,data,dates,phases).replace('value="'+win+'">MS','value="'+win+'" selected>MS',1))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='MS203-206@0.1.0',goal='总额固定、盈利承接、自然调仓，入篮段单独否决',official=ids[B],controls=[ids[D],ids[J],ids[E]],registry=versions,winner=win,training=record,verdict=meta,seals=seals,gates=gates,hype_pass=survived,history='已见历史',promoted=False,orders=False,next='检查同一币对在不同阶段的价格响应和成交后净收益是否一致'))
    z.write_frozen(cat/'MS206.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS206.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mty_view.py')),seals=seals))
    print('sealed report',digest(home/'report.md'))
if __name__=='__main__':report()