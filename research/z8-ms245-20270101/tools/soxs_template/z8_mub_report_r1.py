"""MS215 pressure requalification. Chinese decision report, not a production registration."""
from .z8_mub_audit_r1 import *
from .z8_mub_extra import out
from .z8_mub_pool import poolB
from .z8_mub_view import dashboard
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[planB,pressB,perfB,histB,checkB,familyB,walkB,auditB,out,poolB]
    assert all(sealed(q)for q in roots)
    doc=['# MS215 · 三仓历史候选的 200% 压力上限复评'];web=[]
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

    ev=lambda tag:table(perfB,tag)
    main=ev('metrics');conc=ev('concentration');hit=ev('hype');win=ev('windows');test=table(checkB,'checks')
    audit0=read(auditB/'results.json')['results'];pool=table(auditB,'pool');catalog=table(histB,'inventory')
    add=table(walkB,'metrics')
    name=lambda k:'MS'+k
    periods={'actual':'主窗 1,300','dual':'无 HYPE 982','post':'有 HYPE 318','late':'后 487','native94':'原生重叠 94','full':'含代理 1,409'}
    note('结论为保留 MS185EM，不晋升。本次点名的 MS210L、MS210S、MS212O 均未超过更新后的压力上限。三者相对正式版的全段等风险双成本 Calmar 都提高，但同一口径下主窗年化下降，入篮后终值和 Calmar 也分别落后。')
    note('原倍率时扩张改善了收益，配平时Calmar 的改善来自回撤变浅。以 MS210L 为例，压力成本最大回撤从 22.37% 降至 21.43%，超过 20% 的次数从 2 次增至 3 次。入篮后降低的半导体敞口抵消了加密仓的增益。')
    note('主成本／压力成本。终值差是累计终值比减一，未年化。资金压力 100% 起预警，超过 200% 计超限。压力线只改变研究验收，不改变原 80% 和 85% 的审批参数。冲击倍数与资金压力上限是两个量。结果来自已见历史，无法解释为实盘成交或强平概率。')
    head('一　同账本比较')
    note('固定 75,000 U 执行规模，净指数复合。2021-05-03 至 2026-12-10 共 1,409 个共同收益期。前 109 期属于代理，从 2021-10-06 交接收盘归一并重置回撤高水位，按原模拟库存衔接。HYPE 依历史准入从 2025-09-05 共同收盘起生效。')
    note('沿用每版原有纽约共同收盘与 UTC 20 点的日级时钟。小时线不定买卖点，分钟只重排已生成的订单与压力。上游授权冻结，三仓重走实际模拟持仓、在途、审批、资金费、借贷、调拨与报价。两档基础成本 10／30 基点，最大回撤含周末，Calmar 使用共同收盘。')
    note('MS210S 用已准入同类币的 5、20、60 日方向票调整总额。MS210L 还按各币票数在未承诺新增申请中分配。MS212O 在 MS210S 基础上增加新买先成时的订单检查。BTC 轮换保持原规则。三者共用正式版作为对照。')
    fit=table(planB,'fit')
    tbl(['版本','训练倍率','训练波动','相对正式误差','后487期波动','有 HYPE 波动'],[[name(k),*pair(fit,[('scale','.6f'),('trainVol','.3%'),('gap','+.3%'),('lateVol','.2%'),('postVol','.2%')],key=k,mode='risk')]for k in subjects])
    note('等风险用 813 期开发净收益样本标准差，分别在同成本缩小高波动侧的双核心倍率，校准日至 2024-12-31。相对正式波动误差上限 0.5%。原倍率 1.075。入篮后的波动漂移保留，未按留后结果重调。')
    for mode,tag in [('risk','等风险'),('raw','原倍率')]:
        for ph in periods:
            tbl([tag+' · '+periods[ph],'净年化','相对正式终值','日历回撤','Calmar','较低值','索提诺','20% 次数','20% 天数'],[[name(k),*pair(q,[('cagr','.2%'),('relative','+.3%'),('dd','.3%'),('calmar','.3f')]),low(q),*pair(q,[('sortino','.3f'),('n20','.0f'),('d20','.0f')])]for k in subjects for q in [pick(main,mode=mode,phase=ph,key=k)]])
    tbl(['主窗等风险','净值倍数','夏普','10% 次数','15% 次数','最长回撤天数','最差日','尾部 5% 均损','上涨捕获','平均名义','年换手'],[[name(k),*pair(main,[('multiple',',.2f'),('sharpe','.3f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('gross','.2%'),('turn','.2f')],key=k,phase='actual',mode='risk')]for k in subjects])
    tbl(['有 HYPE 四组判断','倍率','相对终值','Calmar 差','回撤差','两档落后项'],[[name(k),tag,*pair(hit,[('relative','+.3%'),('cm_delta','+.3f'),('dd_delta','+.3%')],key=k,mode=mode),'／'.join(one(hit,cost=c,mode=mode,key=k)['reasons']or'通过'for c in costs)]for k in focus for mode,tag in [('raw','原'),('risk','配平')]])
    tbl(['等风险 · 净现金','版本','加密差 U','半导体差 U','第三仓差 U','合计差 U','同预留终值差','等名义终值差'],[[periods[ph],name(k),*pair(ev('allocation'),[('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f'),('sameReserve','+.3%'),('equalNom','+.3%')],key=k,phase=ph,mode='risk')]for ph in ['actual','dual','post']for k in focus])
    note('分仓差额为固定执行规模的累计净现金变化。净值按日复合，二者不直接相加。同预留按候选双核心可用额度重标正式版单位双核心损益，等名义按平均持仓重标，仅作归因。')
    tbl(['主窗等风险','成交率','减仓成交率','费用 U','资金费 U','调拨费 U','第三仓预留','第三仓占用','旧仓未退日'],[[name(k),*pair(ev('execution'),[('fill','.2%'),('sell','.2%'),('costs',',.0f'),('fund','+,.0f'),('transfer',',.0f'),('meanReserve','.2%'),('hold','.2%'),('oldDays','.0f')],key=k,mode='risk',phase='actual')]for k in subjects])
    head('二　200% 上限与执行失灵')
    pressure=table(pressB,'union');cases=table(pressB,'scenarios')
    for mode,tag in [('raw','原倍率'),('risk','配平')]:
        tbl([tag,'1.3 倍峰值','预警日','超限日','1.5 倍峰值','预警日','超限日'],[[name(k),*[two(pressure,c,fmt,test=t,mode=mode,phase='actual',key=k)for t in ['combined','fixed']for c,fmt in [('peak','.3%'),('warning','.0f'),('over','.0f')]]]for k in subjects])
    note('按每档每个执行区间取八种环境的最大占用，再对日期去重。1.3 倍综合冲击取日级审批、已持、在途、同分钟及买入先成交等最大值。1.5 倍为固定执行本金边界。最高压力情景不是强平概率。既有的 80% 与 85% 交易限制不变。')
    sceneTitles=['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']
    for k in focus:
        tbl([name(k),'原倍率相对终值','配平相对终值','配平 Calmar 差','配平回撤差','原倍率1.3峰值'],[[label,two(cases,'relative','+.3%',mode='raw',key=k,phase='actual',case=sc),*pair(cases,[('relative','+.3%'),('cmDelta','+.3f'),('ddDelta','+.3%')],mode='risk',key=k,phase='actual',case=sc),two(cases,'peak','.3%',mode='raw',key=k,phase='actual',case=sc)]for sc,label in zip(scenes,sceneTitles)])
    note('MS210L 用冻结原策略重放，并与已有常规和延迟结果交叉核对。MS210S、MS212O 和正式路径按同日原始账本重新计算各环境的净值和压力，逐项核对原报告。日收益含成本，受阻切换不提前释放旧仓本金。')
    head('三　跨周期与选择偏差')
    def ratioWin(k,width,tail):
        return '／'.join(r['wins']+'/'+r['n'] for c in costs for r in [one(win,key=k,cost=c,phase='actual',mode='risk',width=width,tail=tail)])
    tbl(['等风险窗口','126首端','126末端','252首端','252末端','DSR 修正后'],[[name(k),*[ratioWin(k,n,t)for n in (126,252)for t in (0,1)],two(table(familyB,'dsr'),'adjusted','.4%',key=k,phase='actual')]for k in focus])
    tbl(['等风险 · 贡献段','正段','负段','有效正段','最大正段','前三正段','静态去最佳','静态去前三'],[[name(k),*pair(conc,[('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%'),('removed','+.2%'),('removed3','+.2%')],key=k,phase='actual',mode='risk',group='events')]for k in focus])
    note('窗口按相对正式的共同收盘 Calmar，主压分开，首尾各要求至少 60%。贡献份额按正向相对对数增长计算。静态去段只做收益分解，下一张表是切回正式申请后连续重走持仓、在途和调拨。')
    names0={'remove1-main':'主选撤一','remove1-stress':'压选撤一','remove3-main':'主选撤三','remove3-stress':'压选撤三','low':'0.8 倍强度','high':'1.2 倍强度','expand':'扩展重选','roll':'504 期滚动重选'}
    tbl(['版本','原倍率检验','窗口','相对终值','Calmar 差','日历回撤'],[[name(k),tag,periods[ph],*pair(test,[('relative','+.3%'),('excessCM','+.4f'),('dd','.3%')],key=k,case=case,phase=ph)]for k in focus for case,tag in names0.items()for ph in ['late' if case in ('expand','roll')else 'actual']])
    note('每版各自与正式二选一，训练端用两档较低 Calmar，平局选正式。隔离 21 个共同日，起始使用正式库存，后 487 期每 126 期更新。这是一组单独的历史诊断，不能直接把二选一路径当作新版本。')
    pb=table(familyB,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('原累计家族 1,362 项，加 MS210L 与 MS210S 各两个强度邻档，MS212O 的邻档已包含。每段按主压完整收益向量联合去重，八块上限 20%。DSR 按 1,368 次探索计罚，包括此前两项中断。绝对绩效显著性不能替代增量稳定性。')
    tbl(['区块抽样','长度','主压 2.5% 分位','中位','97.5% 分位','双正比例'],[[name(k),n,*pair(w,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(w[0]['both']),'.2%')]for k in focus for n in (63,126)for w in [pick(ev('sample'),key=k,mode='risk',phase='actual',width=n)]])
    note('按两档相同索引，对等风险相对对数收益同步循环抽块 5,000 次。双正比例仅反映既有历史路径的分布，不是未来获利概率。逐年撤销、固定 63 期贡献组、逐窗结果和全量验收项另存证据表。')
    head('四　历史压力失败项与其他越线版本')
    stats=read(poolB/'results.json')['results']
    note('扫描 '+str(len(catalog))+' 个不同版本记录。初次提取误含 MS129E 的 1.5 倍参数扰动与 MS199-EQ 等额对照，已单独更正。最终按版本编号统计 '+str(stats['candidates'])+' 项，明确有压力验收失败的 '+str(stats['failures'])+' 项，另有 '+str(stats['exceedances'])+' 项在已有压力表越线。后者可能另有淘汰原因，不能认作只因压力被淘汰。')
    note('先核验旧协议和源表哈希，只取相同起止的原倍率指标。历史口径不齐时，保留原数值并先用有 HYPE 段原倍率必要条件排除。旧 upper 将未获批准的目标及新旧第三仓相加，仅保留为诊断。未记录的压力或不一致的训练标尺标为证据不足。旧峰值不能直接解释为八种现代情景压力已全部通过。')
    now=table(poolB,'pool')
    def shown(s):return format(float(s),'.2%')if s else '缺证'
    tbl(['压力验收有失败项','已见综合峰值','原倍率入篮','配平入篮','结果'],[[v['name'],shown(v['pressure']),v['rawHype'],v['riskHype'],v['review']]for v in now if v['reason']=='原验收有压力失败项'])
    note('按同一正式基准，原倍率入篮必要条件排除 '+str(stats['rawFailed'])+' 项，配平再排除 '+str(stats['riskFailed'])+' 项。原倍率过关但旧配平标尺不同的 MS179X、MS195WF、MS196A 用当前开发期重新配平。MS178D 作为同源对照单列，不算入压力复评池。')
    tbl(['补充匹配','窗口','终值差','Calmar 差','日历回撤差','训练波动误差'],[[name(k),periods[ph],*pair(add,[('relative','+.3%'),('cmDelta','+.3f'),('ddDelta','+.3%'),('gap','+.3%')],key=k,phase=ph,mode='risk')]for k in extraKeys for ph in ('actual','dual','post')])
    hist=table(out,'union')
    tbl(['MS179X','口径','峰值','预警日','超限日'],[[label,title,*pair(hist,[('peak','.3%'),('alerts','.0f'),('over','.0f')],mode=mode,test=group)]for mode,label in [('raw','原倍率'),('risk','配平')]for group,title in [('pressure','综合'),('heavy','固定本金')]])
    note('MS179X 是压力复评池中唯一入篮段四组均不落后的版本。配平后全段终值高 2.08%／3.93%，但日历最大回撤加深 0.36／0.37 个百分点，Calmar 少 0.233／0.111。252 期压力成本末端对齐仅胜 2/5，延迟后两档 Calmar 仍落后。该项是历史池筛选后补做的检查，不构成独立前瞻。')
    head('五　处置与复核')
    note('MS210L 权衡后列为回撤观察项，MS210S 用于检验删去配比信号后的简化效果，MS212O 留作执行观察，MS179X 留作跨阶段收益观察。没有自动修改策略、检阅、委托或资金。首次汇总脚本误将两档压力的分行表按分列读取，已修正并复用原始输入，失败记录保留。')
    tbl(['方案','通过','未过','不足','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(auditB,'verdict')])
    tbl(['方案','研究版本'],[[k,v]for k,v in (refs|extra|{k:'Z8.MS'+k+'-MS215risk@0.1.0'for k in extraKeys}).items()])
    data={m:{c:{k:normal(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    for m in modes:
        for c in costs:data[m][c]['179X']=load(fp(walkB,c,'179X',m))['nav'].tolist()
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS215.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS215-review200@0.1.0',official=refs[B],ceiling=2.,warning=1.,hypothesis='扩大风险容忍能否恢复被否决的组合',comparisons=refs,verdict=audit0['focus'],pool=stats,orders=False,promoted=False,history='已见历史',next='保留正式版，单列跨周期失效和延迟风险，避免按短窗重选。',seals=seals))
    z.write_frozen(cat/'MS215.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS215.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mub_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()