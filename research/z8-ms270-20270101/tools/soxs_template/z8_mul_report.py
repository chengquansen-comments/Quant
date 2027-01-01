"""Full execution archive for the two-source transmission trial."""
from .z8_mul_audit import *
from .z8_mul_causes import out as causes
from .z8_mul_view import dashboard
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[coverageC,planC,parityC,*stages,fitC,metricsC,pressC,integrated,testsC,familyC,auditC,attrC,parentC,causes]
    assert all(sealed(q)for q in roots)
    doc=['# MS253–256 · 加密退出来源与半导体风险传导'];web=[]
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
    note('MS253P 的原倍率年化是五项中最高的，主压为 457.90%／413.65%，日历回撤为 20.52%／22.69%。相较 MS251B 保住了大部分收益，回撤也更浅，但在有 HYPE 段未过线。仅 MS254C 满足入篮后四格要求，主窗等风险净终值却比正式版低 9.99%／9.38%。按主成本选出正贡献最大的三个区间切回正式后，五项双成本终值都落后。没有晋升建议。')
    note('复用了 MS251B 与 MS252L 原测法。每个候选以自己的三仓库存、在途和已确认成交独立重演。原调拨前参考净值、资金份额时钟和基础申请沿用冻结上游。没有合成母版收益，未采用标作 00d 和 00e 的已撤销日级近似方案，那两项只做了输入准备。')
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
    head('二　哪些风险额度真正转到了半导体')
    note('共同条件是半导体仍有原方向申请，21 和 63 期趋势为正。以已确认卖出净量、原减仓意图二者较小值计量，在压力函数中扣除同期加密买入与当前新增义务。未经确认的卖单不作释放。额外申请首次最多 2.5 个账户百分点，持续时最多 5 点，审批压力不得高于 85%。额度代表可承受的模型损失，不等于可自由划转的现金。')
    note('MS253P 区分普通卖出与明确保护性卖出。以成交价扣除双边费用后对比实持成本，盈利份额留五个共同期，其他常规减仓只留一期，保护性不转。成本比较不含资金费，完整账本包含。普通未盈利是避险代理，无法据此证明减仓意图。')
    note('MS254C 不看卖出盈亏。半导体近五期累计亏损相对之前 21 期均方根乘根号五越大，越少使用旧额度。两核刚结束一期的净亏损分别除以前 21 期均方根，截在 0 至 1 后取小值，五期衰减取峰。同步度约束超过上期已批边际风险的新增。')
    note('MS255J 联合两套限制。MS255R 另按同步度乘半导体走弱度收回存量增强，保留基础申请。前四项沿用 MS251B 双核争用时的第三仓停加及分步回收。MS256L 以 MS252L 为底座，仅转当期盈利份额，按单期同步程度折减，不设额外第三仓主动回收。')
    effects=table(causes,'effects');pairs=table(causes,'pairs')
    for ph in ('actual','post'):
        tbl([periods[ph],'确认净减期','盈利期','普通非正期','保护期','有额度期','折减期','归零期','仍申请期','平均额外申请'],[[name(k),*pair(effects,[(f,'.0f')for f in ('settled','profit','nonprofit','protected','credit','discount','blocked','active')]+[('avgExtra','.3%')],key=k,mode='raw',phase=ph)]for k in variants])
    note('同一天可以卖出不同币种，各类退出次数不能相加。折减期包含最终没有获得半导体增强许可的日期。审批会受到前期成交、旧仓、未平量和资金调拨的连续影响。')
    for ph in ('actual','post'):
        tbl([periods[ph],'参照','申请变化期','批准目标变化期','加密差 U','半导体差 U','第三仓差 U','合计差 U','相对终值'],[[name(k),name(g),*pair(pairs,[('asks','.0f'),('approved','.0f'),('crypto','+,.1f'),('semi','+,.1f'),('third','+,.1f'),('net','+,.1f'),('relative','+.3%')],key=k,ref=g,mode='raw',phase=ph)]for k,g in [('253P',G),('254C',G),('255J','253P'),('255J','254C'),('255R','255J'),('256L',T)]])
    cash=table(attrC,'cash')
    tbl(['原倍率对 MS251B','BTC 差 U','ETH 差 U','SOL 差 U','HYPE 差 U','半导体差 U','第三仓差 U','净差 U'],[[name(k),*pair(cash,[(v,'+,.0f')for v in ('btc','eth','sol','hype','semi','third','net')],ref=G,phase='actual',key=k)]for k in variants])
    head('三　锁定倍率后检验有 HYPE 阶段')
    note('仅用前 813 期按主压成本各自匹配正式版的收益年化波动。每次只改变加密倍率，半导体保持 1.075，重新执行完整三仓账本。最大相对误差 0.5%。后 487 期不改参数。')
    tbl(['开发期','加密倍率','正式波动','原波动','匹配后波动','相对误差','原年化','原回撤'],[[name(k),*pair(stats,[('scale','.5f'),('goal','.3%'),('raw_vol','.3%'),('risk_vol','.3%'),('gap','+.3%'),('raw_cagr','.2%'),('raw_dd','.2%')],key=k)]for k in subjects])
    for ph in ('actual','dual','post','late','native94'):
        tbl([periods[ph]+' · 等风险','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'risk',ph)for k in subjects])
    tbl(['有 HYPE','倍率','终值差','共同 Calmar 差','日历回撤差','主成本','压力成本'],[[name(k),'原倍率'if mode=='raw'else'等风险',*pair(hit,[('relative','+.3%'),('cm_delta','+.4f'),('dd_delta','+.3%')],key=k,mode=mode),*[one(hit,key=k,mode=mode,cost=c)['reasons']or'通过'for c in costs]]for k in variants for mode in modes])
    note('末两列列出未达到正式版的指标。后段仅能否决，不能凭后段表现替换开发期选择。等名义与同预留仅作归因，详见 allocation.csv。')
    head('四　执行顺序和极端压力')
    scenes0=table(pressC,'scenarios');union=table(pressC,'union')
    note('模型压力 100% 发出预警，200% 是本次研究否决线。两者均不能解释为实际强平概率。八种执行环境分别核对 1.3 倍冲击及 1.5 倍固定压力。对照在相同输入、相同倍率下复用核验过的历史路径。')
    for mode in modes:
        tbl(['原倍率' if mode=='raw' else '等风险','综合峰值','固定峰值','综合预警天','超过上限天','延迟年化','延迟回撤','延迟对正式终值'],[[name(k),two(union,'peak','.2%',key=k,mode=mode,phase='actual',type='pressure'),two(union,'peak','.2%',key=k,mode=mode,phase='actual',type='heavy'),*pair(union,[('alerts','.0f'),('over','.0f')],key=k,mode=mode,phase='actual',type='pressure'),*pair(scenes0,[('cagr','.2%'),('dd','.2%'),('relative','+.2%')],key=k,mode=mode,case='single',phase='actual')]for k in subjects])
    tbl(['原倍率对同环境正式版',*['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']],[[name(k),*[two(scenes0,'relative','+.2%',key=k,mode='raw',case=sc,phase='actual')for sc in scenes]]for k in variants])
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
    note('邻档只扰动新增申请及第三仓让位步长，保留交易时钟。各成本按原倍率相对正式版的对数差选正贡献最大的区间并切回正式，完整账户连续重放。滚动 504 期和扩展训练隔离 21 期，每 126 期与正式二选一，比较后 487 期。')
    pb=table(familyC,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('共 1,557 个历史配置，包含本轮五项与十个步长邻档。按区间日收益去重计算 PBO，DSR 以 1,563 次试验修正，计入历史六次中断。滚动检验仅是已见数据的时间切分。')
    tbl(['阶段内配平','区块长度','2.5%','中位','97.5%','两档均正','原倍率修正 DSR'],[[name(k),n,*pair(w,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(w[0]['both']),'.2%'),two(table(auditC,'dsr'),'adjusted','.2%',phase='actual',key=k)]for k in variants for n in (63,126)for w in [pick(ev('sample'),key=k,mode='risk',phase='actual',ref=B,width=n)]])
    parentRows=table(parentC,'checks')
    def off(k,ref,tag):
        rows=pick(parentRows,key=k,ref=ref,phase='actual',case=tag)
        return two(rows,'relative','+.2%') if len(rows)==2 else '正段不足'
    tbl(['原倍率','切回参照','主选撤一','主选撤三','压选撤一','压选撤三'],[[name(k),name(g),*[off(k,g,tag)for tag in ('main1','main3','stress1','stress3')]]for k in variants for g in [G,T]])
    note('切回母版时仍用本次连续运行的实持、在途、压力与额度，未从母版复制库存。列出相对该母版的终值差，主选与压选表示按哪一档成本选出撤销区间。')
    head('六　判定与复核')
    note('原倍率双成本年化至少各增 20 个百分点或日历回撤至少各减 5 个百分点为实质改善线。有 HYPE 阶段须四格全部达标。稳健性检查还保留收益、回撤、事件集中和时序等门槛。缺证不视为通过。')
    tbl(['版本','通过项','未过项','不足项','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(auditC,'verdict')])
    note('关闭新增机制后，MS255R 和 MS256L 两档成本均复现 MS246S 的净值、订单和分钟压力。保证金档位边界检查以数组最大值代替逐项查找最大索引，原公式不变。首轮独立回放与关闭机制复核使用原检验。')
    note('独立前瞻不计作否决或已通过。本文仅报告已见历史模拟，未修改正式登记、仓位检阅或执行。')
    note('保留 MS251B 和 MS252L 两个参照。若再研究，优先检验无 HYPE 阶段的基础风险占用和成交缺口。MS255R 相对 MS255J 在入篮后双成本现金差为零，缺少再加主动收回状态的证据。先固定原来的对照与压力线，避免按入篮后反复选参。')
    parentIds={v['version']:ref0+' '+k+' '+tag for ref0,cfg in read(parentC/'protocol.json')['parameters']['detail']['cases'].items()for k,tags in cfg.items()for tag,v in tags.items()}
    tbl(['方案','版本'],[[k,v]for k,v in (ids|extra).items()]+[[v,k]for k,v in parentIds.items()])
    data={m:{c:{k:book(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS256.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS256-transmission@0.1.0',goal='区分获利减仓、保护退出和双核衰退，验证向半导体传导的风险与收益',official=ids[B],ceiling=limit200,warning=alarm,versions=ids,leaders=leaders,targets={c:targetVol(c)for c in costs},review=audit0,orders=False,promoted=False,history='已见历史',superseded=['00d-plan','00e-daily'],findings='MS253P 的原倍率年化是五项中最高的，主压为 457.90%／413.65%，日历回撤为 20.52%／22.69%。相较 MS251B 保住了大部分收益，回撤也更浅，但在有 HYPE 段未过线。仅 MS254C 满足入篮后四格要求，主窗等风险净终值却比正式版低 9.99%／9.38%。按主成本选出正贡献最大的三个区间切回正式后，五项双成本终值都落后。没有晋升建议。',next='保留 MS251B 和 MS252L 两个参照。若再研究，优先检验无 HYPE 阶段的基础风险占用和成交缺口。MS255R 相对 MS255J 在入篮后双成本现金差为零，缺少再加主动收回状态的证据。先固定原来的对照与压力线，避免按入篮后反复选参。',seals=seals))
    z.write_frozen(cat/'MS256.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS256.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mul_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()
