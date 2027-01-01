"""MS216–MS220. Read-only raw-priority report and interactive comparison."""
from .z8_muc_fit_r2 import *
from .z8_muc_explain import obs
from .z8_muc_view_r1 import dashboard
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[coverageC,planC,home/'00-parity',parityC,home/'01b-independent',home/'02-replace',home/'03-competition',home/'04-lean',home/'05-match',*stages,fitC,pressC,metricsC,testsC,familyC,auditC,attrC,obs]
    assert all(sealed(q)for q in roots)
    doc=['# MS216–220 · BTC 独立风险单元与三仓组合'];web=[]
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
    note('保留正式 MS185EM。八个新方案均未通过有 HYPE 段的四组底线。按原倍率，MS195WF 的双成本年化在所有比较版本中最高。新增独立 BTC 的版本中，MS216W 主成本年化最高，MS217W 压力成本略高，两者均不及 MS195WF 原版。')
    note('固定 75,000 U 执行，净收益指数复合。2021-05-03 至 2026-12-10 共 1,409 个共同收益期。前 109 期代理按原路径预热与交接，2021-10-06 归一后启用 BTC 独立单元，从下一期计收益。主窗 1,300 期，HYPE 在 2025-09-05 获准入篮。各段都重置评价高水位，库存和资金状态连续。')
    note('左为主成本，右为压力成本。1.075 原倍率的净年化和含周末的日历最大回撤优先。Calmar 分母是共同收盘回撤，较低值取两档较小者。终值差是该区间的净值倍数之比减一，不是年化。日线确定交易意图，UTC 20 点与纽约共同收盘沿用原时钟，分钟只用于执行和压力。')
    head('一　原倍率收益、回撤和尾部损失')
    def row(k,mode,ph):
        q=pick(main,key=k,phase=ph,mode=mode,ref=B)
        return [name(k),*pair(q,[('cagr','.2%'),('dd','.3%'),('n20','.0f'),('d20','.0f'),('calmar','.3f')]),low(q),two(q,'relative','+.3%')]
    for ph in periods:
        tbl([periods[ph]+' · 原倍率','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'raw',ph)for k in subjects])
    for ph in ('actual','dual','post'):
        tbl(['对同母版 · '+periods[ph],'母版','年化差（百分点）','回撤差（百分点）','终值差','Calmar 差'],[[name(k),name(parent(k)),*['／'.join(format(100*(float(v[col])-float(v[ref])),'+.3f') for v in q)for col,ref in [('cagr','refYear'),('dd','refDD')]],*pair(q,[('relative','+.3%'),('excessCM','+.3f')])]for k in variants for q in [pick(main,key=k,ref=parent(k),phase=ph,mode='raw')]])
    tbl(['主窗原倍率','净值倍数','夏普','索提诺','10% 次数','15% 次数','最长回撤天数','最差日','尾部 5% 均损','上涨捕获','平均名义','年换手'],[[name(k),*pair(main,[('multiple',',.1f'),('sharpe','.3f'),('sortino','.3f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('gross','.2%'),('turn','.2f')],key=k,ref=B,phase='actual',mode='raw')]for k in subjects])
    tbl(['主窗原倍率','成交率','减仓成交率','费用 U','资金费 U','调拨费 U','第三仓预留','第三仓占用','旧仓未退日'],[[name(k),*pair(ev('execution'),[('fill','.2%'),('sell','.2%'),('costs',',.0f'),('fund','+,.0f'),('transfer',',.0f'),('meanReserve','.2%'),('hold','.2%'),('oldDays','.0f')],key=k,ref=B,mode='raw',phase='actual')]for k in subjects])
    head('二　BTC 独立单元怎样进入组合')
    note('独立指 BTC 按自己的日线、许可状态和下行风险提出需求，与 ETH、SOL、HYPE 分开核算。它仍与成分币共用获准加密本金，并保留原半导体、第三仓、分档保证金和交易审批。原生轮换与独立逻辑使用同一份 BTC 净合约，不能重复计算。BTC 仍参与原有市场周期判断。')
    note('20 与 63 个完整日线的累计对数收益同时为正时才允许启动。每次共同决策增加最多满档的八分之一。短期转弱、中期仍向上时仅允许续持，目标不超过半档。中期非正时目标归零，每次最多退四分之一档。原有硬保护、三倍跌压或上游无授权时归零，1.25 至 3 倍压力区间线性收紧。')
    note('独立目标为受保护加密单位的三分之一乘持有状态，再乘 252 日与 63 日下行收益均方根之比，比例最多 1。满档上限只约束独立申请。MS216 和 MS218 在原轮换和独立请求中取大，MS217 和 MS219 用独立请求完全替代原 BTC 名义。后缀 D 使用 MS188D，后缀 W 使用 MS195WF。')
    note('MS216、217 仅从闲置额度支持独立需求。MS218、219 允许同比收回成分申请，最多四分之一。已持有及在途仍占用，待卖未成交不提前释放。按持仓和目标较大者核算每个成分的占用。未平 BTC 只抵扣当前合格需求，没有续持权。审批后的净目标、模拟成交和各币损益单列。')
    note('冻结前检查 1,300 期原轮换仅 40 期。BTC 双周期同升 441 期，按连续相邻划分 51 段，按间隔大于 21 期划分为 13 段。全部历史已见，没有把独立前瞻记为通过。')
    c0=table(attrC,'coverage');cash=table(attrC,'cash');runs=table(obs,'runs_summary')
    tbl(['原倍率主窗','许可期','原生需求','新增独立期','同日重叠','额度不足期','成分让额期','最终目标期','期末持仓期','BTC 平均敞口'],[[name(k),*pair(c0,[('perm','.0f'),('orig','.0f'),('independent','.0f'),('overlap','.0f'),('removed','.0f'),('priority','.0f'),('approved','.0f'),('held','.0f'),('avg','.2%')],key=k,phase='actual')]for k in variants])
    tbl(['原倍率主窗','BTC 毛损益 U','费用 U','资金费 U','净损益 U','买入 U','卖出 U','持仓期数'],[[name(k),*pair(cash,[('btcGross','+,.0f'),('btcFees',',.0f'),('btcFunding','+,.0f'),('btcPnl','+,.0f'),('btcBuy',',.0f'),('btcSell',',.0f')],key=k,ref=B,phase='actual'),two(runs,'btcDays','.0f',key=k,phase='actual')]for k in subjects])
    for ph in ['actual','dual','post']:
        tbl(['相对母版 · '+periods[ph],'BTC 差 U','三币差 U','半导体差 U','第三仓差 U','组合净差 U','BTC 持仓段','段胜率','盈亏比'],[[name(k),*pair(cash,[('btc','+,.0f'),('alt','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('net','+,.0f')],key=k,phase=ph,ref=parent(k)),*pair(runs,[('n','.0f'),('winRate','.2%'),('payoff','.2f')],key=k,phase=ph)]for k in variants])
    note('按逐分钟持有数量、买卖成交、交易费用和资金费重建损益，每天四币之和核对至加密仓。现金为固定规模增量，不直接等于指数终值差。每个 BTC 段包括连续持仓或有买卖的共同日，跨区间可截断，不能视为独立交易信号。两种来源合并后只能归因到净 BTC，不能将同一笔盈亏重复拆给两个策略。')
    head('三　固定正式风险目标和有 HYPE 四项验收')
    tbl(['版本','原倍率训练波动','配平基础倍率','配平训练波动','相对正式误差','有 HYPE 波动'],[[name(k),*pair(stats,[('raw_vol','.3%'),('scale','.5f'),('risk_vol','.3%'),('gap','+.3%')],key=k),two(main,'vol','.2%',key=k,phase='post',mode='risk',ref=B)]for k in subjects])
    note('正式版倍率固定 1.075，原开发期 813 个共同收益的样本波动率按 252 年化。主压两档目标分别为 63.587% 与 63.854%。各候选只用开发期调整双核心倍率，区间 0.80 至 1.25，绝对相对误差须在 0.5% 内。保持完整资金流与交易限制，不按后段反向调节。低波动对照允许向上配平。')
    for ph in ['actual','dual','post','late','native94']:
        tbl([periods[ph]+' · 固定等风险','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'risk',ph)for k in subjects])
    tbl(['有 HYPE 四格','倍率','相对终值','Calmar 差','回撤差','未达项'],[[name(k),tag,*pair(hit,[('relative','+.3%'),('cm_delta','+.3f'),('dd_delta','+.3%')],key=k,mode=mode),'／'.join(one(hit,cost=c,mode=mode,key=k)['reasons']or'通过'for c in costs)]for k in variants for mode,tag in [('raw','原'),('risk','配平')]])
    tbl(['去代理主窗 · 原倍率','同预留终值差','等名义终值差','名义残差'],[[name(k),*pair(ev('allocation'),[('sameReserve','+.3%'),('equalNom','+.3%'),('nomResidual','.2e')],key=k,ref=B,phase='actual',mode='raw')]for k in variants])
    note('同预留和等名义只作归因。使用候选可用核心金额重标正式核心净损益，等名义则按各仓平均持有量重标。均不替代正式波动匹配。')

    head('四　压力上限 200% 与成交顺序')
    pressure=table(pressC,'union');cases=table(pressC,'scenarios')
    note('只用 813 期开发数据，按安全、训练波动匹配、原倍率年化与日历回撤相对正式的改善排序。每位母版锁定一个挑战者，分别为 '+ '、'.join(name(k)for k in leaders)+'。其余新版只做常规与延迟，不能记作已通过八情景。')
    for mode,tag in [('raw','原倍率'),('risk','配平')]:
        tbl([tag,'环境数','1.3 倍峰值','预警日','超限日','1.5 倍峰值','预警日','超限日'],[[name(k),8 if k in anchors+leaders else 2,*[two(pressure,c,fmt,type=t,mode=mode,phase='actual',key=k)for t in ['pressure','heavy']for c,fmt in [('peak','.3%'),('alerts','.0f'),('over','.0f')]]]for k in subjects])
    note('100% 及以上为资金占用预警，200% 为研究验收上限，超过才记超限。两者与冲击倍数不同。1.3 倍综合压力包括持仓、审批、在途、买入先成交等最严边界。1.5 倍采用固定执行本金。按相同日期取峰值后计数。压力只表示模型缺口，不代表真实强平概率。')
    sceneTitles=['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']
    for k in leaders:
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
    note('强度只扰动独立单元上限。各成本独立选原倍率下最有利区段，切回正式申请并从头重走账户。缺少足够正贡献段时不强行撤销。滚动 504 期和扩展训练隔离 21 期，每 126 期与正式二选一，平局选正式，列出后 487 期累计终值差。')
    pb=table(familyC,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('此前累计 1,366 条，加入八条诊断路径、八条修订路径与 16 条邻档，共 1,398 条。主压向量联合去重，八块 PBO 上限 20%。中断三项计入 DSR 的搜索惩罚。绝对收益显著不保证相对正式有增量。')
    tbl(['阶段内配平','区块长度','2.5%','中位','97.5%','两档均正','原倍率修正 DSR'],[[name(k),n,*pair(w,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(w[0]['both']),'.2%'),two(table(familyC,'dsr'),'adjusted','.2%',phase='actual',key=k)]for k in variants for n in (63,126)for w in [pick(ev('sample'),key=k,mode='risk',phase='actual',ref=B,width=n)]])
    note('同位置同步循环抽块 5,000 次。两档均正为既有主窗相对终值的重抽样比例，不是前瞻获利概率。')
    head('六　验收和版本')
    tbl(['版本','通过项','未过项','不足项','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(auditC,'verdict')])
    note('首次交接核验发现预演未采用新 BTC 信号，01-independent 中止。同步输入后，0.1.0 诊断中发现入篮前参考路径会覆盖部分额度限制。0.1.1 在参考路径处理后复核当日上限，八项重新回放。旧结果保留并计入试验族，不用于选型。关闭独立申请后，原两位母版均通过净值、持仓、目标和订单回归。')
    note('固定波动标尺使旧版的配平收益与早期横向研究数字不同。独立前瞻不计分亦不作否决。所有结果均为历史模拟，未修改正式检阅、仓位、订单或真实资金。')
    tbl(['方案','版本'],[[k,v]for k,v in (ids|extra).items()])
    data={m:{c:{k:book(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS220.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS220-BTC@0.1.1',official=ids[B],ceiling=2.,warning=1.,goal='优先原倍率年化和回撤。固定正式训练波动，BTC单列风险。',versions=ids,leaders=leaders,targets={c:targetVol(c)for c in costs},review=audit0,orders=False,promoted=False,history='已见历史',next='保留正式版与母版。新证据需区分独立 BTC 的净收益与占用其他资产的机会成本。',seals=seals))
    z.write_frozen(cat/'MS220.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS220.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_muc_view_r1.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()