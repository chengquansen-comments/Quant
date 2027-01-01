"""Write one frozen report and its standalone HTML view."""
from .z8_mtt_audit import *
from .z8_mtt_view import dashboard
from html import escape
from hashlib import sha256
def output(path,value):
    buf=value.encode('utf-8')
    if path.exists():assert buf==path.read_bytes()
    else:atomic_write(path,buf)
def report():
    roots=[plan,raw,fit,stress,challenge,signal,robust,metrics,audit]
    assert all(sealed(p)for p in roots)
    doc=['# MS188D 与 MS189R 进入 MS185EM 后的三仓组合检验'];html=[]
    def say(q):doc.append(q);html.append('<p>'+escape(q)+'</p>')
    def head(q):doc.append('## '+q);html.append('<h2>'+escape(q)+'</h2>')
    def tbl(labels,rows):
        rows=[[str(q)for q in v]for v in rows]
        assert rows and all(len(r)==len(labels)for r in rows),labels
        doc.append('\n'.join('| '+' | '.join(v)+' |' for v in [labels,['---']*len(labels),*rows]))
        def line(v,h):return '<tr>'+''.join('<'+h+'>'+escape(q)+'</'+h+'>'for q in v)+'</tr>'
        html.append('<section><table>'+line(labels,'th')+''.join(line(v,'td')for v in rows)+'</table></section>')
    def dual(rows,col,fmt='.2%',**kw):
        def value(c):
            v=one(rows,cost=c,**kw)[col]
            return format(float(v),fmt)if v else '不足'
        return '／'.join(value(c)for c in costs)
    def vals(rows,fields,**kw):return [dual(rows,f,fmt,**kw)for f,fmt in fields]
    def low(rows,col='calmar',**kw):
        v=pick(rows,**kw);assert len(v)==2,(kw,len(v))
        return format(min(float(q[col])for q in v),'.3f')
    def ev(n):return table(metrics,n)
    base=ev('metrics');flows=ev('allocation');ex0=ev('execution')
    checks=table(challenge,'tests');supplement=table(signal,'diagnostics')
    scenes0=table(stress,'comparison');merged=table(stress,'union')
    names={B:'正式 MS185EM','D06':'MS188D · D06','R010':'MS189R · R010'}
    phs={'walk':'原重选 884','full':'全窗 1,409','proxy':'代理 109','pre':'无 HYPE 1,091','actual':'去代理 1,300','dual':'去代理无 HYPE 982','late':'后 487','lateTwo':'后段入篮前 169','post':'有 HYPE 318','native94':'原生重叠 94','design':'开发 922','earlyClean':'无代理开发 813'}
    basis={'raw':'原倍率','joint':'全窗开发配平','clean':'去代理独立配平','crypto':'只调加密'}
    say('结论为保留正式 MS185EM。原倍率下，全窗的终值优势来自最初 109 期。去代理独立配平后两个候选的 1,300 期终值及 Calmar 仍高于配平对照，但后 487 期均落后，回撤更深。R010 的较低 Calmar 略高，D06 更简单且后段少损失。没有可靠证据证明两者能稳定胜过正式版。')
    say('左为主成本，右为压力成本。所有差值与同区间、同情景参照比较。净年化按实际天数及复合指数计算，Calmar 分母为共同收盘最大回撤，另列含周末日历最大回撤。固定 75,000 U 执行，按收益率复合，不把指数终值解释为可承载的真实账户资金。所有历史已见。未读取或变更实仓、检阅和委托。')
    head('一　同一组合的三个版本')
    say('以 Z8.MS185EM@0.1.0 原倍率 1.075 为基线。Z8.MS188D@0.1.0 接入 Z8.JMS122-D06@1.0.0，Z8.MS189R@0.1.0 接入 Z8.JMS121-R010@1.0.0。均保持原 BTC 申请、准入和底层保护。按 5 日与 20 日标准化走势的变化、冲高回吐与广度分配反弹额度，原始增量每次最多 1/8，收缩最多 1/4。D06 删除上下行能量差。两者保留加密增量审批缓冲。')
    say('加密原研究已使用 MS185EM 组合。本轮独立复算常规路径，并将配平改为双核心申请同步缩放。原上游独立净值、投票与资本份额的定义保持正式口径，逐日重算增强审批、仓龄、持仓资格、三仓预留、实有库存、在途义务、成交、资金费、借贷和调拨。另列资本反馈敏感性。纽约共同收盘和 UTC 20 点沿用冻结可见时点，下一窗口执行。分钟仅用于估值、撮合和压力。单边成本 10／30 基点加原费用。')
    say('2021-05-03 至 2026-12-10，前 109 个收益期为代理，2021-10-06 起按原启动库存交接至 1,300 期成交模拟。代理交接按正式规则衔接收益指数，并未把早期模拟持仓假设成此后的合约库存。2025-09-05 收盘切 HYPE 两段。2024-12-31 收盘锁定后 487 期。分段归一、重置评价高水位，保留策略连续状态。')
    tbl(['方案','档位','核对期数','分钟数','最大净值误差'],[[names[q['key']],q['cost'],q['decisions'],q['minutes'],format(float(q['err']),'.2e')]for q in table(raw,'parity')])
    say('第一版代理适配器缺少 SimpleNamespace 导入，未生成结果。保留 01-raw 的失败记录，01b-raw 只更正导入。原曲线、订单、资格、审批、资金与分钟记录均复核。')
    head('二　原倍率与等风险')
    say('组合配平在开发段按共同收盘净日收益样本标准差计算。高风险侧是正式版，将正式双核心倍率向下调整，第三仓随额度重算。为对两版使用同一参照，目标为两个候选训练波动的均值，分别检查相对误差不超过 0.5%。去代理的独立校准完全排除前 109 期的波动。校准均不使用后 487 期。单独列出加密原报告只把正式加密申请乘 0.97 的对照。')
    scales=table(fit,'scales')
    tbl(['口径','方案','训练期数','正式倍率','候选倍率','训练误差','后487期波动','参照波动'],[[basis[m],k,one(scales,cost='main',mode=m,key=k)['size'],*vals(scales,[('base','.6f'),('scale','.3f'),('gap','+.3%')],mode=m,key=k),*vals(base,[('vol','.2%'),('refVol','.2%')],mode=m,key=k,phase='late')]for m in ['joint','clean'] for k in cand])
    for title,m,ph in [('全窗原倍率','raw','full'),('全窗等风险','joint','full'),('去代理独立等风险','clean','actual'),('后487期，去代理配平','clean','late')]:
        cols=[title,'净年化','日历最大回撤','共同 Calmar','较低值','索提诺','20%回撤次数','20%天数']
        v=pick(base,mode=m,phase=ph)
        r=pick(v,key='D06')
        refrow=['正式对照',*vals(r,[('refYear','.2%'),('refDD','.3%'),('refCM','.3f')]),low(r,'refCM'),*vals(r,[('refSort','.3f'),('refN20','.0f'),('refD20','.0f')])]
        tbl(cols,[refrow]+[[k,*vals(v,[('cagr','.2%'),('dd','.3%'),('calmar','.3f')],key=k),low(v,key=k),*vals(v,[('sortino','.3f'),('n20','.0f'),('d20','.0f')],key=k)]for k in cand])
    head('三　哪些时期贡献了增量')
    for m,sets in [('raw',['full','proxy','actual','pre','dual','late','lateTwo','post','native94']),('joint',['full','pre','actual','dual','late','post']),('clean',['actual','dual','late','lateTwo','post','native94']),('crypto',['full','actual','late','post'])]:
        tbl([basis[m],'相对终值 D06','相对终值 R010','参照低 Calmar','D06','R010'],[[phs[ph],*[dual(v,'relative','+.3%',key=k)for k in cand],low(v,'refCM',key='D06'),*[low(v,key=k) for k in cand]]for ph in sets for v in [pick(base,mode=m,phase=ph)]])
    say('去代理有两种读法。其一直接从交接日归一，另用 813 期校准对照。其二在原 1,409 期中把代理期的申请和缓冲切回正式版，保留代理期正式收益与回撤。逐字段核对后 1,300 期的目标、订单和账本完全相同。原倍率相对终值相同，Calmar 分母和年化时长可能不同。')
    tbl(['全窗切回代理段','净年化','日历回撤','较低 Calmar','相对终值'],[[k,*vals(rr,[('cagr','.2%'),('dd','.2%')]),low(rr),dual(rr,'relative','+.2%')]for k in cand for rr in [pick(checks,key=k,case='noProxy',phase='full')]])
    tbl(['逐年去代理等风险','D06 终值差','R010 终值差','D06 撤该年','R010 撤该年'],[[str(yr),*[dual(years,f,'+.2%',year=yr,key=k,mode='clean')for f in ['relative','without']for k in cand]]for years in [ev('years')]for yr in range(2021,2027)])
    head('四　后段差距从哪里来')
    tbl(['区段','口径','版本','加密差 U','半导体差 U','第三仓差 U','合计 U','同预留终值差','等名义终值差'],[[phs[ph],basis[m],k,*vals(flows,[('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f'),('sameReserve','+.2%'),('equalNom','+.2%')],key=k,mode=m,phase=ph)]for ph in ['actual','late','lateTwo','post']for m in ['raw','clean']for k in cand])
    say('金额为固定执行规模净贡献之和，另在 allocation.csv 逐日分解对数终值增量。同预留仅按候选的可用双核资本比例重标正式版两仓，保留其原第三仓净贡献。等名义按各仓平均名义重标。两者是事后归因，不能代替真实重放。布油持有标签 BNO 包含向合约交接，资产差额只按各自当期持有标签分组。')
    tbl(['后487期','版本','布油持有日贡献差 U','去油终值差','去油 Calmar 差','第三仓预留均值差'],[[basis[m],k,dual(ev('assets'),'gap','+,.0f',phase='late',mode=m,key=k,asset='BNO'),*vals(scenes0,[('relative','+.3%'),('excessCM','+.3f')],phase='late',scene='omit',mode=m,key=k),dual(flows,'deltaReserve','+.3%',phase='late',mode=m,key=k)]for m in ['raw','clean']for k in cand])
    tbl(['执行段','版本','模拟成交率','减仓成交率','持仓名义','年换手','费用 U','资金费 U','调拨费 U','旧仓未平日','半导体目标变动日'],[[phs[ph],k,*vals(ex0,[('fill','.2%'),('sell','.2%')],key=k,phase=ph,mode='raw'),*vals(base,[('gross','.2%'),('turn','.2f')],key=k,phase=ph,mode='raw'),*vals(ex0,[('costs',',.0f'),('fund','+,.0f'),('transfer',',.0f'),('oldDays','.0f'),('semiChange','.0f')],key=k,phase=ph,mode='raw')]for ph in ['actual','late','post']for k in cand])
    tbl(['后487期原倍率','仅信号终值差','仅缓冲终值差','撤2026第二季度差','全部变化'],[[k,*[dual(checks,'relative','+.2%',phase='late',key=k,case=v)for v in ['noGuard','guardOnly','quarter']],dual(base,'relative','+.2%',key=k,phase='late',mode='raw')]for k in cand])
    say('成交率与费用取原执行账本。调拨费用已在费用口径内，资金费单列。旧仓未平日按第三仓决策前实际余额高于当期申请计算。半导体目标变动日按最终目标与正式版有差异计数。后段加密、半导体及第三仓贡献均会随风险预算变化。')
    head('五　去掉 HYPE 交易腿与改变资金反馈')
    tbl(['同期318期原倍率','原相对终值','撤 HYPE 终值差','撤后低 Calmar','撤后参照'],[[k,dual(base,'relative','+.3%',phase='post',mode='raw',key=k),dual(q,'relative','+.3%'),low(q),low(q,'refCM')]for k in cand for q in [pick(supplement,key=k,mode='noHype',phase='post')]])
    say('原 HYPE 申请直接归零，不把释放额指定给其他币。原广度、上游批准和历史预热不变，三仓重新审批与执行。该检验只隔离持仓渠道。HYPE 入篮前已开始落后，撤去 HYPE 交易仍未解决。')
    tbl(['一次反馈敏感性','份额平均绝对偏移','调拨次数','去代理终值差','后487期终值差','入篮后终值差'],[[k,*vals(q,[('meanDiff','.3%'),('count','.0f')],phase='actual'),*[dual(q,'relative','+.2%',phase=ph)for ph in ['actual','late','post']]]for k in cand for q in [pick(supplement,key=k,mode='flow')]])
    say('补充诊断将原倍率两份模拟账本的加密净贡献差换算到原加密资本槽，逐期加入调拨前参考收益。按当时数据重算 252 期倒波动、双月调拨、双核份额、投票、势能与三仓交易。正式对照的份额和完整经济路径均复现。此处用原资金槽换算的增量含三仓反馈，属于一次敏感性检验，不代表独立新上游净值或真实账户回报，不参与选型。')
    head('六　执行和极端资金缺口')
    labels=['正常','整体晚一期','加密半量','第三仓双向半量','换仓阻塞','去布油','第三仓卖出半量','第三仓买入半量']
    for ph in ['actual','late']:
        tbl(['去代理配平 · '+phs[ph],'D06 终值差','R010 终值差','参照低 Calmar','D06','R010'],[[lab,*[dual(q,'relative','+.2%',key=k)for k in cand],low(q,'refCM',key='D06'),*[low(q,key=k)for k in cand]]for case,lab in zip(scenes,labels)for q in [pick(scenes0,mode='clean',phase=ph,scene=case)]])
    tbl(['实际执行区间','情景','1.3 倍峰值','越线天数','内部警戒天数','1.5 倍超限日','实持峰值','未平在途峰值','全部买入先行峰值'],[[name,str(n),*vals(merged,[('peak','.3%'),('hits','.0f'),('alarms','.0f'),('heavy','.0f'),('held','.2%'),('pending','.2%'),('first','.2%')],key=k,phase='actual',count=n)]for n in [6,8]for k,name in [('185EM-raw','正式原倍率'),('185EM-joint','正式全窗配平'),('185EM-clean','正式去代理配平'),('D06','D06'),('R010','R010')]])
    say('每个情景都用同样冲击比较，标准六项加第三仓两种单侧半量共八项。按日期合并。1.3 倍情景考虑分档保证金、日级申请、存量、未平在途、同分钟及全部买入先行，包括加密 52%、行业杠杆工具 58.5%、SPY 19.5%、第三仓 45% 及 15% 维持要求。1.5 倍仅为固定本金上界。100% 是模型资金线，不能当作真实强平频率。')
    say('采用 07b-comparable。候选的上行冲击缓冲保留在审批内，同一笔已批增量进入跨策略压力比较时不再重复扩大。原始内部警戒仍保留。常规、延迟、单侧半量均重新模拟。候选加密半量、第三仓双向半量、换仓阻塞和去油四项复用已冻结执行路径，核对订单、持仓及审批后以新对照复算。两个配平参照各重放八项。代理期不作分钟强平推断。')
    head('七　稳定性与反证')
    tbl(['去代理等风险','版本','正段数','有效正段','负段数','最大正段','前三占比','静态去最大','静态去前三'],[[phs[ph],k,*vals(con,[('positive','.0f'),('effective','.2f'),('negative','.0f'),('top1','.2%'),('top3','.2%'),('removed','+.2%'),('removed3','+.2%')],key=k,mode='clean',phase=ph,group='events')]for con in [ev('concentration')]for ph in ['actual','dual','post','late']for k in cand])
    tbl(['全窗原倍率逐段撤回','撤主档最大','撤主档前三','撤压档前三','强度0.8','强度1.2'],[[k,*[dual(checks,'relative','+.2%',phase='full',key=k,case=event)for event in ['main1','main3','stress3','L','H']]]for k in cand])
    say('原倍率先按主压独立排序，再对两档交叉撤回对应时段的申请和缓冲。14 段各自重演并保留后续交易反馈。两项最佳段均为最初代理。静态撤回按各统计窗口的净对数增量排序，去代理后重排，与逐段重演分开。')
    win=ev('windows')
    def wins(q,tail):
        return '／'.join(v['wins']+'胜'+v['n']+'窗' for c in costs for v in [one(q,cost=c,tail=tail)])
    tbl(['等风险','方案','长度','首对齐','尾对齐'],[[phs[ph],k,n,wins(v,0),wins(v,1)]for ph in ['full','actual','dual','late','post']for k in cand for n in [126,252]for v in [pick(win,phase=ph,key=k,width=n,mode='joint'if ph=='full'else 'clean')]])
    say('每种对齐至少四个非重叠完整窗，各成本均至少 60% 胜率。后 487 期与 318 期不具备足够完整窗。小样本比例只列观察。')
    sw=table(robust,'switch')
    tbl(['原倍率连续切换','对比区间','相对正式终值','Calmar 差'],[[name,phs[ph],*vals(q,[('relative','+.2%'),('excessCM','+.3f')])]for lab,name in [('expand','扩展训练'),('roll','滚动504'),('D06','切入 D06'),('R010','切入 R010')]for ph in (['walk','late']if lab in ['expand','roll']else ['late'])for q in [pick(checks,case=lab,phase=ph,key=B)if ph=='walk'else pick(sw,phase=ph,key=lab)]])
    say('原三路径筛选隔 21 期，每 126 期锁定下段。884 期从 2023-06-02 开始，包含代理开发资料。追加的 487 期检验从正式状态切换，扩展训练从 2021-10-06 开始。原加密仓一百项选择路径已另存证据。本轮两项为看过历史后指定，滚动不构成独立样本外。')
    pb=table(robust,'pbo');dsr=table(robust,'dsr')
    tbl(['累计家族','去重数','六块 PBO','八块 PBO','D06 修正 DSR','R010 修正 DSR'],[[phs[ph],one(pb,scope='union',phase=ph,n=8)['unique'],*[format(float(one(pb,scope='union',phase=ph,n=n)['pbo']),'.2%')for n in (6,8)],*[dual(dsr,'adjusted','.3%',phase=ph,key=k)for k in cand]]for ph in ['full','pre','actual','dual','late','post']])
    say('原倍率两项路径已经包含在累计 1,296 列内，按两成本净收益联合去重。全窗、前后段和后段四窗 PBO 复核原值。DSR 按 1,298 项保守修正。局部对照、拟合和归因不当作新增独立搜索。历史中断未虚构路径，以上属诊断。')
    tbl(['去代理等风险抽块','版本','块长','2.5% 分位','中位','97.5% 分位','双档均正'],[[phs[ph],k,n,*vals(v,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(one(v,cost='main')['both']),'.2%')]for bs in [ev('sample')]for ph in ('actual','late','post')for k in cand for n in (63,126)for v in [pick(bs,key=k,mode='clean',phase=ph,width=n)]])
    say('相对净收益按共同收盘同步循环抽取 5,000 次。结果是给定路径的分布，未在每一抽样内重新挑选模型。')
    tbl(['原倍率','区间','终值倍数','10% 回撤次数','15% 次数','20% 天数','最长回撤天数','最差日','尾部5%均损','上涨捕获','夏普'],[[k,phs[ph],*vals(base,[('multiple',',.2f'),('n10','.0f'),('n15','.0f'),('d20','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.3f')],key=k,mode='raw',phase=ph)]for ph in ['full','actual','late','post']for k in cand])
    head('八　结论与追溯')
    gates=table(audit,'gates')
    tbl(['门槛','D06','R010','条件'],[[g['gate'],g['status'],one(gates,key='R010',gate=g['gate'])['status'],g['rule']]for g in pick(gates,key='D06')])
    say('MS185EM 保留唯一正式地位。下一步优先检验布油回收、双核审批与新增缓冲的交互。现有结果不足以认定 HYPE 是主因。独立前瞻未计为否决，正式账户与自动化均未改动。')
    versions=ids|extra
    for folder in [challenge,robust]:versions.update({folder.name+'-'+k:v for k,v in read(folder/'protocol.json')['parameters']['detail']['ids'].items()})
    tbl(['登记代号','版本'],list(versions.items()))
    data={c:{k:x['nav'].tolist() for k,x in books(c).items()}for c in costs}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS189.html',dashboard(html,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='MS188-189@0.1.0',goal='完整三仓和两种开发窗检验加密替换是否有稳定增量',versions=versions,official=ids[B],crypto=codes,verdict=read(audit/'results.json')['results'],seals=seals,gates=gates,history='已见历史',rejected='两者后487期和入篮后均落后，未通过',next='复核第三仓布油回收与双核风险预算竞争',promoted=False,orders=False))
    z.write_frozen(cat/'MS189.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS189.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mtt_view.py')),seals=seals))
    print('sealed report',digest(home/'report.md'))
if __name__=='__main__':report()