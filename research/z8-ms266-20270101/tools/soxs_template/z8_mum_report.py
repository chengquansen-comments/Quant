"""Full execution archive for the two-source transmission trial."""
from .z8_mum_audit import *
from .z8_mum_causes import out as causes
from .z8_mum_view import dashboard
from .z8_mum_attribution import at
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[coverageC,planC,parityC,*stages,fitC,metricsC,pressC,integrated,testsC,familyC,auditC,attrC,parentC,causes,at]
    assert all(sealed(q)for q in roots)
    doc=['# MS257–260 · 加密仓下行风险与趋势增强'];web=[]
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
    note('开发期锁定 '+name(leaders[0])+' 和精简对照 '+name(leaders[1])+'。正式版仍为 MS185EM。研究结果不改变调仓或委托。')
    note('四项都没有同时保住母版 MS254C 的原倍率年化和日历最大回撤。MS258R 通过有 HYPE 段四格检验，主窗等风险终值仍比正式版低 10.83%／9.91%。精简版相对联合版达到保留标准，未保住开发期优化代表的表现。按主成本选出的前三大贡献区间切回正式后，四项双成本终值均落后。保留正式 MS185EM。')
    note('每个版本沿用 MS254C 原有方向、持仓资格和资金审批，独立重走三仓库存、在途、成交和资金回收。正式 MS185EM、MS246S、MS251B、MS252L、MS253P、MS254C 作对照。冻结上游调拨前参考净值、资金份额时钟和基础申请，策略未获准交易。')
    note('2021 年 5 月 3 日至 2026 年 12 月 10 日共 1,409 期，前 109 期按正式代理路径过渡。主窗从 2021 年 10 月 6 日共同收盘归一，1,300 期。其中前 813 期开发，后 487 期只作检验。2025 年 9 月 5 日 HYPE 入篮，前后分别为 982 和 318 期。各段仅重置评价高水位。原生合约重叠 94 期另列。所有结果均为已见历史。')
    note('固定 75,000 U 模拟执行，净收益按日复合。年化表示净值指数增长，实收损益单列。主／压成本依次计入手续费、资金费、调拨和借贷成本。原倍率 1.075，日历回撤含周末，Calmar 使用共同收盘回撤。相对终值按同期净值倍数之比减一计算。')
    note('纽约共同收盘及 UTC 20 点加密时钟保持原样。分钟只负责计价、模拟成交和风险核验。加密逐分钟盯市，每条常规路径复核 2,723,100 分钟。半导体和第三仓按日结算损益、按承诺计入压力，不覆盖三仓同步盘中跳空的全部风险。')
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
    head('二　把增强额度留给低风险时段的效果')
    note('开发期主成本下，母版相对正式组合多出的年化方差约 0.041，其中加密贡献约 0.033。加密净现金从原倍率领先 13,698 U，变为配平后落后 8,807 U。由此检验是否可以在维持上涨捕获的同时减少高风险阶段的放大。分仓方差贡献为分仓日损益率与组合日损益率的协方差乘 252，包含仓间联动。')
    note('按当时合格的成分币和未经增强的原倍率申请，计算 63 个可见自然日负对数收益的二阶矩阵 Q。只使用负收益部分，令 v 为申请向量与 Q 构成的二次型平方根，m 为此前最多 63 个共同期 v 的非零均值。BTC 轮换独立。组合的趋势票减其原有滚动中心，截到正负 1 记作 d。只调整 d 为正的部分。')
    note('令 q 等于 m 减 v 后除以两者较大者。MS257V 在 v 高于 m 时将 d 乘 m/v。MS258R 在 v 低于 m 且趋势票为正时，增加正向趋势票乘 q 再乘未用空间 1−d。MS259J 联用互斥两端。MS260L 统一改成 d 乘 m/v 后封顶 1，省去两端的分支及低风险时的第二次趋势判断，保留原时间窗口与状态机。')
    note('空篮、风险为零或无历史对照时不改动。原增强上限 10%，首步最多 2.5 个百分点、同向续步 5 点。原有防守、半导体转移资格和第三仓回收规则继续有效。入篮前不借用 HYPE 数据。等风险时使用同一批原倍率信号，只调整加密申请尺度。')
    eff=table(causes,'effects');vr=table(causes,'variance');sign=table(at,'signed')
    for ph in ('actual','dual','post'):
        tbl([periods[ph],'信号调低期','调高期','状态变化期','批准目标变化期','持仓变化期','平均实际持仓差'],[[name(k),*pair(eff,[('down','.0f'),('up','.0f'),('stateChanges','.0f'),('approved','.0f'),('realized','.0f'),('meanHeld','+.3%')],key=k,mode='raw',phase=ph)]for k in variants])
    note('同一触发可影响后续库存和下一次申请，持仓变化天数不代表独立事件数。表中对照为同倍率 MS254C。')
    tbl(['开发期主压','组合年化方差','加密贡献','半导体贡献','第三仓贡献','上行二阶矩','下行二阶矩'],[[name(k),*pair(vr,[(f,'.5f')for f in ('annualVar','cryptoVar','semiVar','thirdVar','upPower','downPower')],key=k,mode='raw',phase='earlyClean')]for k in subjects])
    head('三　上涨捕获与下行保护')
    note('以下为事后归因。将同一段日期固定按 MS254C 涨跌分组，分别加总每日相对对数收益，再合成相对终值。上行和下行二阶矩另按各版本自身方向拆分，用日收益正部或负部的平方和除以总期数再乘 252。两项同向变化时才列上行占比。不能把该比例解释为利润贡献或胜率。')
    for ph in ('actual','dual','post'):
        tbl([periods[ph]+' · 对 MS254C','上涨日对数差','下跌日对数差','平盘日对数差','相对终值','上行二阶矩差','下行二阶矩差','上行占比'],[[name(k),*pair(sign,[('onWin','+.3%'),('onLoss','+.3%'),('onFlat','+.3%'),('relative','+.3%'),('upPower','+.6f'),('downPower','+.6f'),('upShare','.2%')],ref=G,phase=ph,key=k,mode='raw')]for k in variants])
    note('MS257V 把高风险时的正向增强调低，主窗两档约九成的二阶矩降幅来自上行，日历最大回撤仍略深于母版。MS258R 在低风险时多给增强，入篮后四格达标，但去代理主窗配平终值和回撤均不及母版。')
    cash=table(attrC,'cash')
    tbl(['原倍率对 MS254C','BTC 差 U','ETH 差 U','SOL 差 U','HYPE 差 U','半导体差 U','第三仓差 U','净差 U'],[[name(k),*pair(cash,[(v,'+,.1f')for v in ('btc','eth','sol','hype','semi','third','net')],ref=G,phase='actual',key=k)]for k in variants])
    tbl(['精简检验','参照','净年化差','日历回撤差','Calmar 差','通过保留线'],[['MS260L',name(g),*pair(p,[('dYear','+.3%'),('dDD','+.3%'),('dCM','+.4f')]),'／'.join('是'if one(p,cost=c)['preserved']=='True'else'否'for c in costs)]for g in dict.fromkeys(['259J',leaders[0]])for p in [pick(table(integrated,'pairs'),ref=g,key='260L',phase='actual',mode='raw')]])
    note('保留线逐档限制年化降低不超过 0.5 个百分点、日历回撤加深不超过 0.1 个百分点、共同 Calmar 至少保留 99.5%。相对联合版达标，相对开发期优化代表未达标。')
    head('四　锁定倍率后检验有 HYPE 阶段')
    note('仅用前 813 期按主压成本各自匹配正式版的收益年化波动。每次只改变加密倍率，半导体保持 1.075，重新执行完整三仓账本。最大相对误差 0.5%。后 487 期不改参数。')
    tbl(['开发期','加密倍率','正式波动','原波动','匹配后波动','相对误差','原年化','原回撤'],[[name(k),*pair(stats,[('scale','.5f'),('goal','.3%'),('raw_vol','.3%'),('risk_vol','.3%'),('gap','+.3%'),('raw_cagr','.2%'),('raw_dd','.2%')],key=k)]for k in subjects])
    for ph in ('actual','dual','post','late','native94'):
        tbl([periods[ph]+' · 等风险','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'risk',ph)for k in subjects])
    tbl(['有 HYPE','倍率','终值差','共同 Calmar 差','日历回撤差','主成本','压力成本'],[[name(k),'原倍率'if mode=='raw'else'等风险',*pair(hit,[('relative','+.3%'),('cm_delta','+.4f'),('dd_delta','+.3%')],key=k,mode=mode),*[one(hit,key=k,mode=mode,cost=c)['reasons']or'通过'for c in costs]]for k in variants for mode in modes])
    note('末两列列出未达到正式版的指标。后段仅能否决，不能凭后段表现替换开发期选择。等名义与同预留仅作归因，详见 allocation.csv。')
    head('五　执行顺序和极端压力')
    scenes0=table(pressC,'scenarios');union=table(pressC,'union')
    note('模型压力 100% 发出预警，200% 是本次研究否决线。两者均不能解释为实际强平概率。八种执行环境分别核对 1.3 倍冲击及 1.5 倍固定压力。对照在相同输入、相同倍率下复用核验过的历史路径。')
    for mode in modes:
        tbl(['原倍率' if mode=='raw' else '等风险','综合峰值','固定峰值','综合预警天','超过上限天','延迟年化','延迟回撤','延迟对正式终值'],[[name(k),two(union,'peak','.2%',key=k,mode=mode,phase='actual',type='pressure'),two(union,'peak','.2%',key=k,mode=mode,phase='actual',type='heavy'),*pair(union,[('alerts','.0f'),('over','.0f')],key=k,mode=mode,phase='actual',type='pressure'),*pair(scenes0,[('cagr','.2%'),('dd','.2%'),('relative','+.2%')],key=k,mode=mode,case='single',phase='actual')]for k in subjects])
    tbl(['原倍率对同环境正式版',*['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']],[[name(k),*[two(scenes0,'relative','+.2%',key=k,mode='raw',case=sc,phase='actual')for sc in scenes]]for k in variants])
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
    note('邻档只将相对母版的正向信号改变量调整为 0.8 和 1.2 倍，保留交易时钟。各成本按原倍率相对正式版的对数差选正贡献最大的区间并切回正式，完整账户连续重放。滚动 504 期和扩展训练隔离 21 期，每 126 期与正式二选一，比较后 487 期。')
    pb=table(familyC,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('共 1,569 个历史配置，包含本轮四项与八个邻档。按区间日收益去重计算 PBO，DSR 以 1,575 次试验修正，计入历史六次中断。滚动检验仅是已见数据的时间切分。')
    tbl(['阶段内配平','区块长度','2.5%','中位','97.5%','两档均正','原倍率修正 DSR'],[[name(k),n,*pair(w,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(w[0]['both']),'.2%'),two(table(auditC,'dsr'),'adjusted','.2%',phase='actual',key=k)]for k in variants for n in (63,126)for w in [pick(ev('sample'),key=k,mode='risk',phase='actual',ref=B,width=n)]])
    parentRows=table(parentC,'checks')
    def off(k,ref,tag):
        rows=pick(parentRows,key=k,ref=ref,phase='actual',case=tag)
        return two(rows,'relative','+.2%') if len(rows)==2 else '正段不足'
    tbl(['原倍率','切回参照','主选撤一','主选撤三','压选撤一','压选撤三'],[[name(k),name(g),*[off(k,g,tag)for tag in ('main1','main3','stress1','stress3')]]for k in variants for g in [G,T]])
    note('切回母版时仍用本次连续运行的实持、在途、压力与额度，未从母版复制库存。列出相对该母版的终值差，主选与压选表示按哪一档成本选出撤销区间。')
    head('七　判定与复核')
    note('原倍率双成本年化至少各增 20 个百分点或日历回撤至少各减 5 个百分点为实质改善线。有 HYPE 阶段须四格全部达标。稳健性检查还保留收益、回撤、事件集中和时序等门槛。缺证不视为通过。')
    tbl(['版本','通过项','未过项','不足项','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(auditC,'verdict')])
    note('第一次运行 MS257V 时，旧引擎内部先做前缀重放再重建账本，引发信号索引断言。保留 01-hot 失败记录，未得到成绩。修正 01b-hot 以当次实际账本收盘索引取值后，同参数重跑，逐期核验了原趋势票、滚动中心和获批前申请。关闭新增信号后 MS259J 和 MS260L 在两种成本下均复现 MS254C 的净值、订单与分钟压力。')
    note('独立前瞻不计作否决或已通过。本文仅报告已见历史模拟，未修改正式登记、仓位检阅或执行。')
    note('停止用成分币申请的下行风险水平直接缩放正向趋势票。后续优先拆解实际亏损是在新增成交、原有盈利回吐还是未退出义务期间发生，先估算可避免的损失和错过上涨的代价。保留 MS254C、MS253P 为独立对照，不按后段重新选参。')
    parentIds={v['version']:ref0+' '+k+' '+tag for ref0,cfg in read(parentC/'protocol.json')['parameters']['detail']['cases'].items()for k,tags in cfg.items()for tag,v in tags.items()}
    tbl(['方案','版本'],[[k,v]for k,v in (ids|extra).items()]+[[v,k]for k,v in parentIds.items()])
    data={m:{c:{k:book(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS260.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS260-density@0.1.0',goal='保留趋势增强，降低加密下行风险与等风险收益损失',official=ids[B],ceiling=limit200,warning=alarm,versions=ids,leaders=leaders,targets={c:targetVol(c)for c in costs},review=audit0,orders=False,promoted=False,history='已见历史',failed=['01-hot'],findings='四项都没有同时保住母版 MS254C 的原倍率年化和日历最大回撤。MS258R 通过有 HYPE 段四格检验，主窗等风险终值仍比正式版低 10.83%／9.91%。精简版相对联合版达到保留标准，未保住开发期优化代表的表现。按主成本选出的前三大贡献区间切回正式后，四项双成本终值均落后。保留正式 MS185EM。',next='停止用成分币申请的下行风险水平直接缩放正向趋势票。后续优先拆解实际亏损是在新增成交、原有盈利回吐还是未退出义务期间发生，先估算可避免的损失和错过上涨的代价。保留 MS254C、MS253P 为独立对照，不按后段重新选参。',seals=seals))
    z.write_frozen(cat/'MS260.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS260.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mum_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()
