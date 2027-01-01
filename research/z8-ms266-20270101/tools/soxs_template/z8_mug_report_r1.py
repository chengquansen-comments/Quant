"""Four-round MS233–236 study. Frozen, user-prioritised raw net returns and drawdowns."""
from .z8_mug_audit import *
from .z8_mug_bridge import bridgeC
from .z8_mug_episode import at
from .z8_mug_ablate_summary import probe
expanded=home/'15-expanded'
from .z8_mug_view import dashboard
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[coverageC,planC,parityC,*stages,fitC,metricsC,pressC,integrated,testsC,familyC,auditC,attrC,bridgeC,probe,at,expanded]
    assert all(sealed(q)for q in roots)
    doc=['# MS233–236 · 半导体风险预留与滚动抵扣'];web=[]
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
    note('保留正式 MS185EM。开发段锁定 MS234A 与精简对照 MS236L。MS234A 在原倍率 1.075 下年化最高，较 MS231J 提高 6.31／5.91 个百分点，日历最大回撤加深约 0.03／0.09 个百分点。两项机制联用时，回撤更浅，原倍率年化却低于母版。')
    note('有 HYPE 段，MS234A 原倍率终值领先正式版 0.31%／0.68%，日历回撤较浅。但共同收盘 Calmar 较低，配平终值落后 2.54%／1.82%。本轮五项都未过四组底线。')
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
    note('以 MS231J 为母版，原逻辑先逐币生成申请。随后用一个正乘数同时调整已获准的同类币，BTC 轮换申请不受该乘数影响。当前账本的加密持有资格与币间比例保持不变。双核原增强、第三仓回收时钟、2.5 点缓冲及硬审批全部沿用。最终持仓和后续申请可能因在途、成交和浮盈反馈不同而分化。')
    support0=table(coverageC,'support')
    tbl(['覆盖条件','满足期','不满足期','分段数','有 HYPE 满足期'],[[label,*[two(support0,'n','.0f',condition=tag,side=i)for i in [1,0]],two(support0,'clusters','.0f',condition=tag,side=1),two(support0,'post','.0f',condition=tag,side=1)] for tag,label in [('positive','抵扣后票数正'),('negative','抵扣后票数负'),('expand','母版总额超过基础'),('cool','额度扩张且净票负'),('warm','额度扩张且净票正'),('capacity','原预留压力低于85%'),('blocked','不低于85%'),('heavy','压力在75%和95%之间'),('sector','有半导体申请')]])
    note('覆盖仅统计基础成分币需求为正的决策期。票数和母版扩张来自冻结输入，压力覆盖取 MS213A 旧账本。相邻满足间隔超过 21 期计下一段。')
    note('第一轮 MS233P。半导体基础风险按 1.25 倍预估。用 MS231J 币间比例和上游未增强总额，计入开场持有、上期义务、净额和在途，同向取大、冲突方向叠加。按 1.3 倍冲击估计压力 P。成分币超过基础总额的部分只放行 max(0,1−P/0.85)。预留本身不把钱直接划给半导体。')
    note('第二轮 MS234A。沿用 MS213A 的 5、20、60 日方向票，对准入成员等票平均，减去此前最多 63 个共同决策的基础申请加权均票。结果截到正负 1，乘 10% 形成加密成分币总额相对母版的目标偏移。首步最多 2.5 点，延续同向最多 5 点，反向不继承旧增强。空篮重置。无额外行业预留。')
    note('第三轮 MS235C 先抵扣，再按 MS233P 限制净增强。MS235J 在此基础上增加 MS213A 的 80% 提交复核，开场库存与在途合计和当前库存取严，未成交旧单继续占用。提交上限仅收紧买入。')
    note('第四轮 MS236L。保留半导体预留，取消独立方向偏移状态和额外提交复核。只在抵扣后的票数为负时进一步削减既有正增强，最低归零。沿用母版的原始增减仓时钟，不能独立新建仓位。')
    note('初次输入核对发现 11 个美股提前收盘日，两边日期不相等。00-input 保留失败记录。00b-input 逐日复核早收盘使用上一个可见加密日，完全沿用历史时钟。两组准入面板、方向票与 MS213A 的均票均已核对。该次核对没有运行候选。')
    totals=table(attrC,'totals');cash=table(attrC,'cash');pairs=table(integrated,'pairs');eff=table(integrated,'effect');cross=table(integrated,'cross')
    tbl(['主窗原倍率','较基础增加期','较基础下降期','成分币平均申请','成分币平均持有','四币手续费 U','资金费 U'],[[name(k),*pair(totals,[('plus','.0f'),('minus','.0f'),('avgGross','.2%'),('actual','.2%'),('fees',',.0f'),('funding','+,.0f')],key=k,phase='actual')]for k in variants])
    tbl(['相对本账本原申请','放大期','压低期','正增强受限期','平均压低额','额外提交缩量次数','涉及日数','对 MS231J 净现金差 U'],[[name(k),*pair(eff,[('up','.0f'),('down','.0f'),('reserve','.0f'),('suppression','.3%'),('rejected','.0f'),('queueDays','.0f'),('net','+,.1f')],mode='raw',key=k,phase='actual')]for k in variants])
    for ph in ('actual','post'):
        tbl([periods[ph]+' · 对 MS231J','BTC 差 U','ETH 差 U','SOL 差 U','HYPE 差 U','半导体差 U','第三仓差 U','净差 U'],[[name(k),*pair(cash,[(v,'+,.0f')for v in ('btc','eth','sol','hype','semi','third','net')],ref=G,phase=ph,key=k)]for k in variants])
    note('四币按逐笔成交和逐分钟资金费、持有数量重建，每日与加密净额核对。BTC 申请未改变，最终净额可因组合资金审批而变化。金额按固定执行规模累计，不能直接相加到指数收益。')
    tbl(['原倍率对 MS231J','仅预留','仅抵扣','收盘联合','交互差','订单复核增量','完整联合','精简'],[[periods[ph],*pair(cross,[(key,'+.3%')for key in ('reserve','center','combined','interaction','order','joint','lean')],mode='raw',phase=ph)]for ph in ['actual','dual','post','late','native94']])
    note('上表按相对对数增长计算。交互差为收盘联合减去两个单项之和，订单增量为完整联合减收盘联合。交互同时包含两条路径上审批和后续实仓差异。')


    note('MS234A 对 MS231J 主窗原倍率净现金多 5,949／6,020 U。SOL 分腿多 6,848／6,126 U，部分被其他腿抵消。按自然阶段分布看，入篮后 ETH、SOL、HYPE 都有正贡献。MS235C 对母版则少 13,091／11,830 U，主要来自加密腿。')
    tbl(['原倍率主窗','参照','年化差','回撤差','Calmar 差','年换手差','双成本保留判据'],[[name(v['key']),name(v['ref']),*pair(q,[('dYear','+.3%'),('dDD','+.3%'),('dCM','+.3f'),('turn','+.2f')]),'通过' if all(r['preserved']=='True'for r in q)else'未过']for v in pick(pairs,cost='main',phase='actual',mode='raw')for q in [pick(pairs,key=v['key'],ref=v['ref'],phase='actual',mode='raw')]])
    note('MS236L 去掉方向状态后，结果几乎与仅预留版相同。对 MS235J 年化提高 3.48／2.65 个百分点，但回撤加深约 0.13／0.12 个百分点。对开发锁定的 MS234A 回撤有所改善，年化却少 18.80／16.92 个百分点。未过精简门槛。')
    note('精简保留要求两档年化降幅不超过 0.5 个百分点、回撤加深不超过 0.1 个百分点、Calmar 至少保留 99.5%。表中对所有配对统一展示，精简版同时对照联合版和训练锁定代表。')
    head('三　固定正式风险目标和有 HYPE 四项验收')
    tbl(['版本','原倍率训练波动','配平加密基础倍率','配平训练波动','相对正式误差','有 HYPE 波动'],[[name(k),*pair(stats,[('raw_vol','.3%'),('scale','.5f'),('risk_vol','.3%'),('gap','+.3%')],key=k),two(main,'vol','.2%',key=k,phase='post',mode='risk',ref=B)]for k in subjects])
    note('正式版倍率固定 1.075，原开发期 813 个共同收益的样本波动率按 252 年化。主压两档目标分别为 63.587% 与 63.854%。各候选及两母版只用开发期调整加密基础倍率，半导体锁在 1.075，区间 0.80 至 1.25，至多六次，绝对相对误差须在 0.5% 内。保持完整资金流与交易限制，不按后段反向调节。低波动对照允许向上配平。')
    for ph in ['actual','dual','post','late','native94']:
        tbl([periods[ph]+' · 固定等风险','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'risk',ph)for k in subjects])
    tbl(['有 HYPE 四格','倍率','相对终值','Calmar 差','回撤差','未达项'],[[name(k),tag,*pair(hit,[('relative','+.3%'),('cm_delta','+.3f'),('dd_delta','+.3%')],key=k,mode=mode),'／'.join(one(hit,cost=c,mode=mode,key=k)['reasons']or'通过'for c in costs)]for k in variants for mode,tag in [('raw','原'),('risk','配平')]])
    tbl(['去代理主窗 · 原倍率','同预留终值差','等名义终值差','名义残差'],[[name(k),*pair(ev('allocation'),[('sameReserve','+.3%'),('equalNom','+.3%'),('nomResidual','.2e')],key=k,ref=B,phase='actual',mode='raw')]for k in variants])
    note('同预留和等名义只作归因。使用候选可用核心金额重标正式核心净损益，等名义则按各仓平均持有量重标。均不替代正式波动匹配。')
    peaks=table(integrated,'peaks');legs=table(at,'legs')
    tbl(['入篮后原倍率','主成本共同高点','主成本共同低点','共同最大回撤','日历最大回撤','共同 Calmar'],[[name(k),one(peaks,key=k,mode='raw',phase='post',cost='main')['high'],one(peaks,key=k,mode='raw',phase='post',cost='main')['trough'],*pair(peaks,[('commonDD','.3%'),('calendarDD','.3%'),('calmar','.3f')],key=k,mode='raw',phase='post')]for k in subjects])
    tbl(['5月11日至18日对正式','BTC','ETH','SOL','HYPE','半导体','第三仓','对数差合计'],[[name(k),*pair(legs,[(key,'+.3%')for key in ('btc','eth','sol','hype','semi','third','log')],phase='may',key=k,ref=B)]for k in subjects])
    note('MS234A 在 2026-05-11 的成分币总申请较本账本母版高约 7.6%。至 05-18，SOL 对数收益差为 −0.219%／−0.229%，贡献了这段相对损失的大部分。该段按观察到的共同收盘回撤选取，属于事后归因。正式日历高低点还包括周末，因此整体日历回撤与共同回撤的排序可以相反。')
    head('有 HYPE 段的资金与回报差异')
    note('下表按各仓日收益差分摊当天相对对数增长。三仓对数差相加再取指数减一，得到终值差。分仓贡献包含后续重定目标与实际库存的反馈。')
    bridge=table(bridgeC,'attribution')
    for k in ['235J',*leaders]:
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
    note('邻档只扰动单项预留折扣或滚动方向幅度。各成本独立选原倍率下最有利区段，切回正式申请并从头重走账户。缺少足够正贡献段时不强行撤销。滚动 504 期和扩展训练隔离 21 期，每 126 期与正式二选一，平局选正式，列出后 487 期累计终值差。')
    pb=table(familyC,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('预注册家族为历史 1,461 条、本轮五项和十条邻档。按两成本共同去重后计算，DSR 按 1,481 次计入历史五次中断。扩展口径加入三条事后机制对照与一次辅助检验中断惩罚，DSR 按 1,485 次计算。14-ablation 把嵌套回放的调用次数误作共同收益期数。14b-ablation 改用原账本决策序号，核对区间覆盖和实际撤回倍率。原始候选回放一直使用决策序号。辅助回放完成后，汇总接口请求了没有保存的换手字段。14c-ablation 直接核对 14b 的归因净值和日历回撤，未推算缺失的辅助换手。')
    tbl(['阶段内配平','区块长度','2.5%','中位','97.5%','两档均正','原倍率修正 DSR'],[[name(k),n,*pair(w,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(w[0]['both']),'.2%'),two(table(auditC,'dsr'),'adjusted','.2%',phase='actual',key=k)]for k in variants for n in (63,126)for w in [pick(ev('sample'),key=k,mode='risk',phase='actual',ref=B,width=n)]])
    note('同位置同步循环抽块 5,000 次。两档均正为既有主窗相对终值的重抽样比例，不是前瞻获利概率。')
    head('辅助检验　拆分额外预留、方向票与集中贡献')
    ab=table(probe,'effect');ep=table(expanded,'pbo')
    note('看到原倍率结果后补做的原倍率归因，不参与代表选择。将预留中的行业估算从 1.25 改回 1，保留相同的 85% 压力折扣。另将滚动均票置零，隔离当期方向票与均票抵扣。表中正号表示移除该机制后更好。')
    tbl(['控制','区间','对原版本终值差','年化','回撤','Calmar 差'],[[label,periods[ph],*pair(ab,[('relative','+.3%'),('cagr','.2%'),('dd','.3%'),('excessCM','+.3f')],key=k,ref=ref,phase=ph)]for k,label,ref in [('P100','MS233P 不加额外25%','233P'),('C100','MS235C 不加额外25%','235C'),('uncentered','MS234A 不减滚动均票','234A')]for ph in ('actual','dual','post')])
    tbl(['234A 切回231J','对母版终值差','对母版Calmar差'],[[label,*pair(ab,[('relative','+.3%'),('excessCM','+.3f')],key=k,ref=G,phase='actual')]for k,label in [('main1','主选最大'),('stress1','压选最大'),('main3','主选前三'),('stress3','压选前三')]])
    tbl(['扩展口径','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(ep,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(ep,phase=ph,n=8)]])
    note('MS235C 只取消额外行业预留、保留通用压力折扣后终值回升 0.86%／0.80%，仍落后仅抵扣版。取消 MS234A 的滚动均票后，主窗终值略有上升，回撤加深 0.46／0.19 个百分点，有 HYPE 段终值则下降 1.19%／1.09%。')
    head('六　验收和版本')
    note('原倍率年化和日历回撤均胜正式版仅是优先观察条件。实质改善要求两档年化各增至少 20 个百分点或回撤各减至少 5 个百分点。配平后收益、风险、入篮表现、滚动重选、集中度和其余审查另行保留。')
    tbl(['版本','通过项','未过项','不足项','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(auditC,'verdict')])
    note('完整联合版和精简版干预归零时，主压两档的净值、订单和分钟压力复现 MS231J。合成输入覆盖空篮到五成员、未就绪成员、库存变化和 6,160 次排列。历史账本只使用原有可见成分。模拟委托不等同真实成交。')
    note('固定波动标尺使旧版的配平收益与早期横向研究数字不同。独立前瞻不计分亦不作否决。所有结果均为历史模拟，未修改正式检阅、仓位、订单或真实资金。')
    tbl(['方案','版本'],[[k,v]for k,v in (ids|extra|read(probe/"results.json")["results"]["versions"]).items()])
    data={m:{c:{k:book(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS236.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS236-blend@0.1.0',goal='半导体预留与滚动票抵扣，MS231J原成分结构，原倍率及固定正式风险',official=ids[B],ceiling=limit200,warning=alarm,versions=ids,leaders=leaders,targets={c:targetVol(c)for c in costs},review=audit0,orders=False,promoted=False,history='已见历史',failure=digest(home/'00-input/failed_run.json'),interruption=digest(home/'14-ablation/failed_run.json'),next='保留MS234A观察。优先核查统一方向票增强的风险集中与退出路径，不据5月事件调参。',seals=seals))
    z.write_frozen(cat/'MS236.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS236.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mug_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()